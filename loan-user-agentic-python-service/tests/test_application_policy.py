"""Real training PDFs and graph with simulated provider boundaries."""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from langchain_core.messages import AIMessage

from evaluation.policy_sources import reviewed_quotes

from test_application import document
from test_application_extraction import ApplicationFixture, EXTRACT, fact
from src.core import memory
from src.core.token_usage import TokenCallback
from src.rag import ingestion
from src.rag.manifest import OverlappingEditions
from src.review import extraction, policy
from src.review.policy_retrieval import NoCoverage, retrieve

POLICY = EXTRACT + "/policy"
COMMON = ["Application form", "Income summary"]
BUSINESS = [*COMMON, "Business profile", "Cash-flow summary"]
DOCUMENT_REFS = {"document_row": "R3", "all_required": "D3", "if_missing": "M1"}
COMPLETE_REFS = {**DOCUMENT_REFS, "target_row": "B3", "day_zero": "T2", "count_forward": "T3",
                 "weekdays": "H1", "holiday_calendar": "H2", "pause": "H3", "resume": "H4"}


class PolicyFixture(ApplicationFixture):
    @classmethod
    def setUpClass(cls):
        cls.library = policy.ingest()

    def setUp(self):
        super().setUp()
        self.rules = self.enterContext(patch.object(policy, "ingest", return_value=deepcopy(self.library)))
        self.model = Mock()
        self.enterContext(patch.object(policy.chat, "client", return_value=(self.model, Mock())))
        self.choice = dict(required_items=BUSINESS, review_owner="Enterprise desk", business_days=4,
                           rule_refs=COMPLETE_REFS.copy())
        self.policy_headers = {**self.headers, "Content-Type": "application/json", "X-Share-Policy-Product": "mistral"}

        def respond(*args, **kwargs):
            TokenCallback().on_chat_model_start({}, [], run_id=uuid4())
            return AIMessage(content=json.dumps(self.choice))
        self.model.invoke.side_effect = respond

    def prepare(self, product="Business loan", names=BUSINESS, extra=(), received="7 December 2026",
                amount="USD 48,000"):
        facts = [fact("product", product), fact("amount", amount), fact("rate", "6.5% fixed"),
                 fact("term", "36 months"), fact("received", received), fact("reference", "BN-911")]
        for name in names:
            day = "9 December 2026" if name == "Cash-flow summary" else "7 December 2026"
            facts.append(fact("item:" + name, day, f"{name} received {day}", 2))
        facts.extend(extra)
        data = document(*(" ".join(f.quote for f in facts if f.page == page) or "End" for page in (1, 2)))

        def extract(job):
            TokenCallback().on_chat_model_start({}, [], run_id=uuid4())
            return extraction.Extraction(task=job.task, facts=tuple(facts))
        self.worker.side_effect = extract
        self.assertEqual(self.validate(data), "valid")
        self.assertEqual(self.post(data).status_code, 200)

    def check(self, revision=1, **headers):
        return self.api.post(POLICY, headers={**self.policy_headers, **headers}, json={"revision": revision})

    def recover(self, revision=1):
        return self.api.get(POLICY, headers=self.headers, params={"revision": revision})

    def verify(self, revision=1, **headers):
        return self.api.get(POLICY + "/verify", headers={**self.headers, **headers}, params={"revision": revision})


