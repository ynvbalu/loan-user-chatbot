"""Measure passage preservation independently of the production splitters."""

import json
import re
from collections import defaultdict
from pathlib import Path

from src.rag.chunking import OUTPUT, STRATEGIES
from src.rag.ingestion import IngestionError, ingest

ANSWERS = Path(__file__).with_name("expected_evidence.json")


def location(record):
    return record["document_id"], record["version"], record["section"], record.get("page")


def compare(snapshot, result, answers):
    """Count each evidence reference and source row once, even in overlapping windows."""
    if (result.get("status") != "ready" or result.get("as_of") != snapshot["as_of"]
            or set(result["strategies"]) != set(STRATEGIES)):
        raise ValueError("Incomplete or outdated comparison")
    sections = {}
    for status in ("active", "archived"):
        for doc in snapshot[status].values():
            for section in doc["sections"]:
                sections[location(doc | section)] = (status, doc["sha256"], section["text"])

    references = [ref for answer in answers.values() for ref in answer["evidence"]]
    table = [
        (key, line)
        for key, (_, _, text) in sections.items()
        for line in text.splitlines()
        if line.startswith("|") and line.endswith("|") and not re.fullmatch(r"[| -]+", line)
    ]
    report = {}
    for name, groups in result["strategies"].items():
        passages = defaultdict(list)
        for status in ("active", "archived"):
            for chunk in groups[status]:
                key = location(chunk)
                expected_status, digest, text = sections[key]
                if (status != expected_status or chunk["sha256"] != digest
                        or chunk["text"] != text[chunk["start"]:chunk["end"]]):
                    raise ValueError("Stale chunk")
                passages[key].append(chunk["text"])
        if passages.keys() != sections.keys():
            raise ValueError("Incomplete comparison")
        report[name] = {
            "references": len(references),
            "intact_references": sum(
                any(ref["anchor"] in " ".join(p.split()) for p in passages[location(ref)])
                for ref in references
            ),
            "markdown_rows": len(table),
            "intact_rows": sum(any(row in p for p in passages[key]) for key, row in table),
        }
    return report


if __name__ == "__main__":
    try:
        data = json.loads(OUTPUT.read_bytes())
        print(json.dumps(compare(ingest(), data, json.loads(ANSWERS.read_bytes())), indent=2))
    except (IngestionError, OSError, ValueError, KeyError, TypeError):
        raise SystemExit("Comparison unavailable. Check the library and rerun chunking.") from None
