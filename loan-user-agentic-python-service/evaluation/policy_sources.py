"""Export only the reviewed, public checklist and timing clauses for the browser."""
import json

from src.rag.ingestion import ingest
from src.review.policy_retrieval import retrieve


def reviewed_quotes(library: dict) -> dict[str, dict[str, str]]:
    references = {}
    for status in ("active", "archived"):
        for key, doc in library[status].items():
            if doc["document_id"] in ("DOC-012", "SLA-009"):
                _, clauses = retrieve(library, doc["document_id"], doc["effective_from"])
                references[key] = {c.section: c.quote for c in clauses}
    return references


if __name__ == "__main__":
    print(json.dumps(reviewed_quotes(ingest()), ensure_ascii=False, indent=2, sort_keys=True))
