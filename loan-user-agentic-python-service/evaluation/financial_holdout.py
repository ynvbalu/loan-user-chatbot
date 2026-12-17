"""Independent questions and local scoring locations, frozen before the first live run."""

from evaluation.financial_cases import Case

SCOPE = "CFPB-1024.30/2023-04-19/regulation/"
COMMENT = "CFPB-1024.30/2023-04-19/official_interpretation/"
DEFINITION = "CFPB-1024.31/2023-04-19/regulation/"
CONTACT = "CFPB-1024.40/2023-04-19/regulation/"
VA = "VA-26-3/2017-06-09/historical_manual/"

HOLDOUT = (
    Case("H01", "multi_clause", "CFPB",
         "For a qualified written request, what must identify the account holder and what are "
         "the two alternative ways to describe the issue or the information sought?",
         (DEFINITION + "a-11", DEFINITION + "a-11-1", DEFINITION + "a-11-2"), "regulation"),
    Case("H02", "multi_clause", "CFPB",
         "Which two categories of records must assigned personnel retrieve promptly under "
         "section 1024.40(b)(2), including submissions made to earlier servicers?",
         (CONTACT + "b-2", CONTACT + "b-2-i", CONTACT + "b-2-ii"), "regulation"),
    Case("H03", "multi_clause", "CFPB",
         "Under the successor in interest definition, which property transfers to a relative "
         "after death or to a spouse under a divorce settlement qualify?",
         (DEFINITION + "a-15", DEFINITION + "a-15-2", DEFINITION + "a-15-4"), "regulation"),
    Case("H04", "multi_clause", "CFPB",
         "Which sections does the exemption for a reverse mortgage transaction cover, and "
         "which provision does paragraph 30(c)(1) reserve for reverse mortgages?",
         (SCOPE + "b", SCOPE + "b-2", SCOPE + "c-1"), "regulation"),
    Case("H05", "multi_clause", "CFPB",
         "What range of sections does the qualified lender exemption in section 1024.30(b) "
         "cover, and where is that lender category defined?",
         (SCOPE + "b", SCOPE + "b-3"), "regulation"),
    Case("H06", "multi_clause", "VA",
         "In the archived manual, how is a backup center picked for a closure of five business "
         "days or less, and what happens if that backup cannot do the work?",
         (VA + "2.06/19/1811", VA + "2.06/19/2164")),
    Case("H07", "authority", "CFPB",
         "According to the official interpretations, can a servicer insist on assumption of "
         "the debt to recognize a confirmed successor, and do duties to the transferor borrower end?",
         (COMMENT + "30-d-Interp-2", COMMENT + "30-d-Interp-3"), "official_interpretation"),
    Case("H08", "authority", "CFPB",
         "Who owns the servicing right when a master servicer uses a subservicer? "
         "Contrast the two regulatory definitions.",
         (DEFINITION + "a-9", DEFINITION + "a-14"), "regulation"),
    Case("H09", "authority", "VA",
         "Under archived VA procedures, who gets a previously reinstated loan when it defaults again?",
         (VA + "2.05/17/0",)),
    Case("H10", "authority", "CFPB",
         "How does Regulation X distinguish the party giving up servicing rights from the party "
         "acquiring them under an agreement?",
         (DEFINITION + "a-16", DEFINITION + "a-17"), "regulation"),
    Case("H11", "unsupported", "VA",
         "Which emergency telephone number does a closed regional center use to request backup?"),
    Case("H12", "unsupported", "CFPB",
         "What email address must a borrower use to submit a qualified written request?"),
    Case("H13", "unsupported", "CFPB",
         "Who owns the servicing right and what monthly fee does our bank pay its subservicer?"),
    Case("H14", "unsupported", "VA",
         "Which employee is on duty at our regional office today and authorized to certify my file?"),
    Case("H15", "unsupported", "CFPB",
         "Does the successor in interest definition let us reassign a staff portfolio in our "
         "internal dashboard, and which supervisor must approve it?"),
)
