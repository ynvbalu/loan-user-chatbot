"""Recover related clauses from a verified, scope-filtered financial ranking."""

from collections import defaultdict
import re

from rank_bm25 import BM25Plus

from .hybrid_search import terms

DEPTH = 64
TOP_K = 5


def _path(citation):
    return (citation["source_id"], citation["edition"], citation["authority"],
            *citation.get("parent_anchors", ()), citation["anchor"])


def _families(hits):
    by_path = defaultdict(list)
    children = defaultdict(list)
    for i, hit in enumerate(hits):
        citation = hit["citation"]
        if citation["authority"] != "regulation":
            continue
        path = _path(citation)
        by_path[path].append(i)
        if citation.get("parent_anchors"):
            children[path[:-1]].append(i)
    # A split parent is ambiguous. Never equate commentary IDs with rule anchors.
    return {by_path[path][0]: members for path, members in children.items()
            if len(by_path[path]) == 1 and hits[by_path[path][0]]["text"].rstrip().endswith(":")}


def parent_links(hits):
    """Map list items to the unique lead-in among the actual classifier inputs."""
    return {child: parent for parent, members in _families(hits).items() for child in members}


def alternatives(question, hits):
    """Match two explicit alternatives to distinct items of one verified list.

    Each item must cover a strict superset of the other items' matching words
    for that part. Never break a tie using rank or the order of the list.
    """
    parts = re.split(r"\bor\b", question, flags=re.I)
    if len(parts) != 2 or re.search(r"\b(?:all|every|other|except|excluding|also|additionally)\b"
                                    r"|[?;]\s*\w", question, re.I):
        return {}
    matches = []
    for parent, members in _families(hits).items():
        if len(members) < 2:
            continue
        shared = _keywords(hits[parent]["text"])
        texts = {i: _keywords(hits[i]["text"]) for i in members}
        choices = {}
        for number, part in enumerate(parts, 1):
            words = _keywords(part) - shared
            overlap = {i: words & text for i, text in texts.items()}
            for i, found in overlap.items():
                if len(found) >= 2 and all(found > value for j, value in overlap.items() if i != j):
                    choices[i] = number
        if len(choices) == 2:
            matches.append(choices)
    return matches[0] if len(matches) == 1 else {}


_DEFAULT = r"\bdefault(?:s|ed)?\b"
_REINSTATEMENT = r"\breinstat(?:ement|ed)\b"
_AFTER = r"(?:\s+again)?\s+after\s+(?:(?:it|the\s+loan)\s+(?:(?:has|was|is)\s+)?)?"
_EVENTS = {
    "new_default": re.compile(_DEFAULT + _AFTER + _REINSTATEMENT, re.I),
    "reinstatement": re.compile(_REINSTATEMENT + _AFTER + r"(?:a\s+|going\s+into\s+)?" + _DEFAULT, re.I),
}


def assignment_events(text):
    """Keep both event orders distinct even though their keywords overlap."""
    return {event for event, pattern in _EVENTS.items() if pattern.search(text)}


def _assignment_term(word):
    term = word.removesuffix("s")
    return "reinstate" if term in ("reinstatement", "reinstated") else term


def assignment_event(question, hits):
    """For a single recipient lookup, prefer the complete event over earlier background."""
    query = " ".join(question.lower().split())
    query = re.sub(r"^(?:under|in|according to) [^,?;]*\b(?:procedures?|manual|guidance|policy|handbook),\s*",
                   "", query)
    if (not re.match(r"^who (?:gets|receives|is assigned)\b", query)
            or not re.search(r"\b(?:when|after|if|once)\b", query)
            or re.search(r"\b(?:and|or|before|except|unless|without)\b|[?;].*\w", query)
            or not all(h["citation"]["authority"] == "historical_manual" for h in hits)):
        return None
    # Retain subject, event and qualifiers, including numbers. Only ignore the
    # question frame and recurrence words when the source states the sequence.
    # "the case" can frame a question whose actual subject is the loan.
    query = re.sub(r"^(who (?:gets|receives|is assigned)) (?:the |a )?case "
                   r"(?=(?:when|if|once|after) (?:a |the )?loan\b)", r"\1 ", query)
    events = assignment_events(query)
    words = {_assignment_term(word) for word in re.findall(r"\w+", query)
             if word not in {"who", "gets", "receives", "is", "assigned", "when", "after", "if",
                             "once", "previously", "again", "the", "a", "an", "it"}}
    if len(words) < 3:
        return None
    direct = set()
    for i, hit in enumerate(hits):
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(hit["text"].lower().split())):
            if (re.search(r"\b(?:after|once|subsequently|again)\b", sentence)
                    and re.search(r"\bassigned to\b", sentence)
                    and events <= assignment_events(sentence)
                    and words <= {_assignment_term(w) for w in re.findall(r"\w+", sentence)}):
                direct.add(i)
    if len(direct) != 1:
        return None
    return direct.pop()


def required_lead_ins(chunks):
    """Identify dependent lists in the reviewed corpus, before top-k truncation.

    A colon followed by semicolon-separated alternatives forms one sentence.
    Headings above a series of full definitions or nested lists are contextual.
    Flag split parents as ambiguous even if only one fragment reaches the shortlist.
    """
    by_path = defaultdict(list)
    children = defaultdict(list)
    for chunk in chunks:
        if chunk["authority"] != "regulation":
            continue
        path = _path(chunk)
        by_path[path].append(chunk)
        if chunk.get("parent_anchors"):
            children[path[:-1]].append(chunk)
    required = {}
    for path, items in children.items():
        if any(row["text"].rstrip().endswith(":") for row in items):
            continue
        if not any(re.search(r";(?:\s+(?:or|and))?\s*$", row["text"], re.I) for row in items):
            continue
        if any(row["text"].rstrip().endswith(":") for row in by_path[path]):
            required[path] = len(by_path[path])
    return required


