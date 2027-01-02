# Cohort roadmap

**PR #82 review.** Check delayed confirmations after replacing a failed checkpoint for the same brief. Verify that an unavailable pause or decision check hides the date and keeps a critical warning visible.

**W3.5.2 · LangGraph review interrupts.** Pause on the current brief, show the wait in the chatbot and require explicit confirmation to continue the same review. Retire stale pauses on evidence changes and keep retries safe.

**PR #81 review.** Keep corrections actionable at the report and decision limits. Require changed evidence, validate a reopened receipt against the confirmed choice and hide unverified findings after a failed save.

**W3.5.1 · Human reviewer decisions.** Let a reviewer explicitly accept a verified brief, request a specific correction or escalate for manual review in the widget. Bind the decision to the current session and evidence, reject stale or contradictory submissions and recover a lost response safely. Do not approve credit or notify anyone.

**PR #80 review.** Verify that a broken risk rule preserves the report, critical warning and supported calendar. Hide stale deadlines when the timing source fails. Ask the reviewer to check the policy when a valid report cannot be assessed.

**W3.4.5 · Consolidated review brief.** Open one cited draft from the existing application review. Recheck the current revision, receipts, calendar and optional referral together. Show the next human action, including missing evidence and urgent cases. Test stale changes and recovery without new model calls.

**PR #79 review.** Verify that the amount page follows the confirmed currency when two pages show equal amounts in different currencies. Check that an unreadable authority table withholds only the role and preserves any urgent warning.

**W3.4.4 · Referral role selection by amount and tier.** Show the minimum review role for the verified USD request and current exception tier. Prove inclusive ceilings, overrides, missing evidence and same-session recovery. Keep the referral advisory and the calendar independent.

**PR #78 review.** Check that a flag update cannot leave a stale calendar visible. Keep a known critical warning visible across rejected replacements and calendar changes. Verify the complete page range when recovering a report.

**W3.4.3 · Exception flag reconciliation.** Reconcile a dated training flag report with the current file. Cite each distinct item and the applicable RISK-008 rule. Check duplicates, proven closures, contradictory or absent evidence, critical attention and same-session corrections without changing the supported review date.

**PR #77 review.** Recheck the saved calendar after a rejected upload, protect corrected registers against stale verification replies and confirm recovered records still match the cited application and page sequence.

**W3.4.2 · Documented holds and deadline recalculation.** Apply a complete, file-matched training hold register to a verified exception draft. Prove each excluded weekday with its page and references. Check duplicate entries, a half day, a weekend, replacement and recovery without another model call.

**PR #76 review.** Recheck sources after the exception call, keep unavailable findings hidden and recover saved drafts without asking for paid consent again. Exercise a rule change during selection and keyboard recovery after a failed check.

