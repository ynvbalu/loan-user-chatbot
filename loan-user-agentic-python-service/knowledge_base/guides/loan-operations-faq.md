# Loan operations FAQ

**Riverglass Financial Services** · Loan Operations · OPS-006 · v1.0 · Active

| Document control | Entry |
| --- | --- |
| Owner | Loan Operations |
| Approved by | Operations Governance Committee (simulated) |
| Effective | 2026-12-01 |
| Annual review due | 2027-12-01 |
| Distribution | Public training copy |
| Audience | Loan operations staff and support reviewers |

Use this desk reference to route an inquiry to the correct record, procedure or reviewer. It covers common questions during a shift handover.

Use disposable records only. The [Week 1 implementation guide](https://github.com/ynvbalu/loan-user-chatbot/blob/v1.0.0/README.md#the-five-custom-tools) describes the application. Riverglass roles, review steps and case records are fictional exercises.

## 01 What can the assistant do?

The demo can count users, check availability, count loans, change availability and reassign all loans between employees. It cannot send money or approve credit. Reassignment changes ownership of records. It does not disburse funds.

## 02 Does marking someone away move their work?

No. A separate transfer request is required. Check OOO-003 for employee availability and LOAN-POL-001 for handoff conditions. Use LOAN-API-002 for selected loans.

## 03 What can an employee name tell me?

A verified name helps resolve a follow-up. A name alone does not establish a role or personal approval limit. The loan count does not establish remaining capacity without a role and active workload. Use fictional examples only when practicing with AUTH-007 or LOAD-010.

## 04 Where can I verify a change?

Look at the Users page for availability and the Loans page for ownership. Refresh before deciding whether a previous request completed. AI Metrics shows request measurements. It does not prove a business change succeeded.

## 05 How do I separate a policy question from a live lookup?

First decide what would prove the answer. A document can explain a rule. The application can show current assignments. A request to change a record needs a separate, explicit instruction.

| Inquiry | Evidence to obtain | Where to stop |
| --- | --- | --- |
| Can Alex's portfolio move to Linda? | Read the chat eligibility rule, current employee records, source status and source loan count. | Report the conditions. A question about eligibility does not request a change. |
| Can Linda absorb 12 more active files? | Obtain the role, current active workload and proposed increase. | If the role is missing, request it. A username cannot establish capacity. |
| Can Linda approve this file? | Obtain amount, risk inputs and the assigned review role in the exercise. | The demo cannot verify personal lending authority or approve credit. |
| When should review begin? | Check file completeness, receipt date, loan type and recorded holds. | A first-review target cannot predict approval or funding. |

## 06 What if two records seem to disagree?

**The user is away but still owns loans.** Both facts can be correct. Check whether a separate transfer was requested and verify ownership before suggesting further steps.

**A colleague says the transfer worked, but the screen shows the original owner.** Refresh both portfolios and compare the IDs with the agreed scope. If the discrepancy remains, pause and assign a reviewer. Repeating the change could move additional loans acquired since the first request.

**An old document names another support desk.** Match the requested date to the effective period. For current coverage use the active edition of LOAN-POL-001. Retain the older edition for historical comparisons only.

**The request falls outside the available procedures.** Record which source is missing and who will locate it. Leave the inquiry open until a reviewer can verify the answer.

## 07 Handover example with a missing role

A coordinator asks whether Linda can take two loans while Alex is away. The exercise supplies 18 active files for Linda but omits her role. The operator can calculate 20 projected files. The operator cannot yet select a capacity limit.

The reviewer supplies the loan officer role for this exercise. The projected load now equals the officer limit. The coordinator still needs the actual source portfolio size. If Alex holds five loans, chat would cover all five and the resulting load would be 23. For two specified loans, the coordinator must follow the manual selection procedure. No ownership change follows from a capacity calculation.

## 08 Completed inquiry record

| Field | Training entry OP-19 |
| --- | --- |
| Question | Can the team cover two specified loans today? |
| Verified inputs | Two requested, five in source portfolio, receiving officer at 18 active files |
| Calculation | Selected scope reaches 20. Full portfolio reaches 23. |
| Routing | Refer the two selected IDs to the manual operator for validation. |
| State at close | Inquiry answered. No transfer requested or performed. |
| Reopen when | The requested scope, role or current workload changes. |

The shift reviewer checks that the response identifies the missing fact, records who supplied it in the exercise and separates the calculation from any later execution.

## 09 Related controls

| Reference | When to use it |
| --- | --- |
| [LOAD-010 §01](../policies/workload-capacity-v1.0.pdf) | Check the receiving role and workload limit. |
| [LOAN-API-002 §05](../guides/manual-transfer.md) | Validate a selected handoff. |
| [AUTH-007 §02](../policies/approval-matrix-v1.0.pdf) | Check for overrides before using an amount limit. |
| [DOC-012 §01](../policies/file-requirements-v1.0.pdf) | Identify file evidence before starting a review clock. |

## 10 Revision history

| Version | Effective | Change |
| --- | --- | --- |
| 1.0 | 2026-12-01 | Initial issue for the Week 1 application release. |

Loan Operations revisits this guide when available tools, application screens or workload rules change.