def mark_dependencies(hits, chunks):
    """Bind dependent hits only to a unique parent from the same verified edition."""
    required = required_lead_ins(chunks)
    for hit in hits:
        citation = hit["citation"]
        count = required.get(_path(citation)[:-1])
        if count:
            citation["requires_lead_in"] = True
            if count > 1:
                citation["ambiguous_lead_in"] = True


_PARAGRAPH = re.compile(r"\b(\d+\.\d+)((?:\s*\([a-z0-9]+\))+)", re.I)
_ITEM = re.compile(r"(?m)^(\d{1,3})\.\s+")
_FAILURE = re.compile(r"\b(?:cannot|can['’]t|unable|unavailable|fails?|not available)\b", re.I)


def named_list(question, hits, families):
    """Reserve a small, explicitly named regulatory list even after a poor rerank."""
    references = {(f"CFPB-{number}", "-".join(re.findall(r"\w+", path.lower())))
                  for number, path in _PARAGRAPH.findall(question)}
    if len(references) != 1:
        return []
    parents = [i for i, h in enumerate(hits) if h["citation"]["authority"] == "regulation"
               and (h["citation"]["source_id"], h["citation"]["anchor"]) in references]
    if len(parents) != 1 or parents[0] not in families:
        return []
    parent = parents[0]
    children = families[parent]
    if len(children) >= TOP_K:
        return []
    return [parent, *sorted(children, key=lambda i: hits[i]["citation"]["anchor"])]


def asks_for_contingency(question):
    return bool(_FAILURE.search(question) and re.search(r"\b(?:if|when|should)\b", question, re.I)
                and re.search(r"\band\b", question, re.I))


def _keywords(text):
    return {word for word in terms(text.lower().replace("-", "")) if len(word) > 3}


def _complete_text(body):
    """Exclude trailing sentence fragments when comparing procedural steps."""
    end = max((m.end() for m in re.finditer(r"[.!?](?=\s|$)", body)), default=0)
    return body[:end]


def procedure_pair(question, hits):
    """Find a primary instruction and its conditional successor on one manual page.

    Overlap may put the same item number in several windows. Keep the most
    complete copy, requiring a finished sentence after the failure condition.
    """
    if not asks_for_contingency(question):
        return []
    pages = defaultdict(dict)
    for i, hit in enumerate(hits):
        ref = hit["citation"]
        if ref["authority"] != "historical_manual" or "page" not in ref:
            continue
        items = pages[(_path(ref), ref["page"])]
        text = hit["text"]
        markers = list(_ITEM.finditer(text))
        for n, marker in enumerate(markers):
            pos = ref.get("start", 0) + marker.start()
            end = markers[n + 1].start() if n + 1 < len(markers) else len(text)
            body = text[marker.end():end].strip()
            if pos not in items or len(body) > len(items[pos][1]):
                items[pos] = (int(marker[1]), body, i)
    matches = []
    requested = _keywords(question)
    for items in pages.values():
        ordered = [items[pos] for pos in sorted(items)]
        for (number, primary, first), (next_number, alternate, second) in zip(ordered, ordered[1:]):
            # A completed heading must not validate terms in a cut-off instruction.
            alternate = _complete_text(alternate)
            if (next_number == number + 1 and _FAILURE.search(alternate)
                    and requested & _keywords(_complete_text(primary)) & _keywords(alternate)):
                matches.append(list(dict.fromkeys([first, second])))
    return matches[0] if len(matches) == 1 else []


def _context(question, hits):
    picked = list(range(min(3, len(hits))))
    families = _families(hits)
    priority = named_list(question, hits, families) or procedure_pair(question, hits)
    if priority:
        return priority
    # Prefer the most specific parent of a highly ranked child. Break ties by
    # the parent's own semantic rank, not the rank of a generic definition.
    related = [p for p, members in families.items() if any(i in picked for i in members)]
    if related:
        parent = min(related, key=lambda p: (
            -len(hits[p]["citation"]["parent_anchors"]), p))
    else:
        parent = next((i for i in picked if i in families), None)
    if parent is not None:
        if parent not in picked:
            picked.append(parent)
        members = families[parent]
        corpus = [terms(hits[i]["text"]) for i in members]
        covered = {word for i, words in zip(members, corpus) if i in picked for word in words}
        query = [word for word in dict.fromkeys(terms(question)) if word not in covered]
        if any(corpus):
            scores = BM25Plus(corpus, delta=0).get_scores(query) if query else [0] * len(members)
            # A two-item list fits in full when one of its children is present.
            for i, score in sorted(zip(members, scores), key=lambda pair: -pair[1]):
                if i not in picked and (score > 0 or len(members) == 2):
                    picked.append(i)
    return picked


def select(question, hits):
    """Recover explicit context first, then fill remaining slots by input rank."""
    picked = _context(question, hits)
    picked.extend(i for i in range(min(TOP_K, len(hits))) if i not in picked)
    return [dict(hits[i], dense_rank=hits[i]["rank"], rank=rank)
            for rank, i in enumerate(picked[:TOP_K], 1)]
