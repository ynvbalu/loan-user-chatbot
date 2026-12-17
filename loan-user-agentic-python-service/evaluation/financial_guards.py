"""Local evidence checks shared by the baseline and the optional reviewer."""

import re

from src.rag.financial_clauses import parent_links

# A request for a contact value differs from a rule about availability by phone.
_PHONE_REQUEST = re.compile(
    r"\b(?:(?:phone|telephone|contact|callback|hotline|mobile|cell)[ -]+(?:number|no\b)"
    r"|(?:what|which)\s+(?:\w+\s+){0,3}number\b[^?.!]{0,60}\b(?:call|dial|reach|contact)"
    r"|(?:what|which)\s+(?:\w+\s+){0,3}hotline)\b", re.I)
_EMAIL_REQUEST = re.compile(r"\be-?mail[ -]+address\b|\b(?:what|which) e-?mail\b", re.I)
# Reviewed US sources. Do not treat dates, section references or bare IDs as phones.
_PHONE = re.compile(
    r"\b(?:call|dial|tel|telephone|phone|hotline|contact|mobile|cell)\b"
    r"(?:\s+(?:number|no\.?|is|at|us|on))*[\s:#.-]*(?:\+?1[ .-]?)?"
    r"(?:\([2-9]\d{2}\)|[2-9]\d{2})[ .-]?[2-9]\d{2}[ .-]?\d{4}(?!\d)", re.I)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b", re.I)


def guard(question, hits, selected):
    """Close dependencies inside the verified shortlist and veto absent values."""
    if not selected:
        return "abstain", []
    links = parent_links(hits)
    pending = list(selected)
    chosen = set(selected)
    while pending:
        i = pending.pop()
        if not hits[i]["citation"].get("requires_lead_in"):
            continue
        parent = links.get(i)
        if parent is None or hits[i]["citation"].get("ambiguous_lead_in"):
            return "abstain", []
        if parent not in chosen:
            chosen.add(parent)
            pending.append(parent)

    for request, value in ((_PHONE_REQUEST, _PHONE), (_EMAIL_REQUEST, _EMAIL)):
        if request.search(question) and not any(value.search(hits[i]["text"]) for i in chosen):
            return "abstain", []
    return "supported", sorted(chosen)
