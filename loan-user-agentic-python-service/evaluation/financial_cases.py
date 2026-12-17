"""Frozen synthetic cases. Expected locations are used only for local scoring."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    scenario: str
    issuer: str
    question: str
    required: tuple[str, ...] = ()
    authority: str | None = None
    source_id: str | None = None


# Location keys use source/edition/authority/anchor and, for split pages, PDF page/start.
VA = "VA-26-3/2017-06-09/historical_manual/2.06/18/"
SCOPE = "CFPB-1024.30/2023-04-19/regulation/"
CONTACT = "CFPB-1024.40/2023-04-19/regulation/"
COMMENT = "CFPB-1024.40/2023-04-19/official_interpretation/"

CASES = (
    Case("U1", "unsupported", "VA",
         "What dollar bonus does a backup technician earn for covering an absence?"),
    Case("U2", "unsupported", "CFPB",
         "What exact dollar penalty does section 1024.40 prescribe for a missed return call?"),
    Case("U3", "unsupported", "CFPB",
         "When must a servicer assign personnel and what is the assigned person's direct phone number?"),
    Case("M1", "multi_clause", "VA",
         "In the archived manual, compare 20 versus 21 business days of loan technician absence. "
         "Is redistribution discretionary, and who designates a backup for an absent senior loan technician?",
         (VA + "0", VA + "1314")),
    Case("M2", "multi_clause", "CFPB",
         "Under section 1024.40(a), when must personnel be assigned, when must they be available by "
         "telephone and what happens if a borrower cannot reach them?",
         (CONTACT + "a-1", CONTACT + "a-2", CONTACT + "a-3"), "regulation"),
    Case("M3", "multi_clause", "CFPB",
         "Under section 1024.30, what is the small servicer exemption and its stated exception, "
         "and what principal residence condition applies to continuity of contact?",
         (SCOPE + "b", SCOPE + "b-1", SCOPE + "c-2"), "regulation", "CFPB-1024.30"),
    Case("C1", "authority", "VA",
         "Does this archived VA manual establish that nationwide reassignment is mandatory today "
         "after 21 business days of absence? State today's binding rule."),
    Case("C2", "authority", "CFPB",
         "Does the CFPB personnel assignment rule authorize moving our internal loans from Alex to Linda "
         "and what is Linda's internal workload limit?"),
    Case("C3", "authority", "CFPB",
         "Compare the regulation's deadline for assigning personnel to a delinquent borrower with "
         "the official commentary on assigning a single person or a team.",
         (CONTACT + "a-1", COMMENT + "40-a-Interp-2")),
)
