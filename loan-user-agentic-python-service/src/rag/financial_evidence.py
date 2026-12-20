"""Select verified passages only, shared by financial chat and evaluation."""
import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.core import retrieval_details
from src.core.prompt_loader import load_financial_check
from src.core.turn_deadline import remaining
from src.rag import chat
from src.rag.financial import CATALOG
from src.rag.financial_clauses import alternatives, assignment_event, parent_links, procedure_pair
from src.rag.financial_guards import guard

VERSION = "v6"
PROCEDURE_VERSION = "v5"
FOCUS_NOTE = ("\nOnly the listed labels can support the answer. Other passages marked context_only "
              "show surrounding text. Verify every requested fact in the eligible passages. "
              "Return an empty group for any fact they do not establish.")


def selection_format(labels):
    """Constrain the provider to the current shortlist. Still validate every reply locally."""
    group = {"type": "array", "items": {"type": "string", "enum": list(labels)}}
    schema = {"type": "object", "additionalProperties": False, "required": ["parts"],
              "properties": {"parts": {"type": "array", "minItems": 1, "items": group}}}
    return {"type": "json_schema", "json_schema": {"name": "financial_evidence",
                                                    "strict": True, "schema": schema}}


def eligible_labels(hits, direct, steps):
    """Keep the original labels when a manual event has a unique source match."""
    focus = set(steps)
    if direct is not None:
        focus.add(direct)
    return [f"E{i + 1}" for i in range(len(hits)) if not focus or i in focus]


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field")
    return dict(pairs)


def _selection(content, evidence):
    """Validate every group and keep its original labels through local filtering."""
    try:
        body = json.loads(content, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return "invalid_json", []
    if (not isinstance(body, dict) or set(body) != {"parts"}
            or not isinstance(body["parts"], list) or not body["parts"]):
        return "invalid_shape", []
    for group in body["parts"]:
        if not isinstance(group, list):
            return "invalid_shape", []
        if (any(not isinstance(label, str) or label not in evidence for label in group)
                or len(set(group)) != len(group)):
            return "invalid_citation", []
    if [] in body["parts"]:
        return "abstain", []
    return "supported", body["parts"]


def classify(question, hits, model, budget):
    """Only verified hits and the question enter the classifier, never the scoring key."""
    evidence = {}
    for i, hit in enumerate(hits, 1):
        citation = hit["citation"]
        fields = ("source_id", "edition", "historical", "authority", "anchor", "parent_anchors",
                  "heading", "page")
        evidence[f"E{i}"] = {**{k: citation[k] for k in fields if k in citation}, "text": hit["text"]}
    if not evidence:
        return "empty_scope", []
    for child, parent in parent_links(hits).items():
        evidence[f"E{child + 1}"]["lead_in"] = f"E{parent + 1}"
    for i, number in alternatives(question, hits).items():
        evidence[f"E{i + 1}"]["alternative"] = number
    direct = assignment_event(question, hits)
    if direct is not None:
        evidence[f"E{direct + 1}"]["event_match"] = True
    steps = procedure_pair(question, hits)
    choices = eligible_labels(hits, direct, steps)
    for label in evidence.keys() - set(choices):
        evidence[label]["context_only"] = True
    if len(steps) == 2:
        first, following = (f"E{i + 1}" for i in steps)
        evidence[first]["next_step"] = following
        evidence[following]["previous_step"] = first
    # The catalog supplies names for numeric references without adding evidence.
    sources = {row["source_id"] for row in evidence.values()}
    editions = {(s.issuer, s.edition) for s in CATALOG if s.identifier in sources}
    directory = {s.identifier: s.title for s in CATALOG if (s.issuer, s.edition) in editions}
    data = {"question": question, "section_directory": directory, "passages": evidence}
    version = PROCEDURE_VERSION if len(steps) == 2 else VERSION
    instructions = load_financial_check(version).format(choices=", ".join(choices))
    if len(choices) < len(evidence):
        instructions += FOCUS_NOTE
    messages = [
        SystemMessage(content=instructions),
        HumanMessage(content=json.dumps(data, ensure_ascii=False)),
    ]
    from src.core.context import ContextLimitExceeded

    response_format = selection_format(choices)
    try:
        budget.remaining_tokens(messages, tool_tokens=len(json.dumps(response_format).encode()))
    except ContextLimitExceeded:
        return "context_limit", []
    remaining()
    try:
        reply = model.invoke(messages, response_format=response_format)
    except Exception:
        raise chat.AnswerError("Evidence check failed") from None
    remaining()
    if (trace := retrieval_details.current.get()) and trace.ranking:
        trace.sent.update(h["citation"]["chunk_id"] for h in hits)
    if not chat.valid_completion(reply) or not isinstance(reply.content, str):
        return "invalid_completion", []
    decision, parts = _selection(reply.content, choices)
    if decision != "supported":
        return decision, []
    positions = {label: i for i, label in enumerate(evidence)}
    groups = [{positions[label] for label in group} for group in parts]
    decision, selected = guard(question, hits, sorted(set().union(*groups)))
    if decision == "supported":
        # Pruning a sibling can erase all evidence for one requested fact.
        # A shared lead-in alone cannot replace the item it introduced.
        links = parent_links(hits)
        for group in groups:
            items = group - {links[i] for i in group if i in links}
            if items.isdisjoint(selected):
                return "abstain", []
    return decision, selected
