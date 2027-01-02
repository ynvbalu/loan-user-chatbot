"""Read-only synthesis from one locked review revision and one policy snapshot."""
import json
from hashlib import sha256
from typing import Literal

from pydantic import Field, computed_field

from .application_fields import CORE, ExtractionResult
from .clarification import Clarifications
from .decisions import DecisionReceipt, DecisionRequest
from .exception_models import ExceptionResult
from .flags import MAX_REPORTS, FlagReport, FlagResult, UnverifiedFlagPolicy, assess_history, validated_reports
from .holds import HoldRegister
from .policy_models import PolicyResult
from .referral import referral_for, request_evidence
from .supervisor import Contract


class Fact(Contract):
    value: str
    page: int = Field(ge=1)


class ReviewBrief(Contract):
    facts: dict[str, Fact] = Field(repr=False)
    policy: PolicyResult
    review: ExceptionResult | None
    flags: FlagResult | None
    unassessed_report: FlagReport | None = Field(default=None, repr=False)
    action: Literal["urgent", "manual_review", "request_receipts", "check_flags",
                    "check_flag_policy", "check_authority", "check_documents"]
    model_calls: Literal[0] = 0
    can_request_correction: bool
    awaiting_reviewer: bool = False
    decision: DecisionReceipt | None = None

    @computed_field
    @property
    def brief_id(self) -> str:
        # Include the cited evidence, not just versions. Rechecking a changed rule
        # can withhold a referral without advancing either document counter.
        data = self.model_dump(mode="json", exclude={"decision", "awaiting_reviewer"}, exclude_computed_fields=True)
        return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def permits(self, choice: DecisionRequest) -> bool:
        if choice.action == "correct" and not self.can_request_correction:
            return False
        if choice.action == "accept":
            return self.action == "check_documents"
        if choice.reason == "critical":
            return self.policy.flag_urgent
        if choice.reason == "holds":
            return bool(self.review and self.review.draft and self.review.draft.day_zero)
        if choice.reason == "flags":
            return bool(self.review and self.review.draft and self.policy.flag_version < MAX_REPORTS)
        return True


def selected_facts(source: ExtractionResult, intake: Clarifications) -> dict[str, Fact]:
    pair = request_evidence(source, intake)
    if not pair or pair[0].amount_currency not in (None, pair[1].value):
        raise ValueError("Unverified request")
    chosen = {a.key: a.evidence_index for a in intake.answers}
    evidence = {f.key: f.evidence[chosen.get(f.key, 0)] for f in source.fields if f.key in CORE}
    evidence["amount"], evidence["currency"] = pair
    return {key: Fact(value=evidence[key].value, page=evidence[key].page) for key in CORE}


def checked_flags(snapshot: dict, reports: tuple[FlagReport, ...], reference: str,
                  policy: PolicyResult, source: ExtractionResult, intake: Clarifications,
                  hold_version: int, *, replayed: bool, cancelled: bool) -> FlagResult:
    assessments, edition, clauses = assess_history(snapshot, reports, reference, policy.checklist.application_date)
    return FlagResult(
        extraction_id=policy.extraction_id, validation_id=policy.validation_id, revision=policy.revision,
        hold_version=hold_version, version=len(reports), assessments=assessments, edition=edition, clauses=clauses,
        referral=referral_for(snapshot, source, intake, reports[-1].assessed, assessments[-1].tier),
        replayed=replayed, transfer_cancelled=cancelled,
    )


def assemble_brief(source: ExtractionResult, intake: Clarifications, policy: PolicyResult,
                   saved: ExceptionResult | None, register: HoldRegister | None,
                   reports: tuple[FlagReport, ...], snapshot: dict | None, *, can_request_correction: bool) -> ReviewBrief:
    facts = selected_facts(source, intake)
    reference = facts["reference"].value
    if (policy.extraction_id != source.request_id or policy.validation_id != source.validation_id
            or policy.revision != intake.revision):
        raise ValueError("Mismatched review")
    if policy.issue:
        # A failed policy attempt can support a handoff, never a checklist or deadline.
        if saved or register or reports:
            raise ValueError("Unexpected findings")
        manual = policy.model_copy(update={"replayed": True, "model_calls": 0, "transfer_cancelled": False})
        return ReviewBrief(facts=facts, policy=manual, review=None, flags=None, action="manual_review",
                           can_request_correction=can_request_correction)
    if not saved or not policy.checklist or not policy.verified_against_sources or snapshot is None:
        raise ValueError("Missing exception review")
    if register and HoldRegister.model_validate(register).file_reference != reference:
        raise ValueError("Wrong hold register")
    review = ExceptionResult.model_validate(saved)
    review.check_against(policy, register)
    version = register.version if register else 0
    flags = None
    unassessed = None
    if reports:
        if not review.draft:
            raise ValueError("Missing draft")
        reports = validated_reports(reports, reference, policy.checklist.application_date, policy.checklist.as_of)
        try:
            flags = checked_flags(snapshot, reports, reference, policy, source, intake, version,
                                  replayed=True, cancelled=False)
        except UnverifiedFlagPolicy:
            # The validated report still supports an alert and its page, but no tier or role.
            unassessed = reports[-1]
    urgent = bool(reports and reports[-1].urgent)
    if urgent:
        action = "urgent"
    elif not review.draft:
        action = "manual_review"
    elif review.draft.recommendation.missing:
        action = "request_receipts"
    elif unassessed:
        action = "check_flag_policy"
    elif flags and not flags.assessments[-1].tier:
        action = "check_flags"
    elif flags and isinstance(flags.referral, str):
        action = "check_authority"
    else:
        action = "check_documents"
    return ReviewBrief(
        facts=facts, action=action, flags=flags, unassessed_report=unassessed,
        can_request_correction=can_request_correction,
        policy=policy.model_copy(update={"exception_status": "saved", "hold_version": version,
                                         "flag_version": len(reports), "flag_urgent": urgent}),
        review=review.model_copy(update={"replayed": True, "model_calls": 0, "transfer_cancelled": False}),
    )