class PolicyTests(PolicyFixture):
    def test_browser_references_match_all_reviewed_policy_quotes(self):
        path = Path(__file__).resolve().parents[2] / "loan-user-frontend/src/services/policySources.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), reviewed_quotes(self.library))

    def test_verification_reads_fresh_sources_without_consuming_a_turn(self):
        self.prepare()
        self.assertEqual(self.verify().status_code, 410)
        self.rules.assert_not_called()
        original = self.check().json()
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "jack")
        response = self.verify()
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), dict(original, verified_against_sources=True, replayed=True,
                                               model_calls=0, transfer_cancelled=False))
        self.assertFalse(self.recover().json()["verified_against_sources"])
        self.assertFalse(self.check().json()["verified_against_sources"])
        self.assertEqual(self.rules.call_count, 2)
        self.model.invoke.assert_called_once()
        self.assertIs(chat.pending, pending)

    def test_ambiguous_policy_requests_do_not_select_recover_or_verify(self):
        self.prepare()
        chat = memory.conversation(self.session)
        pending = chat.pending = memory.Transfer("alex", "jack")

        def reject(response):
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertNotIn("checklist", response.text)

        def duplicates(headers):
            for key in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
                other = [(key, str(uuid4()))]
                yield list(headers.items()) + other
                yield other + list(headers.items())

        for headers in duplicates(self.policy_headers):
            reject(self.api.post(POLICY, headers=headers, json={"revision": 1}))
        reject(self.api.post(POLICY + "?revision=2", headers=self.policy_headers, json={"revision": 1}))
        self.model.invoke.assert_not_called()
        self.rules.assert_not_called()
        self.assertIs(chat.pending, pending)

        self.assertEqual(self.check().status_code, 200)
        chat.pending = pending
        for path in (POLICY, POLICY + "/verify"):
            for headers in duplicates(self.headers):
                reject(self.api.get(path, headers=headers, params={"revision": 1}))
            for query in ("revision=2&revision=1", "revision=1&revision=2", "revision=1.0"):
                reject(self.api.get(path + "?" + query, headers=self.headers))
        self.rules.assert_called_once()
        self.model.invoke.assert_called_once()
        self.assertIs(chat.pending, pending)
        self.assertTrue(self.verify().json()["verified_against_sources"])
        self.assertIs(chat.pending, pending)

    def test_verification_supports_a_missing_item_without_disclosing_timing(self):
        self.prepare(names=BUSINESS[:-1])
        self.choice.update(business_days=None, rule_refs=DOCUMENT_REFS.copy())
        first = self.check().json()
        verified = self.verify().json()
        self.assertTrue(verified["verified_against_sources"])
        self.assertEqual(verified["checklist"], first["checklist"])
        self.assertIsNone(verified["checklist"]["business_days"])
        self.assertEqual(len(verified["checklist"]["clauses"]), 2)
        self.model.invoke.assert_called_once()

    def test_verification_withholds_changed_sources_and_can_retry_without_a_model(self):
        self.prepare()
        report = self.check().json()["checklist"]
        doc = self.rules.return_value["active"]["SLA-009@2.0"]
        section = doc["sections"][0]
        original = section["text"]
        section["text"] = original.replace("4 business days", "8 business days")
        response = self.verify()
        self.assertEqual(response.status_code, 412)
        self.assertNotIn("business days", response.text)
        self.assertEqual(self.recover().json()["checklist"], report)
        section["text"] = original
        with patch.object(policy, "ingest", side_effect=RuntimeError("private")):
            outage = self.verify()
            self.assertEqual(outage.status_code, 503)
            self.assertNotIn("private", outage.text)
        self.assertTrue(self.verify().json()["verified_against_sources"])
        self.model.invoke.assert_called_once()

    def test_verification_rejects_changed_saved_evidence_and_identity(self):
        self.prepare()
        self.check()
        receipt = memory.conversation(self.session).review_receipt(self.key)
        saved = receipt.policy_result
        for change in (dict(revision=2), dict(extraction_id=uuid4()), dict(validation_id=uuid4()),
                       dict(checklist=saved.checklist.model_copy(update={"product_page": 2})),
                       dict(checklist=saved.checklist.model_copy(update={"rules": {}}))):
            with self.subTest(change=next(iter(change))):
                receipt.policy_result = saved.model_copy(update=change)
                self.assertEqual(self.verify().status_code, 412)
        self.model.invoke.assert_called_once()

    def test_verification_requires_a_current_supported_receipt(self):
        self.prepare()
        self.choice["rule_refs"]["target_row"] = "B1"
        self.assertIsNone(self.check().json()["checklist"])
        self.assertEqual(self.verify().status_code, 422)
        for key, value, code in (("Origin", "https://outside.example", 403),
                                 ("X-Review-Session", str(uuid4()), 410), ("X-Validation-Request", str(uuid4()), 410),
                                 ("X-Review-Request", str(uuid4()), 410)):
            self.assertEqual(self.verify(**{key: value}).status_code, code)
        self.assertEqual(self.verify(2).status_code, 409)
        self.api.delete(self.reset)
        self.assertEqual(self.verify().status_code, 410)
        self.rules.assert_called_once()
        self.model.invoke.assert_called_once()

    def test_complete_uses_cited_tables_and_sends_no_file_or_session(self):
        self.prepare()
        result = self.check()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        body = result.json()
        self.assertEqual(body["decisions"][-1]["step"], "cite")
        self.assertEqual(body["model_calls"], 1)
        report = body["checklist"]
        self.assertEqual((report["owner"], report["business_days"]), ("Enterprise desk", 4))
        self.assertEqual(report["items"][-1], dict(name="Cash-flow summary", page=2, received="2026-12-09"))
        self.assertEqual([(c["document_id"], c["version"], c["page"]) for c in report["clauses"]],
                         [("DOC-012", "1.0", 2), ("DOC-012", "1.0", 3), ("SLA-009", "2.0", 2), ("SLA-009", "2.0", 3)])
        self.assertIn("Product Target Clock starts", report["clauses"][2]["quote"])
        self.assertIn("documented hold", report["clauses"][3]["quote"])
        messages, = self.model.invoke.call_args.args
        data = json.loads(messages[1].content)
        options = data.pop("options")
        self.assertEqual(data, {"product": "Business loan", "clauses": report["clauses"]})
        self.assertEqual(report["rules"], {k: options[v] for k, v in COMPLETE_REFS.items()})
        self.assertEqual(report["rules"]["target_row"], "Business loan 4 business days Complete file received")
        self.assertIn("full business day", report["rules"]["pause"])
        self.assertIn("Retain days", report["rules"]["resume"])
        schema = self.model.invoke.call_args.kwargs["response_format"]["json_schema"]["schema"]
        self.assertEqual(schema["properties"]["rule_refs"]["properties"]["document_row"]["enum"],
                         ["R1", "R2", "R3"])
        self.assertEqual(set(self.model.invoke.call_args.kwargs), {"response_format"})
        for private in (str(self.session), "BN-911", "48,000", "7 December 2026"):
            self.assertNotIn(private, str(messages))

    def test_missing_item_withholds_target_and_replays_without_cancelling_later_transfer(self):
        self.prepare(names=BUSINESS[:-1])
        self.choice["business_days"] = None
        self.choice["rule_refs"] = DOCUMENT_REFS.copy()
        chat = memory.conversation(self.session)
        chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.recover().status_code, 410)
        self.assertIsNotNone(chat.pending)
        body = self.check().json()
        self.assertTrue(body["transfer_cancelled"])
        self.assertIsNone(chat.pending)
        self.assertEqual(body["decisions"][-1]["step"], "needs_evidence")
        report = body["checklist"]
        self.assertEqual([i["name"] for i in report["items"] if not i["received"]], ["Cash-flow summary"])
        self.assertIsNone(report["business_days"])
        self.assertEqual(len(report["clauses"]), 2)
        self.assertIsNone(report["complete_date"])
        self.assertIsNone(report["timing_edition"])
        self.assertEqual(set(report["rules"]), set(DOCUMENT_REFS))
        self.assertIn("request only the missing items", report["rules"]["if_missing"])
        payload = json.loads(self.model.invoke.call_args.args[0][1].content)
        self.assertFalse(any(k.startswith(("B", "T", "H")) for k in payload["options"]))
        self.assertNotIn("Product Target", str(self.model.invoke.call_args))
        later = chat.pending = memory.Transfer("alex", "jack")
        for response in (self.check(), self.recover()):
            self.assertEqual(response.json(), dict(body, replayed=True, model_calls=0, transfer_cancelled=False))
        self.assertIs(chat.pending, later)
        self.model.invoke.assert_called_once()
        self.api.delete(self.reset)
        self.assertEqual(self.recover().status_code, 410)

    def test_selection_uses_exact_page_and_reopening_invalidates_receipt(self):
        self.prepare("Equipment loan", extra=(fact("product", "Business loan", page=2),))
        self.assertEqual(self.check().status_code, 422)
        self.model.invoke.assert_not_called()
        self.assertEqual(self.answer(dict(revision=1, key="product", action="select", evidence_index=1)).status_code, 200)
        self.assertEqual(self.check().status_code, 409)
        self.assertEqual(self.check(2).json()["checklist"]["product_page"], 2)
        self.assertEqual(self.verify(2).json()["checklist"]["product_page"], 2)
        self.assertEqual(self.answer(dict(revision=2, key="product", action="reopen")).status_code, 200)
        self.assertEqual(self.recover(2).status_code, 409)
        self.assertEqual(self.verify(2).status_code, 409)
        self.assertEqual(self.check(3).status_code, 422)
        self.model.invoke.assert_called_once()

    def test_no_client_facts_foreign_origin_wrong_session_or_implicit_consent(self):
        self.prepare()
        for key, value, code in (("X-Share-Policy-Product", "", 422), ("Origin", "https://outside.example", 403),
                                 ("X-Review-Session", str(uuid4()), 410), ("X-Validation-Request", str(uuid4()), 410),
                                 ("X-Review-Request", str(uuid4()), 410)):
            self.assertEqual(self.check(**{key: value}).status_code, code)
        for payload in ({"revision": True}, {"revision": 1, "product": "Personal loan"}):
            self.assertEqual(self.api.post(POLICY, headers=self.policy_headers, json=payload).status_code, 422)
        self.rules.assert_not_called()
        self.model.invoke.assert_not_called()

    def test_home_target_changes_at_boundary_even_when_both_editions_exist(self):
        for day, version, page, days in (("2026-11-30", "1.0", 1, 7), ("2026-12-01", "2.0", 2, 5)):
            edition, clauses = retrieve(self.library, "SLA-009", day)
            self.assertEqual((edition.version, clauses[0].page), (version, page))
            self.assertIn(f"Home loan {days} business days", clauses[0].quote)
        for day in ("2026-08-31", "2026-12-14"):
            with self.assertRaises(NoCoverage):
                retrieve(self.library, "SLA-009", day)

    def test_no_dated_checklist_does_not_fall_forward_or_call_model(self):
        self.prepare(received="30 November 2026")
        result = self.check().json()
        self.assertEqual(result["issue"], "no_checklist")
        self.assertEqual(result["model_calls"], 0)
        self.assertIsNone(result["checklist"])
        self.model.invoke.assert_not_called()

    def test_completion_uses_required_items_and_preserves_the_dated_rule_on_recovery(self):
        self.prepare(extra=(fact("item:Valuation", "11 December 2026", "Valuation received 11 December 2026", 2),))
        # Simulate a new edition after initial submission, before the last required receipt.
        snapshot = self.rules.return_value
        old = snapshot["active"].pop("SLA-009@2.0")
        snapshot["archived"]["SLA-009@2.0"] = dict(old, status="archived", effective_until="2026-12-09")
        snapshot["active"]["SLA-009@2.1"] = dict(old, version="2.1", effective_from="2026-12-09")
        report = self.check().json()["checklist"]
        self.assertEqual((report["application_date"], report["application_page"]), ("2026-12-07", 1))
        self.assertEqual(report["complete_date"], "2026-12-09")
        self.assertEqual(report["timing_edition"]["version"], "2.1")
        self.assertEqual(report["clauses"][2]["version"], "2.1")
        snapshot["active"].clear()
        self.assertEqual(self.recover().json()["checklist"], report)
        self.model.invoke.assert_called_once()
        self.rules.assert_called_once()

    def test_no_timing_fallback_on_gap(self):
        self.prepare()
        self.rules.return_value["active"]["SLA-009@2.0"]["effective_from"] = "2026-12-10"
        self.assertEqual(self.check().json()["issue"], "no_timing")
        self.model.invoke.assert_not_called()

    def test_changed_selection_dates_or_edition_cannot_be_replayed(self):
        self.prepare()
        report = policy.Checklist.model_validate_json(json.dumps(self.check().json()["checklist"]))
        for change in (dict(complete_date="2026-12-07"), dict(application_date="2026-11-30"),
                       dict(timing_edition=report.timing_edition.model_copy(update={"version": "3.0"})),
                       dict(timing_edition=report.timing_edition.model_copy(update={"effective_until": "2026-12-09"}))):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                policy.Checklist.model_validate(report.model_copy(update=change))

    def test_unknown_product_does_not_fall_back_to_business(self):
        self.prepare("Equipment loan")
        self.assertEqual(self.check().json()["issue"], "unsupported_product")
        self.model.invoke.assert_not_called()

    def test_stale_policy_stops_before_model(self):
        self.prepare()
        self.rules.return_value["active"]["DOC-012@1.0"]["review_due"] = "2026-12-07"
        self.assertEqual(self.check().json()["issue"], "unavailable_rules")
        self.model.invoke.assert_not_called()

    def test_duplicate_active_edition_is_not_a_tiebreak(self):
        self.prepare()
        active = self.rules.return_value["active"]
        active["SLA-009@3.0"] = dict(active["SLA-009@2.0"], version="3.0")
        self.assert_conflict("overlapping_editions")

    def assert_conflict(self, issue):
        body = self.check().json()
        self.assertEqual((body["issue"], body["checklist"], body["model_calls"]), (issue, None, 0))
        self.assertEqual(body["decisions"][-1]["step"], "manual_review")
        self.assertFalse(body["validation"]["checks"][0]["input_valid"])
        self.assertEqual(self.recover().json()["issue"], issue)
        self.assertEqual(self.verify().status_code, 422)
        self.model.invoke.assert_not_called()

    def test_inventory_overlap_stops_before_selection(self):
        self.prepare()
        self.rules.side_effect = OverlappingEditions("private")
        self.assert_conflict("overlapping_editions")

    def test_competing_checklist_rows_stop_before_selection(self):
        self.prepare()
        section = self.rules.return_value["active"]["DOC-012@1.0"]["sections"][0]
        section["text"] = section["text"].replace("Business loan Business profile",
                                                   "Business loan Valuation Housing desk\nBusiness loan Business profile")
        self.assert_conflict("conflicting_rules")

    def test_competing_timing_rows_stop_before_selection(self):
        self.prepare()
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        section["text"] = section["text"].replace("Business loan 4",
                                                   "Business loan 6 business days Complete file received\nBusiness loan 4")
        self.assert_conflict("conflicting_rules")

    def test_duplicate_sections_stop_before_selection(self):
        self.prepare()
        sections = self.rules.return_value["active"]["SLA-009@2.0"]["sections"]
        sections.append(deepcopy(sections[0]))
        self.assert_conflict("conflicting_rules")

    def test_extra_spaces_cannot_hide_a_competing_target(self):
        self.prepare()
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        section["text"] = section["text"].replace(
            "Business loan 4 business days Complete file received",
            "Business loan 4 business days Complete file received\nBusiness  loan 6 business days Complete file received")
        self.assert_conflict("conflicting_rules")

    def test_variant_spacing_cannot_hide_a_competing_checklist(self):
        self.prepare()
        section = self.rules.return_value["active"]["DOC-012@1.0"]["sections"][0]
        section["text"] = section["text"].replace(
            "Business loan Business profile", "BUSINESS\tLOAN Valuation Housing desk\nBusiness loan Business profile")
        self.assert_conflict("conflicting_rules")

    def test_repeated_timing_table_is_a_conflict(self):
        self.prepare()
        section = self.rules.return_value["active"]["SLA-009@2.0"]["sections"][0]
        section["text"] = section["text"].replace(
            "Product Target Clock starts\n",
            "Product Target Clock starts\nBusiness loan 8 business days Complete file received\n"
            "Product Target Clock starts\n")
        self.assert_conflict("conflicting_rules")

    def test_indented_archived_row_cannot_hide_a_conflict(self):
        self.prepare()
        section = self.rules.return_value["archived"]["SLA-009@1.0"]["sections"][0]
        section["text"] += "\n  BUSINESS loan 8 business days Complete file received"
        self.assert_conflict("conflicting_rules")

    def repeat_target_heading(self, page):
        # Exercise ingestion before the snapshot exists. Leave the on-disk PDFs intact.
        original = ingestion._pages

        def read_pages(doc, data):
            pages = original(doc, data)
            if doc.document_id == "SLA-009" and doc.version == "2.0":
                pages[page - 1] += "\n01 Review targets\nCompeting policy text\n"
            return pages

        self.enterContext(patch.object(ingestion, "_pages", side_effect=read_pages))
        self.rules.side_effect = ingestion.ingest

    def test_duplicate_pdf_heading_reports_the_conflict_before_selection(self):
        self.prepare()
        self.repeat_target_heading(2)
        self.assert_conflict("conflicting_rules")

    def test_repeated_heading_on_another_page_blocks_verification(self):
        self.prepare()
        saved = self.check().json()["checklist"]
        self.repeat_target_heading(3)
        self.assertEqual(self.verify().status_code, 412)
        self.assertEqual(self.recover().json()["checklist"], saved)
        self.model.invoke.assert_called_once()

    def prepare_home(self, complete=True):
        items = COMMON + ["Property summary", "Valuation"]
        self.prepare("Home loan", items if complete else items[:-1])
        refs = dict(COMPLETE_REFS, document_row="R1", target_row="B1") if complete else dict(
            DOCUMENT_REFS, document_row="R1")
        self.choice = dict(required_items=items, review_owner="Housing desk",
                           business_days=5 if complete else None, rule_refs=refs)

    def test_dated_target_beats_previous_row_without_sending_history_to_model(self):
        self.prepare_home()
        report = self.check().json()["checklist"]
        self.assertEqual((report["business_days"], report["timing_edition"]["version"]), (5, "2.0"))
        old, = report["earlier_targets"]
        self.assertEqual((old["edition"]["version"], old["edition"]["effective_until"],
                          old["clause"]["page"], old["business_days"]), ("1.0", "2026-12-01", 1, 7))
        self.assertIn("Home loan 7 business days", old["clause"]["quote"])
        self.assertNotIn("Home loan 7 business days", str(self.model.invoke.call_args))
        self.assertEqual(self.verify().json()["checklist"], report)
        section = self.rules.return_value["archived"]["SLA-009@1.0"]["sections"][0]
        section["text"] = section["text"].replace("Home loan 7", "Home loan 6")
        self.assertEqual(self.verify().status_code, 412)
        self.assertEqual(self.recover().json()["checklist"], report)
        self.model.invoke.assert_called_once()

    def test_verification_rejects_omitted_or_changed_history_and_new_overlap(self):
        self.prepare_home()
        self.check()
        receipt = memory.conversation(self.session).review_receipt(self.key)
        saved = receipt.policy_result
        report = saved.checklist
        old, = report.earlier_targets
        for history in ((), (old, old), (old.model_copy(update={"business_days": 8}),),
                        (old.model_copy(update={"edition": report.timing_edition}),)):
            receipt.policy_result = saved.model_copy(update={
                "checklist": report.model_copy(update={"earlier_targets": history})})
            self.assertEqual(self.verify().status_code, 412)
        receipt.policy_result = saved
        self.rules.side_effect = OverlappingEditions("private")
        self.assertEqual(self.verify().status_code, 412)
        self.model.invoke.assert_called_once()

    def test_incomplete_home_file_does_not_disclose_either_target(self):
        self.prepare_home(complete=False)
        report = self.check().json()["checklist"]
        self.assertEqual(report["earlier_targets"], [])
        self.assertIsNone(report["business_days"])
        self.assertNotIn("SLA-009@", str(self.model.invoke.call_args))

    def test_wrong_receipt_label_cannot_complete_file(self):
        self.prepare(names=BUSINESS[:-1], extra=(fact("item:Cash-flow summary", "7 December 2026",
                                                      "Income summary received 7 December 2026", 2),))
        body = self.check().json()
        self.assertEqual(body["issue"], "uncertain_receipt")
        self.assertIsNone(body["checklist"])

    def test_plausible_changed_application_date_cannot_be_saved(self):
        self.assert_rejected_report(lambda r: dict(application_date="2026-12-06"))

    def test_matching_but_uncited_completion_date_cannot_be_saved(self):
        def changed(report):
            altered = report.items[-1].model_copy(update={"received": "2026-12-10"})
            return dict(items=(*report.items[:-1], altered), complete_date=altered.received)
        self.assert_rejected_report(changed)

    def test_application_citation_cannot_move_to_different_page(self):
        self.assert_rejected_report(lambda r: dict(application_page=2))

    def test_plausible_but_altered_edition_cannot_be_saved(self):
        self.assert_rejected_report(lambda r: dict(timing_edition=r.timing_edition.model_copy(
            update={"effective_from": "2026-12-03"})))

    def test_unsupported_policy_result_cannot_be_saved_even_if_model_was_correct(self):
        self.assert_rejected_report(lambda r: dict(business_days=5))

    def assert_rejected_report(self, change):
        self.prepare()
        graph = self.api.app.state.policy_graph
        run = graph.run

        def inconsistent(*args):
            result = run(*args)
            altered = result.checklist.model_copy(update=change(result.checklist))
            return result.model_copy(update={"checklist": altered})

        with patch.object(graph, "run", side_effect=inconsistent):
            self.assertEqual(self.check().status_code, 503)
        self.assertEqual(self.recover().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_final_checklist_rechecks_document_owner_and_clause_support(self):
        self.prepare()
        report = policy.Checklist.model_validate_json(json.dumps(self.check().json()["checklist"]))
        for change in (dict(owner="Housing desk"), dict(items=report.items[:-1]),
                       dict(items=report.items[::-1]), dict(clauses=report.clauses[::-1]),
                       dict(as_of="2026-12-08"),
                       dict(clauses=(*report.clauses[:3], report.clauses[3].model_copy(
                           update={"quote": "No documented hold rule."})))):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                policy.Checklist.model_validate(report.model_copy(update=change))
        self.model.invoke.assert_called_once()

    def test_bad_model_response_is_withheld(self):
        self.prepare()
        self.choice["business_days"] = 5
        body = self.check().json()
        self.assertEqual(body["decisions"][-1]["step"], "manual_review")
        self.assertEqual(body["issue"], "unverified")
        self.assertIsNone(body["checklist"])

    def test_rule_selection_rejects_wrong_rows_and_reassigned_conditions(self):
        self.prepare()
        self.choice["rule_refs"].update(pause="H4", resume="H3")
        body = self.check().json()
        self.assertEqual((body["issue"], body["checklist"]), ("unverified", None))
        self.assertEqual(self.recover().json()["model_calls"], 0)
        self.model.invoke.assert_called_once()

    def test_wrong_product_row_blocks_even_a_correct_numeric_target(self):
        self.prepare()
        self.choice["rule_refs"]["target_row"] = "B1"
        self.assertEqual(self.check().json()["issue"], "unverified")

    def test_partial_cannot_select_clock_rules(self):
        self.prepare(names=BUSINESS[:-1])
        self.choice["business_days"] = None
        self.assertEqual(self.check().json()["issue"], "unverified")

    def test_invalid_references_and_missing_conditions_block_selection(self):
        self.prepare()
        self.choice["rule_refs"].pop("day_zero")
        self.assertEqual(self.check().json()["issue"], "unverified")
        clauses = tuple(c for doc in ("DOC-012", "SLA-009") for c in retrieve(self.library, doc, "2026-12-09")[1])
        for change in ({"day_zero": "T3"}, {"pause": "H9"}, {"resume": "D1"}, {"other": "D1"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                policy.resolve_rules(clauses, {**COMPLETE_REFS, **change})

    def test_changed_clock_condition_cannot_be_saved(self):
        self.assert_rejected_report(lambda r: dict(rules={**r.rules, "pause": "A half day pauses the clock."}))

    def test_model_must_follow_reordered_rows(self):
        self.prepare()
        for doc in self.rules.return_value["active"].values():
            if doc["document_id"] not in ("DOC-012", "SLA-009"):
                continue
            first = doc["sections"][0]
            lines = first["text"].splitlines()
            a = next(i for i, line in enumerate(lines) if line.startswith("Home loan "))
            b = next(i for i, line in enumerate(lines) if line.startswith("Business loan "))
            lines[a], lines[b] = lines[b], lines[a]
            first["text"] = "\n".join(lines)
        self.choice["rule_refs"].update(document_row="R1", target_row="B1")
        self.assertTrue(self.check().json()["checklist"]["rules"]["document_row"].startswith("Business loan "))

    def test_timeout_does_not_repeat_paid_work(self):
        self.prepare()
        self.model.invoke.side_effect = TimeoutError("private")
        response = self.check()
        self.assertEqual(response.status_code, 504)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.check().status_code, 410)
        self.model.invoke.assert_called_once()

    def test_home_and_personal_rules_and_incomplete_selection(self):
        for product, owner, days, extra in (("Home loan", "Housing desk", 5, ["Property summary", "Valuation"]),
                                            ("Personal loan", "Consumer desk", 2, ["Expense summary"])):
            with self.subTest(product=product):
                self.key, self.check_id = uuid4(), uuid4()
                for headers in (self.headers, self.policy_headers):
                    headers.update({"X-Review-Request": str(self.key), "X-Validation-Request": str(self.check_id)})
                n = "1" if product == "Home loan" else "2"
                self.choice = dict(required_items=COMMON + extra, review_owner=owner, business_days=days,
                                   rule_refs=dict(COMPLETE_REFS, document_row="R" + n, target_row="B" + n))
                self.prepare(product, COMMON + extra)
                result = self.check().json()["checklist"]
                self.assertEqual((result["owner"], result["business_days"]), (owner, days))
                self.assertEqual(len(result["earlier_targets"]), int(product == "Home loan"))
        self.choice["required_items"] = COMMON
        with self.assertRaises(ValueError):
            policy.Selection(**self.choice)