**W3.4.1 · Exception and Review Specialist.** [Review the verified checklist](WEEK3_IMPLEMENTATION_PLAN.md#w341--exception-and-review-specialist) inside the chatbot. Check the proposed next action against cited receipts, block incomplete or unsupported dates and show a conditional weekday calculation for complete files. Exercise stale evidence, recovery and the manual stop.

**PR #75 review.** Catch competing rows even when PDF spacing differs. Preserve the reason for manual review when the PDF reader encounters a repeated policy heading. Check selection and verification without changing the training files.

**W3.3.5 · Conflicting policy evidence.** [Compare the product rows](WEEK3_IMPLEMENTATION_PLAN.md#w335--conflicting-policy-evidence) in the reviewed timing editions. Explain why the completion date rules out a different historical target. Stop for manual review if the library cannot establish one applicable edition and row. Exercise the home-loan change, unchanged business target and blocked cases.

**PR #74 review.** Reject ambiguous policy requests before accessing saved evidence or starting a paid selection. Check keyboard focus after verification and retry in the chatbot.

**W3.3.4 · Policy verification.** [Verify policy](WEEK3_IMPLEMENTATION_PLAN.md#w334--policy-verification) compares a saved checklist with the selected intake evidence and a fresh read of the training library. The [live walkthrough](W3.3.4_DEMO.md) shows both outcomes, including the checked pages and any missing receipts. Changed evidence and stale revisions stop verification without another model call, a loan write or a replacement of the saved selection.

**W3.3.3 · Policy rule selection and conditions.** The [live walkthrough](W3.3.3_DEMO.md) shows how one Mistral policy call per file selects product rows and supporting conditions. The chatbot cites the missing item or shows the target, start, counting and hold rules. Tests cover missing, misapplied and altered selections.

**PR #72 review.** Verify that an expected application date cannot choose a checklist. Bind returned dates and pages to the selected intake evidence. Check the displayed edition against the training library, including changes that still span the application or completion date.

**W3.3.2 · Applicable policy retrieval.** [Select by product and date](WEEK3_IMPLEMENTATION_PLAN.md#w332--applicable-policy-retrieval-by-product-and-date). Use the application date for the checklist and the final required receipt for timing. Explain each match and test edition boundaries, missing receipts, ambiguity, evidence integrity and replay.

**PR #71 review.** Check that a shortened quote cannot turn a pending document into a receipt. Keep sample and live policy outcomes separate. Require the rendered checklist, owner and target to match their sources and retain the current result when rechecking unchanged intake.

**W3.3.1 · Policy Specialist Agent.** [Check policy](WEEK3_IMPLEMENTATION_PLAN.md#w331--policy-specialist-agent) from a cited intake revision. Test partial and complete receipt lists, unsupported products, invalid model selections, stale editions and safe replay. Keep the timing target conditional and leave deadline calculations for W3.4.

**PR #70 review.** Check that shortening a monetary value or rate cannot erase a conflict or make a file ready with an incomplete citation. Keep the other fields available for review.

**W3.2.4 · Complete intake validation.** [Check the current evidence](WEEK3_IMPLEMENTATION_PLAN.md#w324--complete-intake-validation) in the existing Application PDF panel. Show open fields, evidence gaps and readiness on first load, edits and recovery. Test a cited selection, a reviewer entry and a complete file with no questions. Policy checks are next.

**PR #69 review.** Keep the currency of a cited amount consistent with the selected currency. Test both answer orders and make sure saving one answer cannot change another or restore a stale revision in the widget.

**2026-12-22 · W3.2.3 implemented locally.** The chatbot asks about missing, uncertain and conflicting application fields. Edits retain original page evidence and recovery makes no model call. See the [acceptance checks](WEEK3_IMPLEMENTATION_PLAN.md#w323--clarification-of-missing-and-conflicting-information) and [live walkthrough](W3.2.3_DEMO.md).

**PR #68 review.** Test partial figures and terms, consent from local browser origins, extraction input limits and recovery of verified results. Keep the model responsible for interpreting the layout.

**2026-12-22 · W3.2.2 revised locally.** Mistral now selects fields in letters, tables and forms after explicit page-sharing consent. Python verifies each value against its cited page and retains conflicting evidence. Validation and recovery stay local. See the [live results](IMPLEMENTATION_PROGRESS.md#2026-12-22--w322-model-driven-extraction).

**2026-12-22 · W3.2.2 implemented locally.** The [application extraction specialist](W3.2.2_DEMO.md) shows evidence for each supported field. The next intake step is clarification of gaps and disagreements. Policy checks and persistent cases remain separate.

**PR #67 review.** Verify local upload destinations, bounded limits and recovery after a lost validation response. Keep the original transfer cancellation separate from any later proposal.

**2026-12-22 · W3.2.1 implemented locally.** Open **Review file → Application PDF** to check a fictional training document. The [local checker](../loan-user-agentic-python-service/README.md#application-pdf-check) identifies unreadable pages before field extraction.

**PR #66 review.** Check collection and source metadata, reject duplicate passages and preserve distinct extracts from the same location. Keep rejected rankings out of the widget and show a manual stop when a worker returns no update before searching.

**2026-12-22 · W3.1.5 implemented locally.** Each review has separate working state. Expand **Validation checks** to inspect what passed between retrieval and assessment. See the [live and automated results](IMPLEMENTATION_PROGRESS.md).

**PR #65 review.** Verify manual stops on missing updates and invalid public passages. Check the recorded calls against the supervisor path before showing a citation, including after recovery.

**2026-12-21 · W3.1.4 implemented locally.** Open **Supervisor decisions** in a [live review](../loan-user-agentic-python-service/README.md#explicit-file-review) to inspect why it cited a passage, asked for clarification or stopped for manual review. Paid searches require a new start.

**PR #64 review.** Verify that recovery cannot bill a second search, changing review availability cannot silently replace an open panel, and VA citations distinguish both orders of default and reinstatement.

**2026-12-21 · W3.1.3 implemented locally.** The [review action](WEEK3_IMPLEMENTATION_PLAN.md#w313--explicit-workflow-routing) runs live public document checks with Mistral and Qdrant when configured. The graph stays off by default. See the [widget guide](../loan-user-agentic-python-service/README.md#explicit-file-review).

**2026-12-21 · W3.1.2 implemented locally.** The [scripted graph](../loan-user-agentic-python-service/README.md#scripted-file-review) demonstrates missing evidence, a successful check, one retry and manual review. The [30 proposed scenarios](WEEK3_EVALUATION_PLAN.md) still require the full workflow.

**PR #61 verified on macOS.** The [financial picker](../loan-user-agentic-python-service/README.md#financial-document-chat) identifies each agency on narrow screens and restored replies. The [review](IMPLEMENTATION_PROGRESS.md#2026-12-20--pr-61-review-and-financial-agency-names) covered incomplete notes, qualified roles, matching example values and altered PDF cells.

**W2.10.5.4 verified locally on macOS.** The [live table checks](WEEK2_EVALUATION_PLAN.md#2026-12-19-policy-tables) covered all three workload roles, the separate over-limit rule and both public sources. The [source panel](../loan-user-agentic-python-service/README.md#preserve-policy-tables) shows the verified maximum and the original excerpt. Repeated headers, split rows and marked exceptions have offline regression coverage. Windows verification remains open.

**PR #60 review.** Check [evidence validation](WEEK2_IMPLEMENTATION_PLAN.md#w21053-validate-evidence-and-clarify-ambiguity) with misleading counts, exceptions for other roles, unrelated percentages and reversed claims before merging. Keep the five-passage limit and read-only policy path.

**W2.10.5.3 verified locally on macOS.** The [live evidence checks](WEEK2_EVALUATION_PLAN.md#2026-12-19-evidence-and-clarification) covered a missing role, date and scope, the earlier keyword miss, a later qualifying condition and an undocumented interest rate. The same widget answered questions about CFPB and archived VA documents. Windows verification remains open.

**PR #59 review verified on macOS.** Incomplete ranking metadata leaves the answer intact. The [regressions](TESTING.md#retrieval-details) cover mismatched dates, repeated locations and the full Python suite with details enabled and disabled.

**W2.10.5.2 verified locally on macOS.** The [live chatbot demonstration](WEEK2_EVALUATION_PLAN.md#2026-12-19-live-chatbot-demonstration) covers four training strategies, CFPB and archived VA documents. All seven panels survived a reload. Keep the keyword abstention visible when reviewing evidence validation in W2.10.5.3.

**PR #58 review.** Verify that static sources cannot supply a current roster, that citation filtering preserves evidence for every part, and that the offline report reproduces the saved five passages and formatted answer. Run the Mac test suites and recheck all 60 saved results before merging.

**Financial comparison completed on macOS.** The [final 60 checks](WEEK2_FINANCIAL_EVALUATION_REPORT.md) passed across all four configurations. Keep current ranking defaults pending tests on unseen questions.

**Manual citations.** Preserve all five retrieved texts. For a uniquely identified assignment event or instruction pair, limit selectable labels to the matched evidence and verify that incomplete questions can still be declined.

**Source limits and citation precision.** Require abstention on current staffing requests, even when cited material discusses staff roles. Verify that general references cannot displace a specific definition or add irrelevant evidence.

**Financial answer validation.** Check all seven prior failures under the shared selector and rerun each of the 60 live combinations once. Preserve the original checkpoints. Verify no silent conversion of malformed responses into supported answers or abstentions.

**Linked procedures.** Verify the final financial selector with ordered step references, missing-part vetoes, and new paired measurements. Preserve every intermediate score separately.

**Financial retrieval follow-up.** Test general citation and procedure handling in the shared search path. Measure H02, H05, H06 and regressions against the [first run](WEEK2_FINANCIAL_EVALUATION_BASELINE.md) with unchanged labels, sources, chunk budgets and top five.

**Week 2 financial comparison.** Evaluate four combinations of fixed or semantic chunks and dense retrieval with or without pre-selection MiniLM. Require 60 distinct H01–H15 results, preserved edition boundaries, a scored report and no changes to the deployed index. See the [protocol](WEEK2_EVALUATION_PLAN.md#financial-chunking-and-reranking).

**Financial document chat · W2.10.5.1C.** The shared chatbot supports opt-in, source-specific searches. Require verified citations, an archive warning, and abstention without loan reads or writes. Check the [plan](WEEK2_IMPLEMENTATION_PLAN.md#w21051c--read-only-financial-chat) against the API and browser. Exercise timeout replay, restoring a source after refresh, conflicting source labels and numeric paragraph order.

**W2.10.3 rewrite v2.** Keep v1 for comparison. Put the question after the catalog and distinguish missing topics from missing evidence. Check all 14 decisions before ranking. Require clarification only for F04, keep for F05, and a relevant expansion for at least one short workload probe. Compare top-five section ranks with rewriting off. Keep routing, filters and defaults unchanged. [V2 results](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) passed the clarification check but missed the target heading twice.

This project follows [Mastering Agentic AI on Maven](https://maven.com/aishwarya-srinivasan/mastering-ai-agents). The sequence below is a proposed engineering plan for this repository. Week 1 is the [reviewed baseline](WEEK1_IMPLEMENTATION.md). Phase 4 covers agent improvements. Later cohort milestones remain open.

For each approved step, add tests, run the [Windows checks](../AGENTS.md#windows-verification), and record outcomes in [progress](IMPLEMENTATION_PROGRESS.md) before starting another feature.

**W2.10.3 evaluation.** Check that rewriting preserves answerable searches and recognizes ambiguity. [V1 requested clarification for all 14 inputs](WEEK2_EVALUATION_PLAN.md#live-query-rewriting-results). Keep rewriting off by default and isolate the decision error before retesting retrieval.

## Six-week direction

**Planning snapshot · 2026-12-21.** Continue in the same repository. Preserve weekly milestones through reviewed tags. Use the [project vision](PROJECT_VISION.md) for the end-to-end scenario and the [decision log](DECISION_LOG.md) for alternatives and approval status.

| Milestone | Focus | Evidence to retain |
| --- | --- | --- |
| Week 1 · Released | Agent tools, user context, approvals, reliability and measurement | [Merged baseline and test history](IMPLEMENTATION_PROGRESS.md). [Week 1 release v1.0.0](https://github.com/ynvbalu/loan-user-chatbot/releases/tag/v1.0.0) at `20104c8`. |
| Week 2 · Tagged | Trace policy answers from search to citation | [v2.0.0](https://github.com/ynvbalu/loan-user-chatbot/tree/v2.0.0) at `859b34e`, [financial comparison](WEEK2_FINANCIAL_EVALUATION_REPORT.md) and [implementation sequence](WEEK2_IMPLEMENTATION_PLAN.md#implementation-sequence) |
| Week 3 · In progress | Coordinate document intake, policy checks and exception review | [Implementation sequence](WEEK3_IMPLEMENTATION_PLAN.md#implementation-sequence), cited draft, human corrections and [workflow scorecard](WEEK3_EVALUATION_PLAN.md) |
| Week 4 · Open | Evaluate reliability and operational performance | Review targets, traces and regression evidence after the Week 3 pilot |
| Week 5 · Tentative | Revisit staging alongside the cohort work | Reproducible build, persistent test data, access controls and recovery rehearsal |
| Week 6 · Tentative | Demonstrate the integrated product and review release risks | [Production evidence](PRODUCTION_READINESS.md). Defer deployment if critical checks remain unresolved. |

### Where to resume

**W3.2.2 · Application extraction.** Add the [document specialist](WEEK3_IMPLEMENTATION_PLAN.md#w322--application-extraction-specialist-with-page-references) to the existing review panel. Require a matching validation receipt, verify each field against its page, surface gaps and conflicts and recover a lost result without calling the model again.

**W3.2.1 · Application intake.** Validate one training PDF in the [existing review panel](WEEK3_IMPLEMENTATION_PLAN.md#w321--application-document-upload-and-validation). Check byte and page limits, readability, safe failure, replay and reset. Keep the file out of public search, model requests and loan operations.

**W3.1.3 · Live check.** Exercise the [explicit review](WEEK3_IMPLEMENTATION_PLAN.md#w313--explicit-workflow-routing) with the existing CFPB and archived VA collections. Check fresh Mistral calls, scoped citations, unsupported questions, replay and isolation before advancing. The public sources cannot determine an applicant's eligibility.

**W3.1.4 · Supervisor transitions.** Check the [allowed paths and stop conditions](WEEK3_IMPLEMENTATION_PLAN.md#w314--supervisor-transitions), enforce step, time and call limits and explain each live decision in the widget. Retain the W3.1.3 checks for session isolation, pending transfer expiry, safe retries, reset and the existing chat and document paths.

**W3.1.5 · Shared state and specialist validation.** Check typed inputs, scoped outputs, evidence integrity, isolation and replay in [both review modes](WEEK3_IMPLEMENTATION_PLAN.md#w315--shared-state-and-specialist-validation). Confirm that the widget distinguishes an invalid handoff from a valid result with no support. Keep PDF intake and saved decisions for later increments.

### Week 2 history and follow-ups

**Mac verification.** Both scripted providers passed the shared browser scenarios with native keyboard selection on macOS. See [verification history](IMPLEMENTATION_PROGRESS.md). Windows verification remains open.

**W2.10.6 · Historical benchmark.** Preserve the December 15 scripts as reference material. Keep the original sample separate from the planned 30-case evaluation. Verify the archive cannot start an experiment or write local reports in the tracked directory.

**2026-12-19 · W2.10.5.1C contact checks.** All 14 [review cases](WEEK2_EVALUATION_PLAN.md#contact-regression-checks) pass on macOS before and after simulated evidence review. Check each recipient separately and reject missing or mislabeled contact values. Windows verification remains open. Local financial chat is now opt-in.

**2026-12-16 · Retrieval inputs verified locally.** The [search dropdown](https://github.com/ynvbalu/loan-user-chatbot/pull/42) is merged. Keep the current defaults and implement one approved step at a time.

1. [W2.10.5.1A](WEEK2_IMPLEMENTATION_PLAN.md#w21051a-preserve-the-original-question) — Verified locally. Only embeddings receive expanded headings. Both simulated-provider suites passed.
2. [W2.10.5.1B](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051b-incremental-embedding-and-indexing) — Offline checks passed for refresh, staging and recovery. Review the [Windows preview](WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-an-existing-index-on-windows), model identity and collection capacity before any live changes. [Pinned builds](WEEK2_KNOWLEDGE_BASE_PLAN.md#embedding-version-safeguards) passed simulations. No historical alias migration or live rebuild was authorized.
3. [W2.10.5.1C](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration) — [Local intake verified](WEEK2_KNOWLEDGE_BASE_PLAN.md#review-financial-sources-on-windows) for historical VA guidance and three CFPB sections.
   - [Financial chunking](WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows) — All 67 passages verified across 73 local chunks.
   - [Financial index](WEEK2_KNOWLEDGE_BASE_PLAN.md#index-financial-references-on-windows) — Verified 73 points in `loan_financial_references`.
   - [Financial retrieval](WEEK2_KNOWLEDGE_BASE_PLAN.md#search-financial-references-on-windows) — Preview offline and verify read-only top-five results against the local checkpoint. Keep VA historical pages distinct from CFPB rules and interpretations. Reject stale or out-of-scope evidence. [Pilot](WEEK2_EVALUATION_PLAN.md#financial-source-checks) found all three target citations in the top five.
   - [Financial validation](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) — Check three cases per scenario. Verify exact coverage, reject conflicting sources and record failures before considering chat integration. Keep live checks opt-in and read-only. All five negatives passed.
   - Evidence selection follow-up — Verify a versioned classifier on the same nine cases. Require complete citation sets and explicit abstention for missing facts. No changes to ranking or chatbot behavior. V2 passed 8/9. Check that selecting a list entry excludes unrelated siblings while retaining its governing clause.
   - Compare raw and locally reviewed selections for sibling clauses. Preserve all original retrieval and scoring labels. Report offline replay separately from paid results. Offline replay corrected M3. The combined live run passed 9/9 before and after local review. Measure benefit on unseen cases before chat integration.
   - [Independent financial comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-comparison) — Evaluate 15 unseen synthetic questions once. Require all five negatives to abstain, measure exact citations on ten positives and flag any dropped required clauses. Compare local review latency and cost before deciding on chat integration. Both passed 10/15. Next, address incomplete clause retrieval and selection before financial chat integration.
   - [Clause recovery](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) — Fix missing context without widening source permissions or adding provider requests. Keep five final passages, require all negative cases to abstain and retain baseline successes. Report remaining misses before chat integration. Live v4 classification passed 13/15. Revised local review passed 15/15 on recorded decisions. The [full live check](WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) passed 13/15 with local review. Resolve incomplete and unsupported selections before financial chat.
   - [Evidence safeguards](WEEK2_EVALUATION_PLAN.md#financial-evidence-safeguards) — Restore required governing clauses within the verified candidates and withhold support for missing contact details. Regression passed 13/15 before MiniLM and 15/15 after review. Validate unseen wording before financial chat.
   - [Independent validation](WEEK2_EVALUATION_PLAN.md#independent-financial-validation) — Freeze 15 fresh questions, compare both arms once and report plural and wrong-recipient probes separately. Require exact citations and safe abstentions before financial chat. Both live arms passed 15/15. Both forced errors bypassed the original guard. Verify the independent preview alongside the holdout and preserve the passing PR #53 guard tests. The [chat integration](../loan-user-agentic-python-service/README.md#financial-document-chat) uses these checks in a read-only source mode.
4. [W2.10.5.2](WEEK2_IMPLEMENTATION_PLAN.md#w21052-view-retrieval-details) — Verified locally. Expand a reply to see ranking changes, selected, sent and cited passages, and timings without a second request.
5. [W2.10.5.3](WEEK2_IMPLEMENTATION_PLAN.md#w21053-validate-evidence-and-clarify-ambiguity) — Verified locally. Check the applicable rule and its conditions, ask one focused question for missing details and withhold unsupported claims. Policy advice creates no proposal or write.
6. [W2.10.5.4](WEEK2_IMPLEMENTATION_PLAN.md#w21054-preserve-policy-tables) — Verified locally. Preserve PDF and Markdown workload limits with their units, role, applicable exceptions and source location.
7. [W2.10.5.5](WEEK2_REASSIGNMENT_PLAN.md) — Deferred to [W3.8](WEEK3_IMPLEMENTATION_PLAN.md#follow-up-work). Verify officer roles and workload limits before comparing candidates.
8. [W2.10.6](WEEK2_EVALUATION_PLAN.md#w2106-search-strategy-comparison) — The [30-case search scorecard](WEEK2_EVALUATION_PLAN.md#scorecard) measures retrieval. Keep it separate from the 60 financial runs and the 30 proposed Week 3 workflows.
9. [W2.11](WEEK2_IMPLEMENTATION_PLAN.md#submission-package) — Use the reviewed Week 2 tag above for the code snapshot. Track submission separately.

### Earlier search milestones

**2026-12-15 · Local selector verified.** The [backend PR](https://github.com/ynvbalu/loan-user-chatbot/pull/41) targets main. The [dropdown](WEEK2_IMPLEMENTATION_PLAN.md#w21051-chatbot-dropdown) is on a dependent branch. Review it before starting [per-reply retrieval details](WEEK2_IMPLEMENTATION_PLAN.md#w21052-view-retrieval-details).

**2026-12-15 · W2.10.5 backend.** [PR #40](https://github.com/ynvbalu/loan-user-chatbot/pull/40) merged. Verify all four [policy search strategies](WEEK2_IMPLEMENTATION_PLAN.md#w2105-search-strategies-for-policy-questions) through the chat API. Preserve semantic search by default, scoped evidence, citation checks and replay protection. Keep the dropdown and evidence panel for subsequent increments.

The [15-question live pilot](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) reached 86.7% mean Recall@5 with reranking. Keep the 90% target. Investigate withheld answers with complete evidence separately from missing passages before the final evaluation.

**2026-12-15 · Answer quality before the dropdown.** Try [field and paragraph selection](WEEK2_IMPLEMENTATION_PLAN.md#answer-quality-before-the-dropdown) on fixed evidence. Require locally resolved quotes, field-specific number checks, zero extra provider calls and unchanged legacy behavior. Compare completeness, misleading claims and citation support before recommending any change to the default.

**2026-12-15 · W2.10.5.1.** Build the [chatbot dropdown](WEEK2_IMPLEMENTATION_PLAN.md#w21051-chatbot-dropdown) on [PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41). Expose only enabled strategy names and the default when explicitly enabled. Verify keyboard access, safe fallback, unchanged retries and per-chat isolation. Leave retrieval details to W2.10.5.2.

**W2.10.5–W2.10.6 · Planned.** [PR #39](https://github.com/ynvbalu/loan-user-chatbot/pull/39) merged at `9ffbc09`. Start with one backend strategy per policy lookup, then add the optional dropdown and expandable retrieval details as separate increments. Compare semantic, keyword, hybrid and reranked hybrid search before changing any defaults. Keep the existing Spring and approval workflows independent.

### Earlier Week 2 checks

**W2.10.4 count regression.** Verify that “What about Linda?” can inherit an availability lookup while “How many users?” gets its own tool selection, even after another count. Check both sequences with simulated services.

**PR #39 review.** Verify that ambiguous handoffs make zero policy or Spring calls. A short follow-up to a successful dynamic availability or loan lookup must use the same read tool with a fresh target, without carrying forward observations or write permissions.

**W2.10.4.** Start from [PR #38](https://github.com/ynvbalu/loan-user-chatbot/pull/38). Test [read-only routing](WEEK2_IMPLEMENTATION_PLAN.md#w2104-dynamic-tool-selection) with rewriting off. A model choice must never authorize a write or supply an approval. Measure correct tool selection separately from retrieval and answer completeness. Hybrid retrieval remains a later step.

**W2.10.3 review follow-up.** A prompt that exceeds the rewrite budget may fall back to the original question only while its turn is active. Require zero embedding requests if the turn has expired, including during the Qdrant collection check.

1. Use `v1.0.0` as the Week 1 regression baseline. Keep the existing Windows setup working.
2. Keep the [historical and current desk checks](WEEK2_EVALUATION_PLAN.md#historical-answer-recheck) in the regression set. Measure generated answers and direct quotations separately.
3. Keep [structured evidence](WEEK2_IMPLEMENTATION_PLAN.md#w2102-structured-evidence) opt-in. The [live v5 comparison](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions) found 19/20 supported claims and 6/10 complete answers. Track missing qualifications and ambiguous requests separately from table display.
4. Keep [query rewriting](WEEK2_IMPLEMENTATION_PLAN.md#w2103-query-rewriting) and [model routing](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) independently optional. The first live router trial matched 9/12 decisions. Track the three clarification errors separately from search quality. Hybrid retrieval remains a proposed next step. The [independent wording check](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording) reached 88.7%, below the 90% mean Recall@5 goal.

### Reading the earlier phases

The original acceptance criteria below remain as a historical reference. **Phase 4** and **Phase 2.1–2.7** are both Week 1 work. The older numbering describes engineering increments. New Week 2 work uses **W2.1–W2.10**. Check [progress](IMPLEMENTATION_PROGRESS.md) before treating any historical proposal as pending.

## File conventions

Python paths start at `loan-user-agentic-python-service/`. Java paths start at `loan-user-backend-service/src/main/java/com/loan/`. Frontend paths start at `loan-user-frontend/`. New files below are proposals. Preserve existing endpoints and allow legacy clients to omit new optional fields.

## 2.1 Structured chat responses

This Week 1 enhancement follows Phase 4.6 in implementation order. Add a Pydantic response contract in `src/core/models.py`, record validated outcomes in `src/core/tools.py` and `src/core/memory.py`, and expose `POST /api/v1/process/structured` in `src/api/routes.py`.

**Acceptance** — Preserve the original text API. Use Spring data for each successful tool result, distinguish pending approval from completed transfer, and keep uncertain outcomes separate from success. Reject malformed structured data. Replaying the same keyed submission across formats must never repeat a write. Verify both provider configurations with offline tests and the local Playwright stack.

## 2.2 Token usage tracking

Capture provider usage once per model run through `src/core/token_usage.py` and the shared client in `src/core/llm_factory.py`. Report request totals through `src/api/routes.py` and typed metadata in `src/core/models.py`.

**Acceptance** — Test both simulated providers with streamed decisions and synchronous extraction. Isolate simultaneous requests, distinguish incomplete reports from zero calls and avoid double counting cached replies. Keep the plain response body and log only aggregate usage. Cost, latency and storage remain separate increments.

## 2.3 Latency tracking

Extend the request tracker in `src/core/token_usage.py` and the API metadata in `src/core/models.py`. Measure model runs, all five tools and the direct confirmation path in `src/api/routes.py`.

**Acceptance** — Measure elapsed server time with a monotonic clock. Include failed calls, cap running work at the request snapshot, keep concurrent turns separate and show fresh timings on replay. Preserve token counts, plain-text responses and approval behavior. Verify JSON and plain response headers with synthetic providers.

## 2.4 Estimated AI cost

Use a local price table in `src/config/pricing.py` and the existing request metrics to estimate standard USD text charges per model call. Return a per-request total through structured metadata and plain-text headers.

**Acceptance** — Verify default provider rates, small costs, cache pricing, per-call context thresholds and replay. Verify that missing usage, unknown models and unsupported pricing details cannot display a misleading zero cost. Keep the calculation offline and preserve business behavior.

## 2.5 SQLite metrics persistence

Append measurements for both chat formats through `src/core/metrics_store.py`. Configure the local file in `src/config/settings.py` and isolate test databases from the normal service. Keep reporting endpoints and the dashboard for later phases.

**Acceptance** — Verify persistence across restarts, session grouping without raw identifiers, concurrent writes, error outcomes, unavailable cost and replay accounting. Verify that a locked file cannot trigger a second business operation or change the chat response. Exclude chat content, credentials and business records.

## 2.6 Metrics REST API

Expose `GET /api/v1/metrics/summary` via `src/api/metrics.py` and a read-only aggregate in `src/core/metrics_store.py`. Use the existing provider names for optional filtering.

**Acceptance** — Verify the all-provider and filtered totals, replay counts, latency, HTTP errors, incomplete reporting and empty results. Keep the response free of identifiers and row details. Reads must preserve the database and return a generic error on storage failure.

## 2.7 AI Metrics dashboard

Use the summary endpoint in `src/services/metrics.ts` and `src/pages/Metrics/index.tsx`. Add navigation at `/metrics` and refresh after chat submissions. Keep loan and user records on Spring Boot.

**Acceptance** — Compare the rendered totals to SQLite-backed API responses. Check provider filters, empty results, replay counts, missing estimates, mobile layout and recovery from a failed read.

## 4.1 Token-aware history

**Change** — Add `src/core/context.py` for a deterministic history selector and `src/config/settings.py` settings for a model budget and reserves. Use `src/core/memory.py` for bounded storage, `src/api/routes.py` for the locked snapshot and `src/core/agent.py` for final prompt accounting before each model call. Keep ten exchanges as an upper bound. If importing a tokenizer directly, declare it in `requirements.txt` and `pyproject.toml` and synchronize `poetry.lock`.

**Acceptance** — In `tests/test_context.py` and `tests/test_memory.py`, use a fake counter for exact boundaries and exercise the configured tokenizer offline.

- Count system instructions, tool schemas, current input and scratchpad, allowing room for output and message overhead. Include skill text when added. Keep the newest contiguous complete pairs that fit in chronological order.
- Test empty, exact-fit, oversized and multilingual histories. Drop history before touching the current request. If required content alone exceeds the budget, stop with a safe explanation before another model call. Unknown model tokenization has a documented conservative fallback or fails configuration clearly.
- Trimming leaves the pending transfer intact and cannot change its expiry. Existing short follow-ups still resolve. No extra model calls for summarization.

## 4.1.1 Provider selection

Support OpenAI and Mistral through a shared factory, provider-specific settings and the Windows launcher. Verify the agent and field extraction use the selected provider and never require the other provider's key.

## 4.1.2 Browser regression testing

Run [Playwright](TESTING.md) against isolated local services and a fresh H2 database. Exercise both providers with scripted responses, including tool calls, history trimming, approval lifecycle and dashboard refresh after writes. Require a passing browser suite without credentials, local failure artifacts, and cleanup that leaves the regular application running. Keep live testing opt-in.

## 4.2 Session and context boundaries

**Change** — Refine `Conversation`, `Transfer` and `Turn` in `src/core/memory.py`. Keep session business context limited to validated references such as a last resolved username. Store pending approval separately from both references and transcript. Keep original input, tool results, scratchpad and execution counters request-local. Wire `src/api/routes.py`, `src/core/agent.py` and `src/core/tools.py` to pass only the needed context. Continue fetching mutable facts from Java.

**Acceptance** — Extend `tests/test_memory.py` and `tests/test_transfer.py`.

- Interleave two UUIDs and simultaneous same-session turns. Verify isolation, serialization, independent sessionless calls, reset, idle expiry, capacity eviction and busy behavior. A failed turn leaves no execution state for the next request.
- A clear reference can survive history trimming. Ambiguous references prompt clarification without writes. A changed OOO status is rechecked before transfer.
- Confirm once immediately before expiry. At 300 seconds, after cancellation, intervening text, reset or another session's Yes, no unauthorized transfer occurs. Two concurrent confirmations produce at most one POST. Preserve immediate explicit commands.

## 4.3 Versioned prompts

**Change** — Add `src/core/prompt_loader.py` and `src/prompts/v1/` with `system.txt`, `transfer.txt`, `check_ooo.txt`, `check_loans.txt` and `set_ooo.txt`. Move the inline instructions from `src/core/agent.py` and `src/core/tools.py` without changing their meaning. Select a pinned version in `src/config/settings.py`. Resolve UTF-8 files relative to the package, validate allowed names and variables at startup, and cache by version and name. Keep history and scratchpad placeholders in code.

**Acceptance** — `tests/test_prompts.py` checks rendering from different working directories, literal JSON braces, user text containing braces, missing variables, missing files and invalid versions. A bad configuration fails before serving requests. A second fixture version can be selected and rolled back without editing callers. Run `tests/test_chat.py` and transfer tests against v1. Log only template identifiers and versions.

## 4.4 Discover and load application skills

**Change** — Add `src/core/skills.py` to discover `src/skills/*/SKILL.md` at startup under a fixed local root. Define a small metadata contract with unique name, description, version and allowed tool names. Validate against the existing tool registry. In `src/core/agent.py` expose compact descriptions, then load relevant instructions per turn within the context budget. Keep the shared executor free of mutable session selection. Treat skill files as trusted repository content with no executable hooks.

| Proposed file under `src/skills/` | First supported behavior | Acceptance example |
| --- | --- | --- |
| `loan-analysis/SKILL.md` | Read-only loan presence and count using `check_user_loans` | ALEX returns two on seed data. No write tool runs. Clarify an ambiguous owner. |
| `ooo-management/SKILL.md` | Distinguish availability queries from explicit status changes | A question issues only a read. Explicit available and OOO commands send the correct boolean. Missing or invalid status causes no PUT. |
| `loan-reassignment/SKILL.md` | Use the existing all-loan workflow and current eligibility checks | An inferred transfer waits for approval. In-office sources, failed checks and selected-ID requests cause no all-loan POST. |

Implement discovery first, then add and test one skill at a time. Keep `get_user_count` available independently. Enforce write checks in `src/core/tools.py`, including strict extraction validation. Skill prose cannot authorize a mutation.

**Acceptance** — `tests/test_skills.py` discovers a valid fixture without editing a registry, loads only relevant bodies and rejects duplicate names, invalid metadata, unknown tools and paths escaping the root. Test all three examples, ambiguous intent, concurrent sessions and a follow-up that changes skills. No user-provided path is opened.

## 4.5 Bound external calls and handle failures

**Change** — Centralize Spring calls in `src/core/backend_client.py`. Use `src/config/settings.py` for positive connect/read timeouts, model timeout, attempt limits and total turn deadline. Apply the policy in `src/core/tools.py` to all five tools and extraction calls. Keep `src/core/agent.py` at three iterations by default and bound elapsed time in `src/api/routes.py` including direct confirmation. Account for SDK retries in one place. Reduce debug output in `src/main.py`, `src/core/agent.py` and `src/core/tools.py`.

**Acceptance** — Add `tests/test_reliability.py` with fake clocks, mocked HTTP and model failures.

- Retry only transient reads such as timeouts, 429 and selected 5xx responses, with capped backoff inside the deadline. Verify exact attempt counts. Never replay a turn, PUT or POST automatically. Validation errors, 404 and 409 stop immediately.
- Repeated parser errors terminate at the configured cap. Slow calls cannot initiate further writes after the deadline. A timed-out in-flight write has an uncertain outcome. Advise checking assignments or status before trying again.
- Invalid extraction, malformed backend responses and empty model output produce safe answers or controlled errors. No invented success, raw exception, credentials, personal data or prompt text in responses or logs. Preserve the existing nonempty observation fallback.

## 4.6 Prevent duplicate writes

**Change** — Guard repeated tool actions within a turn in `src/core/memory.py` and `src/core/tools.py`. For repeated HTTP submissions, propose an optional client-generated `request_id` in `src/components/ChatbotWidget.tsx` and Python `src/core/models.py`. Reuse it for the same submission. In `src/api/routes.py` check duplicates under the session lock before consuming approval. Carry a stable operation key through `src/core/backend_client.py` for OOO and transfer writes. A confirmed transfer uses the proposal's operation identity.

In Java, accept an optional idempotency header in `controller/UserController.java` and `controller/LoanController.java`. Add `service/IdempotencyService.java`, `entity/WriteReceipt.java` and `repository/WriteReceiptRepository.java`. Use a unique operation key and a normalized payload fingerprint. Commit the receipt and business mutation atomically with the existing services. Bound receipt retention and document its window. H2 restart loses receipts. Legacy unkeyed requests only receive within-turn protection.

**Acceptance** — Add `tests/test_idempotency.py` and extend `loan-user-backend-service/src/test/java/com/loan/LoanApiTest.java` with independent transactions for concurrency. Verify widget ID creation and reuse with an automated frontend test when introducing that field.

- Repeated tool calls, concurrent duplicates and a lost response followed by the same keyed request cause one mutation and return the recorded result. Reusing a key with different arguments returns conflict. A fresh intentional request remains possible.
- Failed transactions leave no successful receipt. Replaying an old transfer cannot move loans newly assigned to the source during the retention window. Existing manual selected-ID transfers, chat OOO checks and clients omitting the header continue to work.

## Phase exit

Require evidence for each acceptance group and the baseline regression scenarios. Keep the three services runnable locally on Windows. Defer production identity, durable storage and deployment design to separate planning. RAG, MCP, LangGraph, Redis and AWS are outside Phase 4.
