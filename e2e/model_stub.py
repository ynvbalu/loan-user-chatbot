"""Scripted model responses at the SDK transport boundary, only in the test process."""
import json
import re
from unittest.mock import patch

import httpx2


def extract(prompt):
    text = prompt.split("Input:", 1)[1].splitlines()[0].strip()
    if "fromUsername" in prompt:
        source, target = re.findall(r"alex|linda", text, re.I)
        return {"fromUsername": source, "toUsername": target}
    result = {"username": re.search(r"alex|linda|nobody", text, re.I).group()}
    if "oooStatus" in prompt:
        result["oooStatus"] = "available" not in text.lower()
    return result


def decide(messages):
    last = messages[-1]
    if last["role"] == "tool":
        # Echo the real result. No business facts come from the stub.
        return last["content"]
    text = last["content"].lower()
    earlier = [m["content"].lower() for m in messages[:-1] if m["role"] == "user"]
    if text.startswith("padding"):
        return "Recorded."
    if text == "history check":
        return f"History pairs: {len(earlier)}. Oldest: {earlier[0][:9] if earlier else 'none'}."
    if text == "count users":
        return "get_user_count", ""
    if text.startswith("transfer loan #"):
        # Simulate a model that incorrectly broadens a selected loan to all loans.
        return "transfer_loan", "Transfer loans from Alex to Linda"
    if text.startswith("since alex is ooo,"):
        return "transfer_loan", "Transfer loans from Alex to Linda"
    if text.startswith("then make linda"):
        return "set_user_ooo", "Mark Linda as out of office"
    if text.startswith("transfer loans from"):
        return "transfer_loan", text
    if text.startswith("mark"):
        return "set_user_ooo", text
    reference = re.search(r"Last verified username: (alex|linda)\.", messages[0]["content"])
    names = re.findall(r"alex|linda|nobody", text)
    if not names and reference:
        names = [reference.group(1)]
    if not names:
        return "Which username do you mean?"
    if text.startswith("transfer his"):
        if not reference:
            return "Which username do you mean?"
        return "transfer_loan", f"Transfer loans from {reference.group(1)} to linda"
    if "loans" in text:
        return "check_user_loans", f"How many loans does {names[-1]} have?"
    return "check_user_ooo", f"Is {names[-1]} OOO?"


