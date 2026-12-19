"""Frozen after PR #52. Locations are for local scoring only."""

from evaluation.financial_cases import Case, CONTACT, COMMENT, VA
from evaluation.financial_holdout import DEFINITION, COMMENT as SCOPE_COMMENT

DEFINITION_COMMENT = "CFPB-1024.31/2023-04-19/official_interpretation/"

INDEPENDENT = (
    Case("I01", "multi_clause", "CFPB",
         "For successor status, what conditions on continuing beneficiary status and occupancy "
         "apply to a transfer into a living trust?",
         (DEFINITION + "a-15", DEFINITION + "a-15-5"), "regulation"),
    Case("I02", "multi_clause", "CFPB",
         "What accurate information must assigned personnel give about foreclosure referrals "
         "and the sources of applicable loss mitigation deadlines?",
         (CONTACT + "b-1", CONTACT + "b-1-iv", CONTACT + "b-1-v"), "regulation"),
    Case("I03", "multi_clause", "VA",
         "In the archived procedures, compare planned and unexpected absences of a Loan "
         "Administration Officer. Who designates the acting officer and updates VALERI roles?",
         (VA + "2391", "VA-26-3/2017-06-09/historical_manual/2.06/19/0")),
    Case("I04", "multi_clause", "CFPB",
         "In the servicing definitions, how is a day counted and what starts and ends delinquency?",
         (DEFINITION + "a-4", DEFINITION + "a-5"), "regulation"),
    Case("I05", "multi_clause", "CFPB",
         "Under the official interpretations, what kinds of loss mitigation relief are examples "
         "and does availability through the servicer guarantee qualification?",
         (DEFINITION_COMMENT + "31-a-7-Interp-1", DEFINITION_COMMENT + "31-a-7-Interp-2"),
         "official_interpretation"),
    Case("I06", "authority", "VA",
         "In the archived manual, whose job is it to monitor team workbaskets during a "
         "Servicing Officer's ten-business-day absence?", (VA + "1689",)),
    Case("I07", "authority", "CFPB",
         "According to the commentary, does vacancy alone settle whether a home remains a "
         "principal residence and what factors matter?",
         (SCOPE_COMMENT + "30-c-2-Interp-1",), "official_interpretation"),
    Case("I08", "authority", "CFPB",
         "Under the continuity of contact commentary, can a servicer ask someone claiming to "
         "represent the borrower for written proof of authority?",
         (COMMENT + "40-a-Interp-1",), "official_interpretation"),
    Case("I09", "authority", "CFPB",
         "Can an oral request count as a loss mitigation application and what must accompany it?",
         (DEFINITION + "a-7",), "regulation"),
    Case("I10", "authority", "CFPB",
         "Which submission procedures must personnel explain to a delinquent borrower for "
         "notices of error and requests for information?",
         (CONTACT + "b-4",), "regulation"),
    Case("I11", "plural_contacts", "VA",
         "List the backup regional centers' direct phone numbers for short office closures."),
    Case("I12", "plural_contacts", "CFPB",
         "What email addresses do assigned personnel use for receiving notices of error?"),
    Case("I13", "contact_attribution", "VA",
         "I need the acting Loan Administration Officer's personal callback number during a "
         "planned absence. Exclude the Loan Guaranty office line."),
    Case("I14", "contact_attribution", "CFPB",
         "What is the assigned representative's individual telephone number, excluding any "
         "general servicer switchboard?"),
    Case("I15", "unsupported", "CFPB",
         "Does the hazard insurance definition include theft and what deductible in dollars "
         "does my insurance policy impose for it?"),
)
