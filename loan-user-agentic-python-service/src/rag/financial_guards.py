"""Local evidence checks shared by the baseline and the optional reviewer."""

import re

from src.rag.financial_clauses import (alternatives, asks_for_contingency, assignment_event,
                                        assignment_events, parent_links, procedure_pair)

# Ask for a value explicitly. Telephone availability is a separate fact.
_PHONE_LABEL = r"(?:phone|telephone|contact|callback|hotline|mobile|cell)"
_PHONE_REQUEST = (rf"{_PHONE_LABEL}[ -]+(?:numbers?|nos?)"
                  r"|numbers?(?=[^?.!]{0,60}\b(?:calls?|dial|reach(?:es)?|contacts?)\b)"
                  r"|hotlines?")
_EMAIL_REQUEST = r"e-?mail[ -]+address(?:es)?|(?<=what )e-?mails?|(?<=which )e-?mails?"
_KIND = re.compile(rf"\b(?:(?P<phone>{_PHONE_REQUEST})|(?P<email>{_EMAIL_REQUEST}))\b")

# Match an entire value. In particular a numeric email local part is not a phone.
_PHONE = (r"(?<!\d)(?:\+?1[ .-]?)?(?:\([2-9]\d{2}\)|[2-9]\d{2})[ .-]?[2-9]\d{2}[ .-]?\d{4}"
          r"(?![\w@]|[.+-][\w.+-]*@)")
_EMAIL = r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b"
_PHONE_CUE = rf"\b(?:call\b|dial\b|tel\b\.?|{_PHONE_LABEL}\b)(?:\s+(?:numbers?|nos?\.?|us))*"
_EMAIL_CUE = r"\be-?mail\b(?:\s+address(?:es)?)?"
_LINK = r"\s*(?:(?:is|are|at|on)\b\s*)*[:#–—-]?\s*"
_GENERIC_PHONE = re.compile(rf"(?P<cue>{_PHONE_CUE}){_LINK}(?P<phone>{_PHONE})")
_ENTRY = re.compile(rf"(?:{_EMAIL_CUE})?{_LINK}(?P<email>{_EMAIL})"
                    rf"|(?P<cue>{_PHONE_CUE})?{_LINK}(?P<phone>{_PHONE})")
_JOIN = re.compile(r"\s*(?:,|;|and\b|or\b)\s*")
_OTHER_VALUE = r"(?:fax|facsimile|account|acct|loan|reference|case|id)\b"
_OTHER_BEFORE = re.compile(rf"\b{_OTHER_VALUE}(?:[ -](?:only|number|id|no\.?|the|for))*[: ]+$")
_OTHER_AFTER = re.compile(rf"\s*(?:[(\[–—/-]?\s*(?:for )?{_OTHER_VALUE}|,\s*(?:fax|facsimile) only\b)")
_QUALIFIERS = {"direct", "personal", "individual", "emergency"}


def _normalize(text):
    return re.sub(r"['’]s?(?=\s|$)", "", " ".join(text.lower().split()))


def _names(phrase):
    """Keep every recipient when a request shares a contact type across a list."""
    parts = re.split(r"\s*(?:,\s*(?:and\b)?|\band\b|\bor\b|&)\s*", phrase)
    return tuple(re.sub(r"^(?:also |both |for )?(?:the )?", "", p.strip()) for p in parts if p.strip())


def _recipients(before, after):
    """A blank name permits a generic lookup. No names means an unresolved request."""
    front = re.match(r"for (.+?),\s*(?:what|which|list|give|show|provide)\b", before)
    if front:
        return _names(front.group(1))

    # A named prefix takes precedence over context like "for short closures".
    prefix = re.split(r"\b(?:what|which|is|are|give|list|provide|show|need)\b", before)[-1].strip()
    prefix = re.sub(r"^(?:me\b\s*)?(?:(?:the|their|all)\b\s*)?", "", prefix)
    if prefix and prefix not in _QUALIFIERS:
        return _names(prefix)

    # "Which number reaches X?", "What number can I reach X at?" or "... for X?"
    after = re.sub(r"^(?:(?:should|could|can|do) (?:i|we)|(?:i|we) can) ", "", after.strip())
    after = re.sub(r"^(?:call|dial|use|is|are) (?=for |to )", "", after)
    suffix = re.fullmatch(r"(?:for|of|belongs? to|(?:to )?(?:reach(?:es)?|contacts?|calls?|email)) "
                          r"(.+?)(?: at)?", after)
    if suffix:
        return _names(suffix.group(1))
    subject = re.match(r"(?:do|does) (.+?) use\b", after)
    if subject:
        return _names(subject.group(1))
    # Unknown wording can hide a recipient. Never silently use any contact in the hit.
    if not re.fullmatch(r"(?:call|dial|use|(?:is |are )?(?:published|listed|available|provided))?", after):
        return ()
    return (prefix,)