def install(provider):
    def respond(request):
        body = json.loads(request.content)
        host = "api.mistral.ai" if provider == "mistral" else "api.openai.com"
        assert request.url.host == host and request.url.path == "/v1/chat/completions"
        messages = body["messages"]
        if not body.get("stream"):
            schema = body.get("response_format", {}).get("json_schema", {}).get("name")
            if schema == "exception_review":
                payload = json.loads(messages[-1]["content"])
                assert provider == "mistral" and "tools" not in body
                assert set(payload) == {"required", "reported", "rules"}
                assert set(payload["rules"]) == {"all_required", "if_missing"}
                assert "2026" not in messages[-1]["content"]
                missing = [name for name in payload["required"] if name not in payload["reported"]]
                fields = {"action": "request_receipts" if missing else "check_documents", "missing": missing,
                          "supporting_rule": "if_missing" if missing else "all_required"}
            elif schema == "policy_selection":
                payload = json.loads(messages[-1]["content"])
                assert provider == "mistral" and "tools" not in body and set(payload) == {"product", "clauses", "options"}
                assert payload["product"] in ("Home loan", "Business loan") and len(payload["clauses"]) in (2, 4)
                home = payload["product"] == "Home loan"
                assert "Home loan 7 business days" not in json.dumps(payload)
                refs = dict(document_row="R1" if home else "R3", all_required="D3", if_missing="M1")
                if len(payload["clauses"]) == 4:
                    refs.update(target_row="B1" if home else "B3", day_zero="T2", count_forward="T3", weekdays="H1",
                                holiday_calendar="H2", pause="H3", resume="H4")
                assert all(ref in payload["options"] for ref in refs.values())
                extra = ["Property summary", "Valuation"] if home else ["Business profile", "Cash-flow summary"]
                fields = {"required_items": ["Application form", "Income summary", *extra],
                          "review_owner": "Housing desk" if home else "Enterprise desk",
                          "business_days": (5 if home else 4) if len(payload["clauses"]) == 4 else None,
                          "rule_refs": refs}
            elif schema == "application_facts":
                pages = json.loads(messages[-1]["content"])
                assert provider == "mistral" and "tools" not in body
                product = next(p for p in ("Home loan", "Business loan", "Equipment loan")
                               if "Facility: " + p in pages[0]["text"])
                requested = re.search(r"we seek ((?:USD|CAD) [0-9,.]+)", pages[0]["text"]).group(1)
                examples = [
                    ("product", 1, product, "Facility: " + product),
                    ("asset_cost", 1, "USD 75,000", "Costs USD 75,000"),
                    ("amount", 1, requested, "we seek " + requested),
                    ("reference", 2, "JW-021", "Dossier JW-021"),
                ]
                has_terms = "36 months at 6.5%" in pages[0]["text"]
                if "Financing sought" in pages[1]["text"]:
                    examples.append(("amount", 2, "USD 49,000", "Financing sought USD 49,000"))
                if has_terms:
                    received = "30 November 2026" if "Received 30 November 2026" in pages[0]["text"] else "7 December 2026"
                    examples.extend([
                        ("term", 1, "36 months", "36 months at 6.5%"),
                        ("rate", 1, "6.5%", "36 months at 6.5%"),
                        ("received", 1, received, "Received " + received),
                    ])
                for label in ("Application form", "Income summary", "Business profile", "Cash-flow summary",
                              "Property summary", "Valuation"):
                    if label in pages[1]["text"]:
                        day = "9 December 2026" if label in ("Cash-flow summary", "Valuation") else "7 December 2026"
                        examples.append(("item:" + label, 2, day, label + " received " + day))
                assert all(quote in pages[page - 1]["text"] for _, page, _, quote in examples)
                fields = {"facts": [dict(field=field, page=page, value=value, quote=quote,
                                         uncertain=not has_terms and field == "amount" and page == 2)
                                    for field, page, value, quote in examples]}
            else:
                fields = extract(messages[-1]["content"])
            message = {"role": "assistant", "content": json.dumps(fields)}
            usage = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}
            return httpx2.Response(200, json={"usage": usage, "choices": [
                {"index": 0, "finish_reason": "stop", "message": message}
            ]})

        answer = decide(messages)
        delta = {"role": "assistant"}
        if isinstance(answer, str):
            delta["content"] = answer
            finish = "stop"
        else:
            name, text = answer
            assert name in [t["function"]["name"] for t in body["tools"]]
            delta["tool_calls"] = [{
                "index": 0, "id": "call00001", "type": "function",
                "function": {"name": name, "arguments": json.dumps({"input_str": text})},
            }]
            finish = "tool_calls"
        chunk = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        usage = {"prompt_tokens": 20, "completion_tokens": 5, "total_tokens": 25}
        if provider == "openai":
            assert body["stream_options"]["include_usage"]
            chunks = [chunk, {"choices": [], "usage": usage}]
        else:
            assert "stream_options" not in body
            chunks = [{**chunk, "usage": usage}]
        stream = "".join("data: " + json.dumps(item) + "\n\n" for item in chunks)
        return httpx2.Response(200, headers={"Content-Type": "text/event-stream"},
                               content=stream + "data: [DONE]\n\n")

    # Intercept both agent streaming and synchronous extraction without mocking Spring.
    patch.object(httpx2.HTTPTransport, "handle_request", side_effect=respond).start()
    patch.object(httpx2.AsyncHTTPTransport, "handle_async_request", side_effect=respond).start()
