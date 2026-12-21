# Week 3 · Loan file review in the existing chatbot

**W3.1.1 · Proposed design · 21 December 2026**

Baseline [v2.0.0](https://github.com/ynvbalu/loan-user-chatbot/tree/v2.0.0) at `859b34e`. Only the plan is complete. The new workflow, dependencies, live calls and deployment remain pending.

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
| Dec 11 · A documented full-day correction hold is added | Preserve day zero. Exclude Dec 11, count Dec 10, 14, 15 and 16, and show why the due date changed. Invalidate the earlier draft. |
| Reviewer checks the revision | Show the evidence, exceptions and revised date together. Accepting the brief closes this review only. Corrections rerun affected checks. Escalation records an unresolved issue locally. |

**Example draft after the hold**

> Business file · Intake complete on Dec 9. First review due Dec 16. The documented Dec 11 hold moved the deadline by one business day. Please verify the hold record before accepting this brief. Sources are DOC-012 §01 and §07, and SLA-009 v2.0 §01.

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
    Risk --> Gate{Enough verified evidence?}
    Gate -->|No| Pause[Ask for evidence or escalate]
    Pause -->|New evidence| S
    Gate -->|Yes| Review[Human checks the cited draft]
    Review -->|Correct| S
    Review -->|Accept brief| Done[Close review]
    Review -->|Escalate| Manual[Manual review]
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

For the optional referral section of a brief, use only explicit fictional flags under [RISK-008](../loan-user-agentic-python-service/knowledge_base/policies/risk-classification-v1.0.pdf) and the full amount under [AUTH-007](../loan-user-agentic-python-service/knowledge_base/policies/approval-matrix-v1.0.pdf). A missing report leaves the tier unknown. Keep intake completeness, file exceptions and referral role separate. No borrower scoring, underwriting, automatic assignment or notification.

### Case state and controls

- **Entry.** Propose separate FastAPI review endpoints for start, status, evidence and review decisions. Keep the current [chat routes](../loan-user-agentic-python-service/src/api/routes.py) and their text and structured response contracts. Route only an explicit review action into the graph. Ambiguous chat text should ask for clarification.
- **Input.** Accept synthetic, text-based PDFs only. Validate file type, size, page count and extractable text before model use. Treat file content as data. Keep uploads out of the shared policy index and out of logs. Use the minimum approved excerpts for provider calls.
- **State.** Keep a case ID, session binding, request ID, revision, status, dated facts, document references, policy versions, findings, reviewer action and remaining budget. Use a separate local SQLite checkpoint store. Keep raw files, chat history, transfer approvals and metrics outside it. Use minimal synthetic evidence excerpts for review.
- **Pause and resume.** Save before a question or human decision. Resume only for the bound session and expected case revision. Deduplicate retries by request ID and payload. Recheck changed inputs and policy versions before accepting a draft. A corrected file invalidates earlier findings that depended on it.
- **Isolation.** Starting a review must invalidate any pending next-turn transfer confirmation. A review response or bare “yes” cannot authorize a write. Keep both existing direct and confirmed transfer paths outside the graph. New Chat clears access to the old review. Expired cases cannot resume. A session ID alone is insufficient for shared or production access.
- **Failure.** Retry a transient read at most once within the remaining deadline. On repeated failure, preserve the case and show the failed step with a retry or escalation option. Missing evidence prompts a question. Never substitute a cached answer for an unverified rule or repeat a business write.
- **Evidence.** Keep the Consumer Financial Protection Bureau and archived U.S. Department of Veterans Affairs reference modes separate from training decisions. Show reviewed policy excerpts and case evidence separately. Record stage, timing, outcome and revision without raw prompts, private reasoning, credentials or personal data.

## Implementation sequence

Deliver one independently testable change at a time. Proposed file locations are relative to the existing services. Use the outer Python `src/` tree. Preserve the [Week 2 baseline](WEEK2_FINANCIAL_EVALUATION_REPORT.md) throughout.

**Start with the foundation.** W3.1.1 captures the plan. For W3.1.2, check LangGraph against the existing LangChain Classic and Pydantic versions, keep the lockfile and requirements aligned, and exercise a scripted graph without network access. In W3.1.3 add explicit routing. In W3.1.4 implement the supervisor's allowed transitions. In W3.1.5 validate shared state and each specialist's input and output before connecting any PDF or model.

| Work | Scope and likely touchpoints | Acceptance check |
| --- | --- | --- |
| **W3.1.1–W3.1.5** · Foundation | Python dependency files, `src/api/routes.py` and proposed `src/review/` modules. | All exits terminate, disabled mode preserves existing behavior and the review tool list contains no business writes. |
| **W3.2.1–W3.2.4** · Intake | Attachment control in [ChatbotWidget](../loan-user-frontend/src/components/ChatbotWidget.tsx), upload validation, PDF extraction and clarification. | Show the source page for each usable field. Reject unsupported input and ask only for missing evidence. |
| **W3.3.1–W3.3.5** · Policy | Adapt the [retriever](../loan-user-agentic-python-service/src/rag/retriever.py) and [citations](../loan-user-agentic-python-service/src/rag/citations.py) for scoped checks, rule selection, verification and conflict handling. | Choose the applicable edition and preserve table conditions. Missing, conflicting or historical evidence cannot produce an unsupported result. |
| **W3.4.1–W3.4.4** · Exceptions | Add deterministic checks, flag reconciliation, role referral and the structured review brief. | Reproduce the worked example. Block unsupported fields and explain exceptions with evidence. |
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
