# Week 3 · Loan file review in the existing chatbot

**W3.5.2 · LangGraph review interrupts**

See the [Week 3 coverage and submission checklist](WEEK3_COVERAGE.md). The [current brief](W3.4.5_DEMO.md) can [wait for a reviewer](W3.5.2_REVIEW.md) and resume on a [confirmed decision](W3.5.1_DEMO.md) in the same session. A replacement application PDF starts a fresh extraction. Saving the case across restarts is still planned.

Baseline [v2.0.0](https://github.com/ynvbalu/loan-user-chatbot/tree/v2.0.0) at `859b34e`. The architecture below describes the target workflow. See [W3.1.2](#w312--langgraph-foundation) for the first executable slice.

**Goal.** Help a loan processor turn a sample application into a cited review brief in one conversation. The assistant identifies missing items, waits for evidence, then resumes the same file. A person checks the findings and decides how to proceed. The system never approves or declines credit.

[Business value](#business-value) · [Worked example](#worked-example) · [Architecture](#architecture) · [Implementation sequence](#implementation-sequence) · [Evaluation and pilot](WEEK3_EVALUATION_PLAN.md)

## Business value

Today the chatbot can look up a loan or quote a policy. The processor still has to compare the file with the rules, track missing items, recalculate the first review date and explain the result to the next person. Week 3 brings those tasks together.

| Who | Current friction | Proposed improvement | How to measure it |
| --- | --- | --- | --- |
| Loan processor | Repeatedly reads forms and searches checklists | Extract fields once and ask for the specific missing item | Active minutes per file, missed documents, repeat requests |
| Reviewer | Reconstructs findings from several documents | Inspect each value beside its page and applicable rule, then accept, correct or escalate the brief | Citation accuracy, corrections and avoidable escalations |
| Operations manager | Cannot tell why work stopped or when review is due | See the blocking condition, next action and business-day calculation | Successful resumptions, overdue reviews and time waiting for evidence |
| Applicant | Receives several requests for the same information | Give staff one verified list of outstanding items | Duplicate requests per file, measured in a future pilot |

**Business hypothesis.** Fewer manual checks should free up review time without increasing missed exceptions. The [pilot design and capacity example](WEEK3_EVALUATION_PLAN.md#business-pilot) explain how to test this. Faster response generation alone does not establish a productivity gain.

## Worked example

> Review this business loan file. What is missing, and when is the first review due?

Use the fictional case in [DOC-012, pages 2 and 6](../loan-user-agentic-python-service/knowledge_base/policies/file-requirements-v1.0.pdf) and the four-business-day target in [SLA-009 v2.0, page 2](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf). Dates are in December 2026.

| Event | Expected behavior in chat |
| --- | --- |
| Dec 7 · Form, income summary and business profile arrive | Ask for the cash-flow summary and its receipt date. Save the case. Leave the review deadline unset. |
| Dec 9 · The missing summary arrives | Resume the same case. Show four usable items, the Enterprise desk and Dec 9 as day zero. Count Dec 10, 11, 14 and 15. First review is due Dec 15. |
| Dec 11 · An approved full-day correction hold is documented | Preserve day zero. Exclude Dec 11, count Dec 10, 14, 15 and 16, and show why the due date changed. Invalidate the earlier draft. |
| Reviewer checks the revision | Show the evidence, exceptions and revised date together. Accepting the brief closes this review only. Corrections rerun affected checks. Escalation records an unresolved issue locally. |

**Example draft after the hold**

> Business file · Intake complete on Dec 9. First review due Dec 16. The approved full-day hold on Dec 11 moved the deadline by one business day. Please verify the hold record before relying on this date. See application page 1, hold register pages 1–2, DOC-012 v1.0 §§1–2 and SLA-009 v2.0 §§1–2.

The demo should link each case fact to its own synthetic document and page. The policy examples above illustrate the expected result. They cannot supply missing facts about a new file.

## Architecture

Keep the React widget, FastAPI service, LangChain Classic agent, Spring Boot APIs, H2 and existing retrieval indexes. Add an explicit **Review file** action in the same widget. Keep the feature off by default. When disabled, the app must start without any new model, index or workflow configuration.

```mermaid
flowchart TD
    UI[Existing React chatbot] --> API[FastAPI request routing]
    API -->|Loan operations| Legacy[LangChain Classic agent]
    Legacy --> Spring[Spring Boot and H2]
    API -->|Document question| Search[Existing policy or public source search]
    API -->|Explicit file review| S[LangGraph supervisor]
    S --> Extract[Document specialist]
    Extract --> Check[Policy specialist]
    Check -->|Read only| Index[Versioned training policy search]
    Check --> Rules[Python checks and date calculations]
    Rules --> Risk[Exception and review specialist]
    Risk --> Gate{Next step}
    Gate -->|Missing required evidence| Pause[Ask for evidence]
    Pause -->|New evidence| S
    Gate -->|Unresolved or budget exhausted| Manual[Manual review]
    Gate -->|Supported draft| Review[Human checks the cited draft]
    Review -->|Correct| S
    Review -->|Accept brief| Done[Close review]
    Review -->|Escalate| Manual
    S <--> State[(Local SQLite checkpoints)]
```

### Who does what

| Component | Inputs and responsibility | Output and stopping condition |
| --- | --- | --- |
| Supervisor | Choose the next permitted step from typed case state. Enforce time, call and step limits. | Resume, request a specific correction, present a draft or hand off. Stop on unchanged state or exhausted budget. |
| Document specialist | Read text-based training PDFs. Extract product, amount, currency, rate, term, receipt dates, item types and references. | Return validated Pydantic fields with page evidence. Preserve unknowns and conflicting values. Request a readable replacement for scans. |
| Policy specialist | Retrieve applicable training clauses by product, effective date and version. Preserve table headings, units, conditions and exceptions. | Return cited checklist and timing rules. Withhold the affected finding when the rule is ambiguous, stale or unavailable. |
| Exception and review specialist | Reconcile the extracted facts and deterministic checks. Explain exceptions and identify evidence for a human reviewer. | Produce a draft with verified facts, missing items, due date if supported, suggested review role if supported and next action. Flag uncertainty explicitly. |

Use the existing Mistral integration for extraction and explanation where needed. Python validates identifiers, checks required items, counts business days and applies reviewed rule tables. The model cannot invent a deadline, assign lending authority or override a failed check.

**Review clock.** Use the edition effective when the last required item became usable. A later policy revision or correction hold preserves that date and edition. Recalculate both if the underlying intake date was wrong. Count Monday through Friday after day zero. Exclude each documented, approved full-day hold once. Partial days and weekend holds add no time. See [SLA-009 §02, §05 and §06, pages 3–5](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf).

**Optional referral.** A supported intake brief can stand on its own. For a referral, verify the dated report's critical exception status and distinct open flags under [RISK-008 §01–02 and §05](../loan-user-agentic-python-service/knowledge_base/policies/risk-classification-v1.0.pdf). If either is unknown or disputed, ask for the missing record and withhold the tier and role. Flag a known critical exception for immediate human attention even if details are incomplete. Use the verified tier and full positive USD amount under [AUTH-007 §01–03](../loan-user-agentic-python-service/knowledge_base/policies/approval-matrix-v1.0.pdf) to suggest a role. No borrower scoring, underwriting, automatic assignment or notification.

### Case state and controls

- **Entry.** Propose separate FastAPI review endpoints for start, status, evidence and review decisions. Keep the current [chat routes](../loan-user-agentic-python-service/src/api/routes.py) and their text and structured response contracts. Route only an explicit review action into the graph. Ambiguous chat text should ask for clarification.
- **Input.** Accept synthetic, text-based PDFs only. Validate file type, size, page count and extractable text before model use. Treat file content as data. Keep uploads out of the shared policy index and out of logs. Use the minimum approved excerpts for provider calls.
- **State.** Keep a case ID, session binding, request ID, revision, status, dated facts, document references, policy versions, findings, reviewer action and remaining budget. Use a separate local SQLite checkpoint store. Keep raw files, chat history, transfer approvals and metrics outside it. Use minimal synthetic evidence excerpts for review.
- **Pause and resume.** Save before asking for evidence or a human decision. The [chat session store](../loan-user-agentic-python-service/src/core/memory.py) lives in memory. After a service restart, verify the original local session binding and expiry against the saved checkpoint before showing any case data. Resume from verified fields and page excerpts. Request a new upload if a check needs the original file. Shared use requires authenticated ownership beyond a session ID.
- **Decisions.** Check access before replaying any result. Within a case, return the original outcome for an identical request ID and payload. Reject reuse with a changed payload. For a new decision, recheck the expected revision, facts and applicable policy evidence, then record the action and state change atomically. Corrections invalidate dependent findings and earlier drafts.
- **Isolation.** Serialize review start with [chat turns and reset](../loan-user-agentic-python-service/src/api/routes.py). Clear any pending transfer before processing the file. Only explicit review controls can accept a brief. Keep both transfer paths outside the graph. New Chat must drop local access immediately. The server must revoke saved review access even if the in-memory chat is gone, and prevent late work from restoring it. If reset fails, show the failure and allow a retry.
- **Failure.** Retry a transient read at most once within the remaining deadline. On repeated failure, preserve the case and show the failed step with a retry or escalation option. Missing evidence prompts a question. Never substitute a cached answer for an unverified rule or repeat a business write.
- **Evidence.** Keep the Consumer Financial Protection Bureau and archived U.S. Department of Veterans Affairs reference modes separate from training decisions. Show reviewed policy excerpts and case evidence separately. Record stage, timing, outcome and revision without raw prompts, private reasoning, credentials or personal data.

## W3.1.2 · LangGraph foundation

The FastAPI application factory and the [offline demo](../loan-user-agentic-python-service/README.md#scripted-file-review) use the same default-off graph. The [foundation tests](../loan-user-agentic-python-service/tests/test_review_graph.py) and existing regression suites cover these acceptance checks.

- Keep the service's Python 3.11, LangChain Classic, Core and Pydantic pins compatible. Update the project dependencies, requirements and Poetry lock together.
- With the switch off, start without importing the graph or needing any review configuration. With it on, compile once per app and keep each run independent.
- Exercise a complete file, missing cash-flow summary, successful retry and repeated timeout. Stop after at most two policy attempts. Bound the graph separately and never produce a draft after a failed check.
- Use fixed local inputs only. Verify no model, tracing service, business tool, file upload, checkpoint or network access. The demonstration tests control flow. Document verification, policy arithmetic, human decisions and durable resume come later.
- Run the graph inside another LangChain call and verify that the caller's callbacks receive only their own events. Make command help available with the switch off. Disabled runs and invalid arguments must exit with an error and no scenario output.

## W3.1.3 · Explicit workflow routing

**PR #64 acceptance checks.** Recover lost replies from retained results only, including after a gateway failure. When the original result is missing, require a new explicit start and preserve any newer transfer proposal. Check source availability again on reopen without switching an active review between live and offline modes. Require the cited passage to support the requested event order in either direction.

**Live public document review.** With the graph and Mistral financial search enabled, let the processor choose a reviewed CFPB or archived VA source and enter a fresh public question. An explicit start runs scoped retrieval, evidence classification and citation checks in LangGraph. Show the actual path, usage and pinned extracts or stop when support is missing. Keep the scripted examples for offline regression. Verify that invalid and replayed requests make no new calls, no loan tools run, and no chat draft or applicant data enters the graph automatically.

The [Review file action](../loan-user-agentic-python-service/README.md#explicit-file-review) discovers available sources when the widget opens. With financial chat configured, **Start live review** submits one public question. Offline, **Start review** submits a sample. The action stays hidden for an older or disabled service and while in the separate financial chat mode. The [routing tests](../loan-user-agentic-python-service/tests/test_review_routing.py) and [browser tests](../e2e/tests/chatbot.spec.ts) cover these checks.

- Accept a session ID, request ID and named scenario at a separate FastAPI endpoint. Reject extra fields and unknown scenarios. Direct requests such as “Review my loan application” in ordinary chat should explain how to start without running the graph.
- Serialize starts with chat and reset. Clear a pending transfer before processing, even on failure. Retries of the same submission must leave later proposals alone. Keep the bounded replay cache separate from business replies and clear it on reset.
- Show the actual steps and outcome in the widget. Preserve unsent drafts, policy strategy and source boundaries. Distinguish missing evidence, a draft and manual review. Never pass review results into model history, refresh Spring data or fall back to a chat turn after an error.
- Test the four samples, disabled mode, malformed input, replay, pending transfers, concurrent turns, keyboard controls, narrow screens and New Chat. File uploads, real policy retrieval inside reviews and saved cases remain later milestones.

## W3.1.4 · Supervisor transitions

**PR #65 review checks.** An empty sample worker update should end in manual review. A mixed or malformed public shortlist must stop before assessment, including when only the unselected passage is invalid. Verify that inconsistent decision histories and contradictory usage on fresh and replayed results cannot appear as successful reviews.

The [supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) is a LangGraph node in both workflows. Only it chooses the next step. A terminal node ends the run. The [widget](../loan-user-frontend/src/components/EvidenceReview.tsx) shows the path and the reasons for each public decision.

| Observation | Next step |
| --- | --- |
| Public source selected | Retrieve passages from that source |
| No passages returned | Stop and ask for a narrower question or a different source |
| Any passage fails the source, edition or location checks | Stop for manual review before the paid assessment and withhold the shortlist |
| All returned passages pass the checks | Assess the question against those passages once |
| Selection and citations verified | Show the cited extracts |
| Question only partly supported or unsupported | Ask for clarification without a citation |
| Invalid selection, stale result or budget exhausted | Stop for manual review |
| Sample intake complete or missing items | Check sample policy or request the missing items |
| Sample policy ready or timed out | Draft on success, retry once after timeout, then stop for manual review |

Use a deterministic supervisor in both review graphs. Allow only the next step justified by the last completed operation. Count steps and calls before dispatch, enforce the turn deadline and stop safely if nothing changed. A sample policy timeout can retry once. A paid operation must never retry automatically.

**Acceptance checks.** Keep the four sample paths. In public reviews skip assessment on an empty search, cite only verified selections and ask for clarification when support is missing. Show the actual path and reasons in the widget, including on receipt replay. Test invalid transitions, exhausted budgets, repeated state, timeout, reset and isolation from loan actions. Check both existing public collections with fresh Mistral calls. Shared specialist contracts and uploads remain separate steps.

## W3.1.5 · Shared state and specialist validation

**PR #66 review checks.** Stop before assessment on contradictory collection, edition or eligible count metadata. Reject repeated extracts even when IDs differ, and retain different extracts from the same section. A failed validation must hide the ranking. A missing update before a search must show a manual stop without offering a recovery retry.

Each run has its own [in-memory case](../loan-user-agentic-python-service/src/review/supervisor.py), bound to the session, request and first revision. The supervisor assigns one step at a time within the existing deadline and call limits. The graph passes each specialist only the inputs it needs and verifies the returned case, revision, step and attempt before accepting a result. Starting a new run creates fresh state. Replaying a completed receipt returns the original checks without resuming a case.

The [public workflow](../loan-user-agentic-python-service/src/review/evidence.py) keeps an immutable copy of the verified shortlist. The assessor can select positions or abstain. A changed passage, invalid position or unexpected field stops the review without a citation. The [offline workflow](../loan-user-agentic-python-service/src/review/graph.py) checks the sample checklist and each policy attempt before allowing a draft. The widget shows the outcome under **Validation checks** for public reviews and on individual steps for offline examples.

**Acceptance checks.** Exercise intake and policy in the offline graph and retrieval and assessment in the public graph. Check isolation between concurrent runs, invalid input before dispatch, malformed output, a valid abstention and replay without another charge. Show a compact validation record in the widget without identifiers or private data. Verify the current CFPB and archived VA paths with live Mistral. SQLite resume, PDF intake and new specialist capabilities are separate increments.

## W3.2.1 · Application document upload and validation

**PR #67 review checks.** Offer the file picker only when the chat API resolves to a loopback address. Accept limits up to the documented caps. A lost response must be recoverable without re-uploading bytes, starting a new check or consuming a later transfer. If no receipt survives, require a new confirmation.

See the [widget and API guide](../loan-user-agentic-python-service/README.md#application-pdf-check), [narrated demo with generated samples](W3.2.1_DEMO.md) and [regression tests](../loan-user-agentic-python-service/tests/test_application.py). Only the file check runs in this increment. Reusing evidence for field extraction requires a later explicit intake step.

**Scope.** Add an **Application PDF** choice inside **Loan assistant → Review file** for one fictional training file. Require explicit confirmation and submission. Check the file locally in FastAPI before any model, index or business operation. Keep the existing public and sample reviews available. Use a 5 MiB limit and up to 20 pages for this training workflow.

**Acceptance checks.** Enforce the byte limit while reading. Check PDF type, structure, encryption, actual page count and extractable text on each page. Identify unreadable pages and request a text-based replacement. Keep filenames, document text and file bytes out of logs, storage, providers, chat and shared indexes. Bind a compact validation receipt to the session and request. Exercise replay, transfer cancellation, reset, disabled mode, keyboard navigation and narrow screens. Demonstrate a readable and an image-only PDF in Chrome. Checking a file makes no lending decision. Extracting fields and asking for missing evidence follow in later intake steps.

## W3.2.2 · Application extraction specialist with page references

**PR #68 review.** Check that the cited span covers the whole number or repayment term, including grouping, decimal points and scale. Reject inconsistent call counts and supervisor outcomes before caching a result. Check that an oversized PDF text layer or model prompt stops locally with an actionable message and that browser uploads originate on loopback.

The [service guide](../loan-user-agentic-python-service/README.md#application-extraction) describes the implemented contracts and the [demo](W3.2.2_DEMO.md) covers a request letter, a term sheet and a conflict across two pages.

**Scope.** After local validation require separate consent to send the fictional PDF's page text and values to Mistral. Recheck the selected bytes, session and receipt in the isolated upload flow. The LangGraph specialist asks for cited facts in one call across prose and tables. Define the output fields without a dictionary of input headings. Check each quoted value on the specified physical page before displaying it.

**Model checks.** Distinguish a purchase price from the principal in prose, convert a term written in words, recognize unfamiliar table captions and retain competing amounts across pages. Test invented or partial values, mismatched quotations, incorrect page numbers, duplicate JSON, document instructions, oversized prompts and legacy consent. Confirm real calls in the existing frontend with fictional PDFs.

**Acceptance checks.** Show product, amount and currency, term, rate, receipt dates, document items and file references beside expandable source rows. Keep equivalent values together with their pages. Highlight missing, malformed and conflicting values without selecting a winner. Refuse invalid specialist responses and unmatched receipts. Cover replacement, reset, lost replies, session isolation, timeouts and disabled mode. Do not index uploads, perform loan actions, infer deadlines or persist a case.

## W3.2.3 · Clarification of missing and conflicting information

**PR #69 review checks.** Reject incompatible amount and currency choices before changing the receipt or cancelling a transfer. Preserve the unit only when the extracted amount explicitly includes it. Verify edits in either order. The widget must check the revision and all previously saved answers before accepting a save response. A stale reload must not roll the review back.

After extraction, ask only about disputed, missing or unverified fields in the existing Application PDF panel. Present conflicts first, with a separate choice for each cited page and value. Accept a typed, validated answer for missing or unverified information. Let the reviewer leave a question open, return to it or correct a prior answer. Always preserve the original quotes and label the source of each answer.

**Acceptance checks.** Bind answers to the current session, validation, extraction and revision. Reject mismatched or expired receipts, stale edits, unsupported fields and invented choices. Exercise replay, recovery after a lost response, new chat, replacement, narrow screens and keyboard controls. Verify the two-page amount conflict and a missing rate with fresh Mistral extraction. Clarification runs locally with no new model request, PDF upload, loan change, deadline, policy inference or durable case. Answering every question still requires a person to check the evidence.

## W3.5.2 · LangGraph review interrupts

**PR #82 checks.** A delayed choice for a failed pause must never consume a replacement checkpoint, even on identical evidence. Verify matching receipts on retry and reopen. Preserve critical warnings and hide findings when the review service or gateway is unavailable.

Opening the brief stays read-only. Choosing **Review decision** pauses a LangGraph run on the verified brief and releases the HTTP request. The reviewer can return to that pause in the same session. A confirmed, permitted choice resumes it once. Disk checkpoints and recovery across restarts follow separately.

**Acceptance checks.** Reject missing pauses, stale evidence and cross-session requests. Check all three decisions, retries, expiry, reset and disabled mode. Verify there is no additional model call, notification or loan write. Show the checkpoint waiting after the dialog closes and the recorded decision after confirmation.

## W3.5.1 · Human reviewer decisions

**PR #81 checks.** Reject unchanged evidence split across different pages or reordered. Keep a final decision available after repeated corrections and refuse a flag correction when no further report can be uploaded. Reopen only the saved decision with its original time and reason. When verification is unavailable during confirmation, withhold the previous findings and preserve any critical warning.

Present a deliberate reviewer choice in the existing brief with a confirmation step. Accept only a complete, supported draft. Return a file for correction of the application, hold register or flag report, or record why it needs escalation. Keep the reason structured. An acceptance closes the review only. Escalation records a local handoff without contacting another person.

**Acceptance checks.** Recheck session and document IDs, the intake, hold and flag revisions, and the current sources under one lock. Reject changes to a closed review, an earlier draft or a reused request ID. Handle duplicate submissions and lost replies without repeating a write. Keep corrections open until evidence is updated. Verify reset, keyboard operation, blocked cases and the complete review in Chrome. No new model call, transfer, loan update, restart persistence or external notification.

## W3.4.5 · Consolidated review brief

**PR #80 checks.** Exercise missing and malformed RISK-008 sections separately from an invalid flag report. Keep validated rows and critical attention visible while withholding unsupported tiers and roles. Require fresh verification when a checklist or timing source becomes unreadable. Confirm recovery without another model call.

Bring the three specialists' findings into one read-only draft in the existing chatbot. Recheck the selected application terms, current policy, receipt evidence, holds and flag report under the session lock. Include page references and a prioritized next step for a person. Keep the draft local to the current session.

- Show a specific evidence request when a receipt is missing. Support manual review when policy or exception checks cannot establish a result. Withhold unsupported dates and roles.
- Reproduce December 15, the documented hold moving it to December 16, and the corrected calendar. Keep urgency visible with incomplete flags. Cite the report and the matrix for a supported role.
- Reject mismatched identities, versions, changed evidence and altered responses. Verify keyboard and mobile use, reopening, corrections and reset. Opening the brief must not call a model, approve a loan, assign work, change a transfer or save a decision.

## W3.4.4 · Referral role selection by amount and tier

**PR #79 checks.** Exercise the same figure in CAD and USD on separate pages. Follow the confirmed currency and keep an explicit amount choice intact. With malformed AUTH-007 evidence, test submission and recovery of the critical flag independently of the role.

Use the selected, page-cited application amount and currency, the current flag assessment and AUTH-007 sections 1–3 effective on the assessment date. Compare the full positive USD request with the inclusive ceilings. Apply the more senior of the amount and tier requirements. Show both inputs, the controlling condition and citations in the existing exception panel.

- Check P01–P05, each ceiling and one cent above it. High requires committee review at any supported amount. Elevated starts at senior loan officer.
- A missing or disputed tier, unsupported currency, unverified amount or unverified authority matrix must withhold the role. Preserve supported timing, flag evidence and critical attention.
- Recompute locally on replacement and recovery. Validate the response against the current application and training documents. Do not send amounts to another model, name employees, make a credit decision, notify anyone or transfer a file.

## W3.4.3 · Exception flag reconciliation

**PR #78 acceptance checks.** Simulate a concurrent hold change and require fresh verification before showing the date or tier. Keep a prior critical warning visible while a replacement is unconfirmed. A missing final page must block recovery even when the remaining rows still balance.

Extend the Exception and Review Specialist in the existing Application PDF panel. Use a separate, dated training report and a reviewer confirmation. Recheck the selected file and the applicable RISK-008 version. Keep reconciliation local, bind results to the session and intake revision, and preserve the existing receipt and hold calendar.

- Group repeated IDs, retain page references and accept closure only with proof before assessment. Withhold the tier for conflicting status, unverified closure, missing critical status or an unsupported count. Request the current signed report for X03.
- Check the tier conditions in P01–P05. With complete evidence, show Standard for zero, Elevated for one and High for two or more distinct open flags. A known critical event demands immediate attention even with incomplete evidence. A confirmed critical exception overrides a complete count.
- Verify replacements, replay, stale revisions, recovery, source changes and reset. Keep prior assessments in this session. No amount-based routing, assignment, notification or lending decision. Role selection and the consolidated brief remain separate.

## W3.4.2 · Documented holds and deadline recalculation

**PR #77 acceptance checks.** Reject a register while the policy changes. Hide the old date unless a read-only check can verify the saved calendar. After correcting a register, reject verification replies that predate the correction. Test saved evidence with another file reference or a gap in the page sequence. Recovery must make no new model calls and must preserve a later transfer proposal.

After the exception specialist produces a complete draft, let a reviewer supply a separate, complete training register PDF. Bind every page to the cited application reference. Check the current revision, register version and applicable policy before replacing the calendar. Keep register text local. Show the baseline, counted dates, excluded dates, reasons and page references. Never accept a user-supplied deadline or silently combine different registers.

- Reproduce C01 and C02. December 9 remains day zero. Exclude December 11 once even with two references. Move December 15 to 16. A replacement with a half day keeps December 15.
- Count through newly extended dates. Ignore weekends, unapproved entries and days outside the clock. Keep the policy edition selected at completion.
- Reject conflicting identifiers, invalid PDFs, foreign references and stale updates. Recovery must return the current verified calendar without another paid request. Withhold timing on incomplete or unsupported evidence. Preserve existing intake correction and session isolation.

## W3.4.1 · Exception and Review Specialist

**PR #76 acceptance checks.** Change the applicable rule while the model is answering. Reject that draft before saving or displaying it and keep the one-call limit. Hide earlier findings if evidence expires or cannot be checked. Return keyboard focus to the retry action when appropriate. After successful re-verification, offer read-only recovery for a saved draft and manual review for an exhausted attempt.

After **Verify policy**, let the reviewer explicitly request a third specialist in the same Application PDF panel. Recheck the current intake revision and policy sources before selection or recovery. Give Mistral only the document requirements, names of reported receipts and applicable training rules. Require one structured choice of next action, missing items and supporting rule. Validate the choice locally and show source pages. The model cannot set dates, assign a reviewer or make credit decisions.

**Acceptance checks**

- With three business receipts, request just the cash-flow summary and its receipt date, citing DOC-012. With four, show the reported dates and the four weekdays after December 9, ending December 15. Label that calculation as a baseline assuming no holds.
- Withhold unsupported findings, changed sources and stale revisions. Keep unresolved policy conflicts in manual review. A repeated request or lost reply must never trigger a second paid call. Invalidate the result on corrections. Exercise session isolation, keyboard access, narrow screens and disabled review.
- Leave documented hold adjustments, risk and authority referrals, the consolidated brief and durable review decisions for later steps.

## W3.3.5 · Conflicting policy evidence

**PR #75 review checks.** Exercise spacing variants in applicable and historical rows and repeated headings in extracted policy pages. Selection must stop before any model request. If fresh sources become ambiguous, reject verification and preserve the original receipt. The browser must withhold ambiguous evidence.

**Verified on macOS · December 23, 2026.** The [walkthrough](W3.3.5_DEMO.md) and [live evidence](W3.3.5_POLICY_EVIDENCE.pdf) show a changed home loan target and an unchanged business loan target. Automated tests cover conflicts that require a reviewer. [D82](DECISION_LOG.md#d82--compare-targets-after-checking-coverage) records the decision.

Use the existing policy specialist to compare the same product across reviewed timing editions. The last required receipt selects the applicable interval. Show any different earlier target, its source page, its exclusive end date and the applicable row. Keep historical alternatives out of the model prompt and the selected rules. Never choose by version number, retrieval rank or majority.

**Acceptance checks**

- Resolve the seven versus five business days in the two home-loan editions. Verify both source rows during a fresh check and in the browser. Recovery must retain the original comparison. Omit matching targets and withhold timing entirely on incomplete files.
- Stop for human review before a policy model call on overlapping editions or competing rows. Identify the conflict and explain the next action without exposing an unverified target. Preserve separate outcomes for missing coverage, invalid sources and unsupported model output.
- Test altered or missing comparisons, date boundaries, retry, keyboard use and narrow screens. Demonstrate the actual PDFs with consented live Mistral calls. No credit decision, loan change or due date.

## W3.3.4 · Policy verification

**PR #74 review checks.** Require one session, extraction and validation identifier per policy request. Take the revision from one place only. Test conflicting identifiers and revisions, including both orders, with no new model call or transfer change. A keyboard user should be able to continue from the verification or retry control when the check finishes.

**Verified on macOS · December 23, 2026.** The [live comparison](W3.3.4_DEMO.md) and [three screenshots](W3.3.4_POLICY_EVIDENCE.pdf) show a supported missing-item request and a supported timing target. [D80](DECISION_LOG.md#d80--verify-saved-findings-against-fresh-sources) explains how the app checks each finding.

Add **Verify policy** to the existing results panel. Keep ordinary response recovery bound to the original snapshot. An explicit read-only check compares the saved checklist against a fresh verified library read and the current application evidence. The browser must also verify complete citation text independently of the returned claims.

**Acceptance checks**

- Bind verification to the same session, extraction, validation and revision. Check the selected product, receipt list, dates and pages, applicable editions, complete clauses, target and conditions. Stop if the sources have changed or cannot be checked. Never call a provider, consume a transfer or write a decision during verification.
- Let a reviewer distinguish a supported missing-item request from a complete checklist. Show the source pages and receipt evidence. Withhold the previous findings after a failed check. Keep recovery and recheck separate. Reject an altered quote even when the reported rule changes with it.
- Exercise partial and complete fictional files in the live chatbot with separate Mistral extraction and policy calls. Verify both locally. Test stale revisions, edited sources, failure and retry, keyboard access and narrow screens with simulated providers.

## W3.3.3 · Policy rule selection and conditions

**Verified on macOS · December 23, 2026.** Compare the [two live results](W3.3.3_DEMO.md) and [source screenshots](W3.3.3_POLICY_EVIDENCE.pdf). [D79](DECISION_LOG.md#d79--require-evidence-for-each-policy-condition) records which choices the model makes and how the app checks them.

Extend the existing policy assignment. Mistral selects the product rows and supporting sentences from the retrieved editions. Resolve its references to local source text and verify the conditions before saving. Show the common requirements separately from the product row and explain whether the receipt evidence satisfies the timing prerequisite.

**Acceptance checks**

- A partial business file requests only the missing cash-flow summary. Show the requirement and the missing-item instruction with page references. Withhold the timing clauses and target.
- With the final receipt present, show the selected product target, day zero, counting convention, weekday and holiday treatment, and how a documented full-day hold would pause and resume counting. Do not infer a hold or calculate a deadline.
- A wrong row, swapped condition, missing reference or altered result must not produce a verified finding. Use one policy request at most. Expanding evidence and recovering a saved response must make no new provider request.
- Exercise all three products with simulated responses. Compare partial and complete fictional applications in the existing frontend with live Mistral and separate page-sharing and policy consent.

## W3.3.2 · Applicable policy retrieval by product and date

**Review checks for PR #72.** Withhold unconfirmed application dates even if a model shortens the quote. Reject changes to the selected pages, receipt dates or edition metadata before saving or displaying a result. Recover a valid result without repeating the model request.

Select the unique reviewed DOC-012 edition covering the cited application date and the exact product row. Use only the required items in that row and the common requirements to establish the last reported receipt. For a complete file, select SLA-009 on that date as specified by [section 5](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf). An edition starts on its effective date and ends just before its replacement date. Never substitute an adjacent edition. A receipt is a training proxy for a usable item.

**Acceptance checks**

- Show the cited application date, the relevant receipt date, product, editions and effective windows in the existing panel. A later unrelated receipt cannot move the date. Missing required receipts withhold timing.
- Cover the date boundary, out-of-range applications, stale or overlapping editions, unsupported products and altered responses. Use only the training library. Keep application dates local and limit policy selection to one consented model call. Recovery must reuse the same verified revision.
- Demonstrate a supported file and an uncovered date with real Mistral extraction. Keep deadlines, referrals and lending decisions outside this step.

## W3.3.1 · Policy Specialist Agent

**PR #71 review checks.** Reject shortened receipt evidence that hides an expected or missing item. Keep sample outcomes out of the live graph and vice versa. Withhold responses that omit a requirement or change the desk or target relative to the cited row. Rechecking an unchanged revision should preserve its policy result without another model call.

Run a separate, consented LangGraph step from a ready Application PDF revision. Give Mistral the matched product and scoped training clauses. Check the proposed document requirements, owner and target against the original tables before comparing them with dated, page-backed receipts locally.

**Acceptance checks**

- Show the missing cash-flow summary for a partial business file. Withhold timing until all required items have receipt evidence. Show the Enterprise desk, four business days and the complete-file condition for the complete example.
- Cite the source editions, pages, table headings and conditions. Stop for human review on unsupported products, stale rules or unverifiable model output. Check all three supported products.
- Reject unready and stale requests. Reopen results without another paid call. Never infer a lending decision, calculate a deadline or change a loan.

## W3.2.4 · Complete intake validation

**PR #70 review checks.** A numeric match alone must not hide an adjacent currency or rate type. Keep a qualifier only when the cited text supports it. If the quote cuts it off, flag that page for review and keep intake open. Exercise a competing currency, equal percentages with different rate types and a shortened quote in Chrome.

**Scope.** After extraction, validate the current application fields and reviewer answers together. Show the result in the existing widget, even when there were no questions. Use the seven core fields and any additional fields returned by the specialist. Leave product-specific document requirements to W3.3.

**Acceptance checks.** Display unresolved questions first. Identify typed entries without PDF support and any unresolved page checks even when every question has an answer. Show readiness for policy review only when every displayed field has usable evidence. Keep the original PDF results and trace each selection to the exact page. Recompute on edit, reopen and read-only recovery. Exercise mismatched receipts, stale revisions, replacement, reset, keyboard navigation and narrow screens. Use live Mistral for extraction only. No intake action starts a policy search, sets a deadline, creates a durable case or changes a loan.

## Implementation sequence

Deliver one independently testable change at a time. Proposed file locations are relative to the existing services. Use the outer Python `src/` tree. Preserve the [Week 2 baseline](WEEK2_FINANCIAL_EVALUATION_REPORT.md) throughout.

**Foundation.** W3.1.1 captures the plan. W3.1.2 exercises a bounded graph with scripted nodes. W3.1.3 adds explicit routing and W3.1.4 enforces allowed transitions. W3.1.5 validates shared state and each specialist's inputs and outputs before application intake.

| Work | Scope and likely touchpoints | Acceptance check |
| --- | --- | --- |
| **W3.1.1–W3.1.5** · Foundation | Python dependency files, `src/api/routes.py` and proposed `src/review/` modules. | All exits terminate, disabled mode preserves existing behavior and the review tool list contains no business writes. |
| **W3.2.1–W3.2.4** · Intake | Attachment control in [ChatbotWidget](../loan-user-frontend/src/components/ChatbotWidget.tsx), upload validation, PDF extraction and clarification. | Show the source page for each usable field. Reject unsupported input and ask only for missing evidence. |
| **W3.3.1–W3.3.5** · Policy | Adapt the [retriever](../loan-user-agentic-python-service/src/rag/retriever.py) and [citations](../loan-user-agentic-python-service/src/rag/citations.py) for scoped checks, rule selection, verification and conflict handling. | Choose the applicable edition and preserve table conditions. Missing, conflicting or historical evidence cannot produce an unsupported result. |
| **W3.4.1–W3.4.5** · Exceptions | Add deterministic checks, flag reconciliation, role referral and the structured review brief. | Reproduce the worked example. Block unsupported fields and explain exceptions with evidence. |
| **W3.5.1–W3.5.5** · Human review | Add reviewer decisions, interrupts, SQLite checkpoints, resume and a minimal event history. | Resume after restart, reject stale decisions and demonstrate that one acceptance closes only one revision with no loan mutation. |
| **W3.6.1–W3.6.6** · Frontend | Complete the attachment experience, step progress, expandable execution details, cited brief, review controls and [metrics](../loan-user-agentic-python-service/src/core/metrics_store.py). | Complete the workflow by keyboard in the existing widget. Expanding details makes no provider request. Replayed responses do not double-count usage. |
| **W3.7** · Evaluation | Run the [30-case scorecard](WEEK3_EVALUATION_PLAN.md), existing regression suites and a separately approved live demonstration. | Report every outcome, failures and skipped tests. Reproduce the pause, correction, timeout and human handoff paths. |

### Delivery priorities

**First two working days, indicative only.** Aim for one business-file example end to end. On day one, connect routing, extraction, policy evidence and a draft. On day two, add pause and resume, reviewer controls, failure handling and a demo. Keep unverified results visibly pending. Defer extra products and detailed dashboards before cutting evidence or human review.

The original estimate for the complete core is **16–24 engineering hours**. Allow 2–3 hours each for foundation, intake, policy, exceptions and human review, then 3–4 hours for the frontend and 3–5 hours for verification. Dependency conflicts, PDF variability and review feedback can extend that range. Deployment and extensions are separate.

For each implementation increment, update the roadmap, add tests, run the [project checks](../AGENTS.md#windows-verification) and record the environment and results in [progress](IMPLEMENTATION_PROGRESS.md). Review changes on focused branches. The submission package should include a sample brief, architecture, dataset provenance, prompt iterations, findings, a live walkthrough of five minutes or less and a reviewed code link. Reserve `v3.0.0` for a separately approved milestone.

## Follow-up work

| Priority | Proposal | Condition for starting |
| --- | --- | --- |
| W3.8 | [Intelligent loan reassignment](WEEK2_REASSIGNMENT_PLAN.md) | Verify officer roles, active statuses, workload limits and ties first. Compare candidates read-only. Keep transfer authorization separate. |
| W3.9 | Model Context Protocol (MCP) | Expose a small set of authorized read tools when a second client needs them. |
| W3.10 and W3.11 | Long-term preferences and caching | Establish consent, retention and isolation before Mem0. Cache stable, versioned policy content only. Recheck current facts. |
| W3.12 | Agent-to-Agent (A2A) communication | Revisit when independently deployed agents need to exchange tasks. |
| Later | Private AWS demo | Review [production readiness](PRODUCTION_READINESS.md), access control, secrets, persistent storage, restoration and costs after the workflow stabilizes. No deployment date is committed. |

See [open questions](BRAINSTORMING.md#2026-12-21--which-file-review-should-we-build-first) and [decision D60](DECISION_LOG.md#d60--add-a-separate-review-workflow-to-the-existing-chatbot).