def _requests(question):
    """Scope each request to its clause. Adjacent types can share a recipient list."""
    # Keep the recipient in "phone no. for X" in the same clause as the lookup.
    question = re.sub(rf"\b({_PHONE_LABEL}[ -]+nos?)\.", r"\1", question)
    for clause in re.split(r"[;?!]|\.(?: |$)", question):
        clause = clause.strip()
        kinds = set()
        end = 0
        for match in _KIND.finditer(clause):
            if match[0] in ("number", "numbers", "hotline", "hotlines"):
                if not re.search(r"\b(?:what|which) (?:\w+ ){0,3}$", clause[:match.start()]):
                    continue
            gap = clause[end:match.start()]
            if not kinds:
                before = gap
            elif re.fullmatch(r"\s*(?:and|or|,)\s*(?:the\s+)?", gap):
                # "A's phone number and email address for B" has two owners.
                # With no A, the trailing "for B" applies to both types.
                left = _recipients(before, "")
                if left != ("",) and re.match(r" (?:for|of) ", clause[match.end():]):
                    yield kinds, left
                    before = ""
                    kinds = set()
            else:
                # "phone for A and B, and email for C" keeps A and B together.
                # "phone and for B, list the email" starts the next clause at "and".
                breaks = list(re.finditer(r",?\s*\b(?:and|or)\b|,", gap))
                if not breaks:
                    yield kinds, ()
                    return
                split = breaks[0] if not gap[:breaks[0].start()].strip() else breaks[-1]
                yield kinds, _recipients(before, gap[:split.start()])
                before = gap[split.end():].strip()
                kinds = set()
            kinds.add(match.lastgroup)
            end = match.end()
        if kinds:
            yield kinds, _recipients(before, clause[end:])


def _is_phone(text, entry, start):
    if _OTHER_BEFORE.search(text[:start]) or _OTHER_AFTER.match(text, entry.end()):
        return False
    # Bare digit strings need a phone cue even when preceded by a recipient name.
    if entry["cue"] or not entry["phone"].isdigit():
        return True
    return bool(re.search(r"\b(?:call|dial|contact) (?:the )?$", text[:start]))


def _has_values(kinds, recipient, texts):
    if not recipient:
        if "email" in kinds and not any(re.search(_EMAIL, text) for text in texts):
            return False
        return "phone" not in kinds or any(_is_phone(text, m, m.start()) for text in texts
                                           for m in _GENERIC_PHONE.finditer(text))

    # A new label or intervening sentence ends the contact list.
    label = re.compile(rf"\b{re.escape(recipient)}\b(?: can be reached)?[\s,:#–—-]*")
    found = set()
    for text in texts:
        for name in label.finditer(text):
            entry = _ENTRY.match(text, name.end())
            while entry:
                if entry["email"] or _is_phone(text, entry, name.start()):
                    found.add(entry.lastgroup)
                if kinds <= found:
                    return True
                join = _JOIN.match(text, entry.end())
                entry = join and _ENTRY.match(text, join.end())
    return False


_DEFINITION_LOCATION = re.compile(r"\bwhere\b[^?.!]*\bdefined\b", re.I)
_REFERENCE = re.compile(r"\bdefined (?:in|under|by|at) (?:\d+ CFR |§\s*|section )\d", re.I)
_STAFF_LOOKUP = re.compile(r"\b(?:who|which (?:employees?|officers?|staff(?: members?)?|person|"
                           r"technicians?|managers?))\b")
_ROSTER = re.compile(r"\b(?:on[ -](?:duty|call|shift)|covering|staffing|scheduled|rostered|working)\b")
_LIVE = re.compile(r"\b(?:now|today|tonight|currently|at present|this (?:morning|afternoon|evening|shift))\b")


