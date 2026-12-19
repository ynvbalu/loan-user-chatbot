"""Select verified passages only, shared by financial chat and evaluation."""
import json

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.prompt_loader import load_financial_check
from src.core.turn_deadline import remaining
from src.rag import chat
from src.rag.financial import CATALOG
from src.rag.financial_clauses import parent_links
from src.rag.financial_guards import guard

VERSION = "v4"


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field")
    return dict(pairs)


def _selection(content, evidence):
    """Validate every group before combining labels. Missing parts veto support."""
    try:
        body = json.loads(content, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return "invalid_json", []
    if (not isinstance(body, dict) or set(body) != {"parts"}
            or not isinstance(body["parts"], list) or not body["parts"]):
        return "invalid_shape", []
    selected = set()
    for group in body["parts"]:
        if not isinstance(group, list):
            return "invalid_shape", []
        if (any(not isinstance(label, str) or label not in evidence for label in group)
                or len(set(group)) != len(group)):
            return "invalid_citation", []
        selected.update(group)
    if [] in body["parts"]:
        return "abstain", []
    return "supported", [i for i, label in enumerate(evidence) if label in selected]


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
    # The catalog supplies names for numeric references without adding evidence.
    sources = {row["source_id"] for row in evidence.values()}
    editions = {(s.issuer, s.edition) for s in CATALOG if s.identifier in sources}
    directory = {s.identifier: s.title for s in CATALOG if (s.issuer, s.edition) in editions}
    data = {"question": question, "section_directory": directory, "passages": evidence}
    messages = [
        SystemMessage(content=load_financial_check(VERSION).format(choices=", ".join(evidence))),
        HumanMessage(content=json.dumps(data, ensure_ascii=False)),
    ]
    from src.core.context import ContextLimitExceeded

    try:
        budget.remaining_tokens(messages)
    except ContextLimitExceeded:
        return "context_limit", []
    remaining()
    try:
        reply = model.invoke(messages, response_format={"type": "json_object"})
    except Exception:
        raise chat.AnswerError("Evidence check failed") from None
    remaining()
    if not chat.valid_completion(reply) or not isinstance(reply.content, str):
        return "invalid_completion", []
    decision, selected = _selection(reply.content, evidence)
    if decision == "supported":
        return guard(question, hits, selected)
    return decision, selected
