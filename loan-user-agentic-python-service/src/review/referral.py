"""Advisory review roles from dated training evidence. No assignment or model call."""
from decimal import Decimal
from typing import Literal, NamedTuple

from src.rag.manifest import IngestionError
from src.rag.revisions import digest

from .application_fields import Evidence, ExtractionResult, normalize_value
from .clarification import Clarifications
from .policy_models import Clause, Edition
from .policy_retrieval import retrieve
from .supervisor import Contract

# Bind the interpretation below to the reviewed edition, sections, text and page numbers.
REVIEWED_MATRIX = "689c51f40955b90fc69f7c6375a58038e0c4eed80b3674605bfac7dfc0598044"
Role = Literal["Loan officer", "Senior loan officer", "Credit manager", "Credit committee"]
Tier = Literal["Standard", "Elevated", "High"]
ROLES: tuple[Role, ...] = ("Loan officer", "Senior loan officer", "Credit manager", "Credit committee")
FLOORS = {"Standard": 0, "Elevated": 1, "High": 3}
Basis = Literal["amount", "tier", "both"]


class Selection(NamedTuple):
    amount_role: Role
    tier_role: Role
    role: Role
    basis: Basis


class Referral(Contract):
    amount: str
    amount_page: int
    currency: Literal["USD"]
    currency_page: int
    tier: Tier
    amount_role: Role
    tier_role: Role
    role: Role
    basis: Basis
    edition: Edition
    clauses: tuple[Clause, Clause, Clause]


ReferralIssue = Literal["tier_required", "amount_required", "usd_required", "matrix_unverified"]


def select_role(amount: Decimal, tier: Tier, table: Clause) -> Selection:
    # Read inclusive USD ceilings from the verified table. Never round to a band.
    if not amount.is_finite() or amount <= 0:
        raise ValueError("A referral requires a positive request")
    rows = table.quote.split("Review role Ceiling in USD Scope\n")[1].splitlines()
    ceilings = [Decimal(row.removeprefix(role + " ").split()[0].replace(",", ""))
                for row, role in zip(rows[:-1], ROLES[:-1], strict=True)]
    by_amount = next((i for i, ceiling in enumerate(ceilings) if amount <= ceiling), len(ceilings))
    by_tier = FLOORS[tier]
    basis = "tier" if by_tier > by_amount else "amount" if by_amount > by_tier else "both"
    return Selection(ROLES[by_amount], ROLES[by_tier], ROLES[max(by_amount, by_tier)], basis)


def request_evidence(source: ExtractionResult, intake: Clarifications) -> tuple[Evidence, Evidence] | None:
    if (intake.intake.status != "ready_for_policy" or intake.extraction_id != source.request_id
            or intake.validation_id != source.validation_id):
        return None
    choices = {a.key: a.evidence_index for a in intake.answers}
    fields = {f.key: f for f in source.fields}
    selected = {}
    for key in ("amount", "currency"):
        field, index = fields.get(key), choices.get(key, 0)
        if (key not in intake.intake.cited or not field or field.invalid_pages or index is None
                or not 0 <= index < len(field.evidence)):
            return None
        selected[key] = field.evidence[index]
    amount, currency = selected["amount"], selected["currency"]
    # Equal numeric requests share one supported amount even if the units differ.
    # Prefer the quote the reviewer chose, then another proof in the same unit.
    # Never substitute a different amount for an explicit selection.
    if "amount" not in choices:
        matching = [p for p in fields["amount"].evidence if p.amount_currency == currency.value]
        if matching:
            amount = next((p for p in matching if (p.page, p.quote) == (currency.page, currency.quote)),
                          matching[0])
    try:
        if normalize_value("amount", amount.value) != {"amount": amount.value}:
            return None
    except ValueError:
        return None
    return amount, currency


def referral_for(snapshot: dict, source: ExtractionResult, intake: Clarifications,
                 assessed: str, tier: Tier | None) -> Referral | ReferralIssue:
    if tier is None:
        return "tier_required"
    selected = request_evidence(source, intake)
    if not selected:
        return "amount_required"
    amount, currency = selected
    if currency.value != "USD" or amount.amount_currency not in (None, "USD"):
        return "usd_required"

    try:
        edition, clauses = retrieve(snapshot, "AUTH-007", assessed, sections=("1", "2", "3"))
    except (ValueError, IngestionError, KeyError, TypeError, AttributeError):
        # A malformed matrix must not discard an independently verified critical flag.
        return "matrix_unverified"
    if digest([edition.model_dump(), *[c.model_dump() for c in clauses]]) != REVIEWED_MATRIX:
        return "matrix_unverified"
    roles = select_role(Decimal(amount.value.replace(",", "")), tier, clauses[0])
    return Referral(amount=amount.value, amount_page=amount.page, currency="USD", currency_page=currency.page,
                    tier=tier, edition=edition, clauses=clauses, **roles._asdict())