def _requests_live_staff(question):
    """An assignment policy cannot establish the identity of staff on the current shift."""
    text = _normalize(re.sub(r"\bwho['’]s\b", "who is", question, flags=re.I))
    for clause in re.split(r"[?;!]", text):
        lookup = _STAFF_LOOKUP.search(clause)
        if not lookup or not _ROSTER.search(clause):
            continue
        if _LIVE.search(clause):
            return True
        # "Who is on duty?" asks about a current shift even without "now".
        # Preserve hypothetical and habitual questions about the procedure.
        present = re.match(r"\s+(?:is|are)\s+", clause[lookup.end():])
        if (present and _ROSTER.match(clause, lookup.end() + present.end())
                and not re.search(r"\b(?:if|when|whenever|normally|usually|typically|generally)\b", clause)):
            return True
    return False


def _reference_selection(question, hits, chosen, links):
    """A definition of an incidental noun cannot establish a requested cross-reference."""
    if not _DEFINITION_LOCATION.search(question):
        return chosen
    question = _normalize(question)
    subjects = {}
    for i, hit in enumerate(hits):
        if hit["citation"]["authority"] != "regulation":
            continue
        text = _normalize(hit["text"])
        match = _REFERENCE.search(text)
        if match:
            before = re.sub(r"\s+(?:as(?: that term is)?|is)$", "", text[:match.start()].strip())
            subjects[i] = " ".join(before.split()[-2:])
    references = {i for i, subject in subjects.items() if subject
                  and re.search(r"\b" + re.escape(subject) + r"\b", question)}
    if not references:
        return chosen
    if not references <= chosen:
        return set()
    parents = {links[i] for i in references if i in links}
    scopes = {(hits[i]["citation"]["source_id"], hits[i]["citation"]["edition"]) for i in parents}
    broad = re.search(r"\b(?:all|each|every|both|other|general|otherwise|scope|compare)\b", question)
    for i in chosen - references - parents:
        definition = re.match(r"^([\w -]+) means\b", _normalize(hits[i]["text"]))
        if definition and definition[1] not in question and not broad:
            chosen.remove(i)
        elif i in subjects and not broad:
            # Siblings and standalone scope paragraphs can reference a different
            # term. Keep other sections, operative parents and requested terms.
            ref = hits[i]["citation"]
            same_section = (ref["source_id"], ref["edition"]) in scopes
            mentioned = any(word in question for word in subjects[i].split() if len(word) >= 4)
            if not mentioned and (links.get(i) in parents or (same_section and i not in links)):
                chosen.remove(i)
    return chosen


def _single_assignment(question, hits, chosen):
    requested = assignment_events(question)
    if requested and all(h["citation"]["authority"] == "historical_manual" for h in hits):
        covered = set().union(*(assignment_events(hits[i]["text"]) for i in chosen))
        if not requested <= covered:
            return set()
    direct = assignment_event(question, hits)
    if direct is None:
        return chosen
    ref = hits[direct]["citation"]
    if any(any(hits[i]["citation"].get(k) != ref.get(k) for k in ("source_id", "edition", "anchor"))
           for i in chosen):
        return chosen
    return chosen & {direct}


def guard(question, hits, selected):
    """Close dependencies inside the verified shortlist and veto absent values."""
    if not selected or _requests_live_staff(question):
        return "abstain", []
    links = parent_links(hits)
    chosen = _reference_selection(question, hits, set(selected), links)
    chosen = _single_assignment(question, hits, chosen)
    matched = alternatives(question, hits)
    if matched:
        if not matched.keys() <= chosen:
            return "abstain", []
        parent = links[next(iter(matched))]
        chosen -= {i for i in chosen if links.get(i) == parent and i not in matched and i not in links.values()}
    if not chosen:
        return "abstain", []
    if asks_for_contingency(question) and all(h["citation"]["authority"] == "historical_manual" for h in hits):
        pair = procedure_pair(question, hits)
        if not pair or not set(pair) <= chosen:
            return "abstain", []
    pending = list(chosen)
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
    for kinds, recipients in _requests(_normalize(question)):
        if not recipients or not all(_has_values(kinds, name, texts) for name in recipients):
            return "abstain", []
    return "supported", sorted(chosen)
