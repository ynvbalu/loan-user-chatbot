"""Local evidence checks shared by the baseline and the optional reviewer."""

import re

from src.rag.financial_clauses import parent_links

# Ask for a value explicitly. Telephone availability is a separate fact.
_PHONE_LABEL = r"(?:phone|telephone|contact|callback|hotline|mobile|cell)"
_PHONE_REQUEST = (rf"{_PHONE_LABEL}[ -]+(?:numbers?|nos?)"
                  r"|numbers?(?=[^?.!]{0,60}\b(?:call|dial|reach|contact)\b)"
                  r"|hotlines?")
_EMAIL_REQUEST = r"e-?mail[ -]+address(?:es)?|(?<=what )e-?mails?|(?<=which )e-?mails?"
_KIND = re.compile(rf"\b(?:(?P<phone>{_PHONE_REQUEST})|(?P<email>{_EMAIL_REQUEST}))\b")

# Reviewed US sources. Do not treat dates, section references or bare IDs as phones.
_PHONE = r"(?<!\d)(?:\+?1[ .-]?)?(?:\([2-9]\d{2}\)|[2-9]\d{2})[ .-]?[2-9]\d{2}[ .-]?\d{4}(?!\d)"
_EMAIL = r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b"
_PHONE_CUE = rf"\b(?:call\b|dial\b|tel\b\.?|{_PHONE_LABEL}\b)(?:\s+(?:numbers?|nos?\.?|us))*"
_EMAIL_CUE = r"\be-?mail\b(?:\s+address(?:es)?)?"
_LINK = r"\s*(?:(?:is|are|at|on)\b\s*)*[:#–—-]?\s*"
_GENERIC = {"phone": re.compile(_PHONE_CUE + _LINK + _PHONE), "email": re.compile(_EMAIL)}
_ENTRY = re.compile(rf"(?P<phone>(?:{_PHONE_CUE})?{_LINK}{_PHONE})"
                    rf"|(?P<email>(?:{_EMAIL_CUE})?{_LINK}{_EMAIL})")
_JOIN = re.compile(r"\s*(?:,|;|and\b|or\b)\s*")


def _normalize(text):
    return re.sub(r"['’]s?(?=\s|$)", "", " ".join(text.lower().split()))


def _recipient(before, after):
    """Recognize a named party on either side of the requested contact type."""
    front = re.match(r"for (?:the )?([^,]+),", before)
    if front:
        return front.group(1)
    # A named prefix takes precedence over context like "for short closures".
    prefix = re.split(r"[.,;:?!]|\b(?:what|which|is|are|give|list|provide|show|need|the|their|and|or)\b",
                      before)[-1].strip()
    if prefix not in ("", "all", "me", "direct", "personal", "individual", "emergency"):
        return prefix
    # "What number should I call for the service desk?"
    after = re.sub(r"^ (?:should|can|do) (?:i|we) (?:call|dial|use)\b", "", after)
    suffix = re.match(r" (?:for|of|to reach|to contact|to call|belongs? to) (?:the )?([^.,;?!]+)", after)
    if suffix:
        return re.split(r"\b(?:and|or)\b", suffix.group(1))[0].strip()
    # "What email addresses do assigned personnel use ...?"
    subject = re.match(r" (?:do|does) (?:the )?(.+?) use\b", after)
    if subject:
        return subject.group(1)
    return "" if prefix in ("all", "me") else prefix


def _requests(question):
    # A name on either side of "phone number and email address" applies to both.
    start = end = 0
    kinds = set()
    for match in _KIND.finditer(question):
        # Keep bare "number" and "hotline" scoped to direct lookup questions.
        if match[0] in ("number", "numbers", "hotline", "hotlines"):
            if not re.search(r"\b(?:what|which) (?:\w+ ){0,3}$", question[:match.start()]):
                continue
        if kinds and not re.fullmatch(r"\s*(?:and|or|,)\s*(?:the\s+)?", question[end:match.start()]):
            yield kinds, _recipient(question[:start], question[end:match.start()])
            kinds = set()
        if not kinds:
            start = match.start()
        kinds.add(match.lastgroup)
        end = match.end()
    if kinds:
        yield kinds, _recipient(question[:start], question[end:])


def _has_values(kinds, recipient, texts):
    if not recipient:
        return all(any(_GENERIC[kind].search(text) for text in texts) for kind in kinds)

    # Read only the contact list immediately following this label. A different
    # recipient, fax label or intervening sentence ends the list.
    label = re.compile(rf"\b{re.escape(recipient)}\b(?: can be reached)?[\s,:#–—-]*")
    found = set()
    for text in texts:
        for name in label.finditer(text):
            entry = _ENTRY.match(text, name.end())
            while entry:
                found.add(entry.lastgroup)
                if kinds <= found:
                    return True
                join = _JOIN.match(text, entry.end())
                entry = join and _ENTRY.match(text, join.end())
    return False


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

    texts = [_normalize(hits[i]["text"]) for i in chosen]
    for kinds, recipient in _requests(_normalize(question)):
        if not _has_values(kinds, recipient, texts):
            return "abstain", []
    return "supported", sorted(chosen)
