# W2.10.5.5 · Policy-aware loan reassignment

**Planned · 2026-12-16.** This is a design for local Windows testing with synthetic data. No implementation, package installation, provider calls or changes to transfer rules are authorized by this plan.

## What the user should see

“Alex is out of office. Who could take all of Alex’s loans under the current policy?”

Show the source check, the number of loans affected and a candidate comparison. Explain each exclusion or missing fact. Separate current Spring observations from cited policy rules. End with a clear statement that no loans moved.

For example, suppose the source has five active loans. An officer with 18 active loans and a verified limit of 20 would reach 23. Explain why the full transfer would exceed that limit even though two slots are available. Never propose a partial chat transfer. These are synthetic figures for a test, separate from the startup records.

## Data and policy checks

| Required fact | Current source | Decision before implementation |
| --- | --- | --- |
| Source identity, absence and ownership | Spring user and loan reads | Resolve a unique source. Stop if available or without loans. Distinguish a failed read from an empty result. |
| Candidate pool and status | Spring users and OOO status | Establish which users are officers eligible for coverage. Exclude the source and unavailable candidates. Never assume every user is an officer. |
| Role and applicable limit | Spring user responses lack a role. [LOAD-010 and OPS-006](WEEK2_KNOWLEDGE_BASE_PLAN.md) describe training rules. | Agree on a trusted role source. Consider a reviewed synthetic mapping keyed by stable user ID for local tests or a separately approved Spring contract change. Neither is assumed. |
| Current and incoming workload | Spring loans expose owner and status. The existing all-loans operation moves every owned loan. | Confirm which statuses count as active and check the whole transfer scope. Report total loans separately from active workload. Unknown status or unsupported scope blocks a recommendation. |
| Applicable rules and exceptions | Existing policy search with visibility, version and date filters | Define reviewed, typed constraints with document, edition and section references. Check them against retrieved evidence. Withhold advice if a necessary condition is missing, conflicting or stale. |

Only compare officers whose required facts are verified. If coverage of the candidate pool is incomplete, report the gap and avoid claiming a best choice. Spring does not currently enforce the training workload ceiling. The [financial reference library](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration) is for scoped Q&A. Exclude historical VA procedures and unrelated regulatory text from candidate ranking. If the applicable operational rule cannot be verified, withhold the recommendation.

## Workflow

Keep LangChain Classic `AgentExecutor` and the current business tools. A proposed read-only `recommend_loan_reassignment` tool runs one LangGraph `StateGraph` per request. “Can Alex transfer to Linda?” remains a named-pair eligibility lookup. “Who could cover Alex?” requests a comparison. An ambiguous source requires clarification.

```mermaid
flowchart TD
    Q[Identify source] --> S{Verified OOO with loans?}
    S -->|No or unknown| Stop[Explain or clarify]
    S -->|Yes| P[Retrieve current rules and exceptions]
    P --> V{Complete policy evidence?}
    V -->|No| Stop
    V -->|Yes| C[Read candidates and workloads]
    C --> E[Check each candidate in Python]
    E --> R{Sufficient facts and eligible candidates?}
    R -->|No| Stop
    R -->|Yes| Rank[Apply reviewed ordering and preserve ties]
    Rank --> Explain[Explain results and validate citations]
    Explain -->|Unsupported| Stop
    Explain -->|Verified| Advice[Return read-only comparison]
```

- **State.** Carry the source ID, effective date, loan counts by status, authorized evidence references, candidate facts, exclusions, ranking and outcome. Use typed inputs and outputs. Keep state in memory for this turn only, outside chat history, approval state and write receipts. No cross-session checkpoint or write tool belongs in the graph.
- **Decision.** Python computes projected active workload as current active loans plus incoming active loans. Apply every verified condition before ranking. Proposed ordering is greatest remaining capacity after transfer, subject to review against policy. Show equal candidates together. Without an agreed ordering, list eligible officers without selecting a winner.
- **Explanation.** The configured model may explain verified facts. It cannot supply missing roles, change the calculation or authorize a transfer. Validate names, numbers, conditions and references before display. Send only the minimum necessary facts. Exclude contact details, loan identifiers and raw model traffic from the comparison.
- **Reliability.** Prefer bounded read-only calls and group loans by owner. Reuse the selected search mode, deadline, token budget and replay protections. Stop on expiry, invalid state or insufficient evidence. No automatic retry loop or extra search per candidate.
- **Approval boundary.** A recommendation creates no pending transfer. A bare “yes” after advice cannot trigger a write. A future explicit request to prepare a transfer must use a separate, reviewed path with a single-use approval and fresh checks of ownership, availability, capacity and policy. If conditions change, stop. Leave existing direct commands and manual selected-loan transfers unchanged. Defer any new execution path until the required checks can be enforced at write time.

## Delivery sequence

Review each increment independently. Python paths are relative to `loan-user-agentic-python-service/`. New filenames and tool names are proposals.

| Step | Scope and likely files | Acceptance check |
| --- | --- | --- |
| W2.10.5.5A | Review Spring `UserDTO`, `LoanDTO`, `LoanServiceImpl`, the training guides and synthetic scenarios. | Record the trusted role source, active status mapping, candidate scope, limit boundaries and ranking rule. Identify any policy that the data cannot support. |
| W2.10.5.5B | Check LangGraph compatibility with `pyproject.toml`, `poetry.lock` and `requirements.txt`. Design `src/core/reassignment_graph.py` and typed state. | A default-off flag preserves existing startup and routing. Simulated nodes terminate on every branch within the turn deadline. |
| W2.10.5.5C | Connect existing Spring reads and `src/rag/retriever.py` through read-only adapters. | Verify filters, bounded call counts, missing records and failure handling. No write endpoint is reachable. |
| W2.10.5.5D | Put eligibility and ordering in `src/core/reassignment_rules.py`. | Unit tests cover exact and exceeded limits, missing roles, unavailable users, ties and no eligible candidates. |
| W2.10.5.5E | Prepare the explanation and verify references with `src/rag/citations.py` and `src/core/models.py`. | Reject unsupported claims and mismatched totals. Every recommended officer has verified facts and cited rules. |
| W2.10.5.5F | Register the tool in the read-only routing path, review `src/core/agent.py`, `src/core/policy_tool.py`, `src/api/routes.py`, React `ChatbotWidget.tsx` and `PolicySources.tsx`. | Compare candidates and exclusions with accessible citations. Preserve text clients, retries, session boundaries and existing confirmation behavior. No transfer button or automatic proposal. |
| W2.10.5.5G | Add Python regression tests and browser scenarios in `e2e/tests/chatbot.spec.ts`. | Run the [separate recommendation checks](WEEK2_EVALUATION_PLAN.md#reassignment-recommendation-checks) on Windows. Document failures, skipped checks and remaining data gaps. |

Return to the [Week 2 sequence](WEEK2_IMPLEMENTATION_PLAN.md#implementation-sequence) for evaluation and submission.
