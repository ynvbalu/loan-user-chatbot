"""Human choices apply to one checked, session-bound brief."""
import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

import test_application_flags as flags
import test_application_holds as holds
from test_application_exceptions import ExceptionFixture, POLICY
from src.core import memory
from src.review.flags import MAX_REPORTS

BRIEF = POLICY + "/brief"
PAUSE = BRIEF + "/pause"
DECIDE = BRIEF + "/decision"


class DecisionTests(ExceptionFixture):
    def start(self, complete=True):
        self.ready(complete)
        self.assertEqual(self.review().status_code, 200)
        self.chat = memory.conversation(self.session)
        self.receipt = self.chat.review_receipt(self.key)

    def brief(self, hold=0, flag=0, *, pause=True):
        r = self.api.get(BRIEF, headers=self.headers,
                         params=dict(revision=1, hold_version=hold, flag_version=flag))
        self.assertEqual(r.status_code, 200)
        brief = r.json()
        if pause and not brief["decision"]:
            self.assertEqual(self.pause(brief).status_code, 200)
        return brief

    def pause(self, brief, **headers):
        data = {key: brief["policy"][key] for key in ("revision", "hold_version", "flag_version")}
        response = self.api.post(PAUSE, json=dict(data, brief_id=brief["brief_id"]),
                                 headers={**self.headers, "Content-Type": "application/json", **headers})
        if response.status_code == 200:
            self.pause_ids[brief["brief_id"]] = response.json()["pause_id"]
        return response

    def setUp(self):
        super().setUp()
        self.pause_ids = {}

    def choose(self, brief, action="accept", reason="verified"):
        p = brief["policy"]
        return dict(decision_id=str(uuid4()), action=action, reason=reason, confirmed=True,
                    pause_id=self.pause_ids.get(brief["brief_id"], str(uuid4())),
                    brief_id=brief["brief_id"], revision=p["revision"],
                    hold_version=p["hold_version"], flag_version=p["flag_version"])

    def submit(self, payload, **headers):
        return self.api.post(DECIDE, json=payload, headers={**self.headers, "Content-Type": "application/json", **headers})

    def put(self, endpoint, content, version=0):
        return self.api.put(endpoint, headers=self.headers, params=dict(revision=1, version=version), content=content)

    def test_read_only_brief_and_direct_decision_do_not_start_review(self):
        self.start()
        pending = self.chat.pending = memory.Transfer("alex", "jack")
        draft = self.brief(pause=False)
        self.assertFalse(draft["awaiting_reviewer"])
        self.assertEqual(self.submit(self.choose(draft)).status_code, 409)
        self.assertIsNone(self.receipt.review_pause)
        self.assertIs(self.chat.pending, pending)
        self.assertIsNone(self.receipt.current_decision)

    def test_real_checkpoint_reopens_and_only_confirmation_finishes_it(self):
        self.start()
        draft = self.brief(pause=False)
        self.chat.pending = memory.Transfer("alex", "jack")
        response = self.pause(draft)
        self.assertEqual(response.headers["cache-control"], "no-store")
        paused = self.receipt.review_pause
        snapshot = paused._graph.get_state(paused._config)
        self.assertEqual(snapshot.next, ("reviewer",))
        self.assertEqual(snapshot.values, {"binding": paused.binding.model_dump()})
        self.assertEqual(len(snapshot.interrupts), 1)
        self.assertEqual(snapshot.interrupts[0].value, dict(paused.binding.model_dump(), kind="review_decision"))
        self.assertEqual(response.json(), dict(paused.binding.model_dump(), status="awaiting_reviewer",
                         extraction_id=draft["policy"]["extraction_id"], validation_id=draft["policy"]["validation_id"],
                         replayed=False, model_calls=0, transfer_cancelled=True))
        self.assertIsNone(self.chat.pending)
        later = self.chat.pending = memory.Transfer("alex", "linda")
        self.assertEqual(self.brief(pause=False), dict(draft, awaiting_reviewer=True))
        self.assertEqual(self.pause(draft).json(), dict(response.json(), replayed=True, transfer_cancelled=False))
        self.assertIs(self.receipt.review_pause, paused)
        choice = self.choose(draft)
        self.assertEqual(self.submit(dict(choice, confirmed=False)).status_code, 422)
        self.assertIs(self.chat.pending, later)
        self.assertEqual(self.submit(choice).status_code, 200)
        finished = paused._graph.get_state(paused._config)
        self.assertFalse(finished.next or finished.interrupts)
        self.assertEqual(finished.values["choice"], choice)
        self.assertIsNone(self.receipt.review_pause)
        self.assertFalse(self.brief()["awaiting_reviewer"])
        self.assertEqual(self.pause(draft).status_code, 409)
        self.assertTrue(self.submit(choice).json()["replayed"])
        self.assertEqual(paused._graph.get_state(paused._config).config, finished.config)
        self.model.invoke.assert_called_once()

    def test_pause_rejects_ambiguous_stale_or_injected_fields(self):
        self.start()
        draft = self.brief(pause=False)
        valid = dict(brief_id=draft["brief_id"], revision=1, hold_version=0, flag_version=0)
        headers = {**self.headers, "Content-Type": "application/json"}
        for field in ("thread_id", "interrupt_id", "pause_id", "action", "confirmed"):
            self.assertEqual(self.api.post(PAUSE, json={**valid, field: "yes"}, headers=headers).status_code, 422)
        duplicate = '{"revision":2,' + json.dumps(valid)[1:]
        self.assertEqual(self.api.post(PAUSE, content=duplicate, headers=headers).status_code, 422)
        self.assertEqual(self.api.post(PAUSE + "?revision=1", json=valid, headers=headers).status_code, 422)
        self.assertEqual(self.pause(dict(draft, brief_id="0"*64)).status_code, 409)
        self.assertEqual(self.pause(draft, Origin="https://example.org").status_code, 403)
        self.assertIsNone(self.receipt.review_pause)

    def test_two_simultaneous_opens_share_one_pause_and_reset_discards_it(self):
        self.start()
        draft = self.brief(pause=False)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(self.pause, [draft, draft]))
        self.assertCountEqual([r.json()["replayed"] for r in replies], [True, False])
        for key in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
            self.assertEqual(self.pause(draft, **{key: str(uuid4())}).status_code, 410)
            self.assertEqual(self.submit(self.choose(draft), **{key: str(uuid4())}).status_code, 410)
        self.assertTrue(self.brief(pause=False)["awaiting_reviewer"])
        self.api.delete(self.reset)
        self.assertEqual(self.submit(self.choose(draft)).status_code, 410)
        self.assertEqual(self.pause(draft).status_code, 410)

    def test_register_and_report_replacements_require_new_interrupts(self):
        self.start()
        first = self.brief()
        paused = self.receipt.review_pause
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY), 1).status_code, 409)
        self.assertIs(self.receipt.review_pause, paused)
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY)).status_code, 200)
        self.assertIsNone(self.receipt.review_pause)
        self.assertEqual(self.pause(first).status_code, 409)
        second = self.brief(1)
        self.assertEqual(self.submit(self.choose(first)).status_code, 409)
        self.assertEqual(self.put(flags.URL, flags.report(flags.ZERO)).status_code, 200)
        self.assertIsNone(self.receipt.review_pause)
        self.assertEqual(self.submit(self.choose(second)).status_code, 409)
        latest = self.brief(1, 1, pause=False)
        self.assertEqual(self.submit(self.choose(latest)).status_code, 409)
        self.assertEqual(self.pause(latest).status_code, 200)
        self.assertEqual(self.submit(self.choose(latest)).status_code, 200)

    def test_delayed_choice_cannot_consume_a_replacement_pause_on_the_same_brief(self):
        self.start()
        draft = self.brief()
        late = self.choose(draft)
        with patch.object(self.receipt.review_pause, "resume", side_effect=TimeoutError):
            self.assertEqual(self.submit(late).status_code, 504)
        replacement = self.pause(draft).json()
        self.assertFalse(replacement["replayed"])
        self.assertNotEqual(replacement["pause_id"], late["pause_id"])
        pending = self.chat.pending = memory.Transfer("alex", "jack")
        self.assertEqual(self.submit(late).status_code, 409)
        self.assertIs(self.chat.pending, pending)
        self.assertIsNone(self.receipt.current_decision)
        self.assertTrue(self.pause(draft).json()["replayed"])
        self.assertEqual(self.submit(self.choose(draft, "escalate", "manual")).status_code, 200)

    def test_require_a_valid_pause_id_and_reject_mismatched_replays(self):
        self.start()
        draft = self.brief()
        choice = self.choose(draft)
        self.assertEqual(self.submit({k: v for k, v in choice.items() if k != "pause_id"}).status_code, 422)
        self.assertEqual(self.submit(dict(choice, pause_id="invalid")).status_code, 422)
        wrong = dict(choice, pause_id=str(uuid4()))
        self.assertEqual(self.submit(wrong).status_code, 409)
        self.assertTrue(self.brief(pause=False)["awaiting_reviewer"])
        self.assertEqual(self.submit(choice).status_code, 200)
        self.assertEqual(self.submit(wrong).status_code, 409)
        self.assertTrue(self.submit(choice).json()["replayed"])

    def test_failed_resume_requires_fresh_pause_and_expiry_prevents_reuse(self):
        self.start()
        draft = self.brief()
        choice = self.choose(draft)
        with patch.object(self.receipt.review_pause, "resume", side_effect=ValueError("private")):
            result = self.submit(choice)
            self.assertEqual(result.status_code, 503)
            self.assertNotIn("private", result.text)
        self.assertFalse(self.receipt.reviewer_decisions)
        self.assertEqual(self.submit(choice).status_code, 409)
        self.assertFalse(self.pause(draft).json()["replayed"])
        self.receipt.created -= memory.IDLE_SECONDS + 1
        self.assertEqual(self.submit(choice).status_code, 410)
        self.assertEqual(self.pause(draft).status_code, 410)

    def test_accept_once_replay_after_lost_response_and_reject_conflicting_choice(self):
        self.start()
        original = self.brief()
        self.assertIsNone(original["decision"])
        self.chat.pending = memory.Transfer("alex", "jack")
        choice = self.choose(original)
        r = self.submit(choice)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["cache-control"], "no-store")
        result = r.json()
        self.assertEqual(result["choice"], choice)
        self.assertTrue(result["transfer_cancelled"])
        self.assertIsNone(self.chat.pending)
        self.assertEqual(result["model_calls"], 0)
        later = self.chat.pending = memory.Transfer("alex", "linda")
        replay = self.submit(choice).json()
        self.assertEqual(replay, dict(result, replayed=True, transfer_cancelled=False))
        self.assertEqual(self.submit(dict(choice, action="escalate", reason="manual")).status_code, 409)
        self.assertEqual(self.submit(self.choose(original)).status_code, 409)
        self.assertIs(self.chat.pending, later)
        self.assertEqual(len(self.receipt.reviewer_decisions), 1)
        self.assertEqual(self.brief()["decision"], replay)
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY)).status_code, 409)
        self.assertEqual(self.put(flags.URL, flags.report(flags.ZERO)).status_code, 409)
        self.assertEqual(self.answer(dict(revision=1, key="amount", action="reopen")).status_code, 409)
        self.model.invoke.assert_called_once()

    def test_correction_needs_changed_evidence_and_closes_only_the_new_draft(self):
        self.start()
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY)).status_code, 200)
        first = self.brief(1)
        ask = self.choose(first, "correct", "holds")
        self.assertEqual(self.submit(ask).status_code, 200)
        self.assertEqual(self.submit(self.choose(first)).status_code, 409)
        self.assertEqual(self.put(flags.URL, flags.report(flags.ZERO)).status_code, 409)
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY), 1).status_code, 422)
        half = holds.register(holds.FRIDAY.replace("Full day", "Half day"))
        self.assertEqual(self.put(holds.URL, half, 1).status_code, 200)
        self.assertTrue(self.submit(ask).json()["replayed"])
        self.assertEqual(self.submit(self.choose(first)).status_code, 409)
        latest = self.brief(2)
        self.assertIsNone(latest["decision"])
        self.assertEqual(latest["review"]["draft"]["counted_days"][-1], "2026-12-15")
        self.assertEqual(self.submit(self.choose(latest)).status_code, 200)
        self.assertEqual(len(self.receipt.reviewer_decisions), 2)
        self.model.invoke.assert_called_once()

    def test_flag_correction_rejects_identical_report_and_rechecks_policy_drift(self):
        self.start()
        disputed = flags.report("Open count | 0")
        self.put(flags.URL, disputed)
        first = self.brief(flag=1)
        self.assertEqual(self.submit(self.choose(first)).status_code, 422)
        self.assertEqual(self.submit(self.choose(first, "correct", "flags")).status_code, 200)
        self.assertEqual(self.put(flags.URL, disputed, 1).status_code, 422)
        self.assertEqual(self.put(flags.URL, flags.report(flags.ZERO), 1).status_code, 200)
        latest = self.brief(flag=2)
        del self.rules.return_value["active"]["AUTH-007@1.0"]
        self.assertEqual(self.submit(self.choose(latest)).status_code, 409)
        self.assertEqual(self.submit(self.choose(self.brief(flag=2))).status_code, 422)
        self.assertIsNone(self.receipt.current_decision)

    def test_incomplete_review_can_request_application_correction_only_or_escalate(self):
        self.start(False)
        brief = self.brief()
        self.assertEqual(self.submit(self.choose(brief)).status_code, 422)
        self.assertEqual(self.submit(self.choose(brief, "correct", "holds")).status_code, 422)
        self.assertEqual(self.submit(self.choose(brief, "correct", "application")).status_code, 200)

    def test_complete_file_with_critical_event_requires_attention(self):
        self.start()
        self.put(flags.URL, flags.report("Critical | Yes\nOpen count | 0"))
        brief = self.brief(flag=1)
        self.assertEqual(self.submit(self.choose(brief)).status_code, 422)
        self.assertEqual(self.submit(self.choose(brief, "escalate", "critical")).status_code, 200)

    def test_register_correction_requires_more_than_reordering_or_repagination(self):
        self.start()
        other = holds.FRIDAY.replace("H-1", "H-2")
        self.assertEqual(self.put(holds.URL, holds.register(holds.FRIDAY, other)).status_code, 200)
        self.assertEqual(self.submit(self.choose(self.brief(1), "correct", "holds")).status_code, 200)
        same = holds.register(other + "\n" + holds.FRIDAY.replace("H-1", "h-1"))
        self.assertEqual(self.put(holds.URL, same, 1).status_code, 422)
        self.assertEqual(self.brief(1)["decision"]["choice"]["reason"], "holds")

    def test_flag_correction_requires_changed_evidence_not_a_different_layout(self):
        self.start()
        self.assertEqual(self.put(flags.URL, flags.report(flags.ONE)).status_code, 200)
        self.assertEqual(self.submit(self.choose(self.brief(flag=1), "correct", "flags")).status_code, 200)
        same = flags.report("F-1 | Open", "Open count | 1\nCritical | No")
        self.assertEqual(self.put(flags.URL, same, 1).status_code, 422)
        self.assertEqual(self.brief(flag=1)["decision"]["choice"]["reason"], "flags")

    def test_report_limit_does_not_lock_the_reviewer_into_an_impossible_correction(self):
        self.start()
        for version in range(MAX_REPORTS):
            self.assertEqual(self.put(flags.URL, flags.report(flags.ZERO), version).status_code, 200)
        last = self.brief(flag=MAX_REPORTS)
        self.assertEqual(self.submit(self.choose(last, "correct", "flags")).status_code, 422)
        self.assertEqual(self.submit(self.choose(last, "escalate", "manual")).status_code, 200)

    @patch("src.api.application.MAX_DECISIONS", 3)
    def test_last_decision_slot_is_reserved_for_closure_and_can_be_reopened(self):
        self.start()
        for version in range(2):
            draft = self.brief(version)
            choice = self.choose(draft, "correct", "holds")
            self.assertEqual(self.submit(choice).status_code, 200)
            self.assertEqual(self.brief(version)["decision"]["choice"], choice)
            row = holds.FRIDAY.replace("H-1", f"H-{version}")
            self.assertEqual(self.put(holds.URL, holds.register(row), version).status_code, 200)
        draft = self.brief(2)
        self.assertEqual(self.submit(self.choose(draft, "correct", "holds")).status_code, 422)
        self.assertFalse(draft["can_request_correction"])
        final = self.choose(draft)
        self.assertEqual(self.submit(final).status_code, 200)
        self.assertEqual(self.brief(2)["decision"]["choice"], final)
        self.assertTrue(self.submit(final).json()["replayed"])

    def test_competing_choices_save_only_one_and_expiry_prevents_replay(self):
        self.start()
        draft = self.brief()
        choices = [self.choose(draft), self.choose(draft, "escalate", "manual")]
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(self.submit, choices))
        self.assertCountEqual([r.status_code for r in replies], [200, 409])
        self.assertEqual(len(self.receipt.reviewer_decisions), 1)
        saved = next(r.json()["choice"] for r in replies if r.status_code == 200)
        self.assertEqual(self.brief()["decision"]["choice"], saved)
        self.receipt.created -= memory.IDLE_SECONDS + 1
        self.assertEqual(self.submit(saved).status_code, 410)

    def test_manual_handoff_is_allowed_for_a_policy_gap(self):
        self.prepare(received="30 November 2026")
        self.assertIsNotNone(self.check().json()["issue"])
        draft = self.brief()
        self.assertEqual(self.submit(self.choose(draft)).status_code, 422)
        self.assertEqual(self.submit(self.choose(draft, "escalate", "policy")).status_code, 200)
        self.model.invoke.assert_not_called()

    def test_no_cross_session_or_post_reset_replay(self):
        self.start()
        choice = self.choose(self.brief())
        self.assertEqual(self.submit(choice).status_code, 200)
        for key in ("X-Review-Session", "X-Review-Request", "X-Validation-Request"):
            self.assertEqual(self.submit(choice, **{key: str(uuid4())}).status_code, 410)
        self.assertEqual(self.submit(choice, Origin="https://example.org").status_code, 403)
        self.api.delete(self.reset)
        self.assertEqual(self.submit(choice).status_code, 410)

    def test_unverified_sources_and_invalid_decisions_make_no_changes(self):
        self.start()
        choice = self.choose(self.brief())
        pending = self.chat.pending = memory.Transfer("alex", "linda")
        for altered in (dict(confirmed=False), dict(confirmed=1), dict(reason="holds"), dict(action="approve"),
                        dict(decision_id=""), dict(extra="private"), dict(reason="manual")):
            self.assertEqual(self.submit(dict(choice, **altered)).status_code, 422)
        for altered in (dict(revision=2), dict(hold_version=1), dict(flag_version=1), dict(brief_id="0"*64)):
            self.assertEqual(self.submit(dict(choice, **altered)).status_code, 409)
        raw = '{"confirmed":false,' + json.dumps(choice)[1:]
        self.assertEqual(self.api.post(DECIDE, content=raw,
                         headers={**self.headers, "Content-Type": "application/json"}).status_code, 422)
        del self.rules.return_value["active"]["SLA-009@2.0"]
        self.assertEqual(self.submit(choice).status_code, 412)
        self.assertIs(self.chat.pending, pending)
        self.assertFalse(self.receipt.reviewer_decisions)
        self.model.invoke.assert_called_once()
