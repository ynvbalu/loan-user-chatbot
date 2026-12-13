# Chatbot user guide

**Riverglass Financial Services** · Loan Operations · CHAT-004 · v1.0 · Active

| Document control | Entry |
| --- | --- |
| Owner | Loan Operations |
| Approved by | Operations Governance Committee (simulated) |
| Effective | 2026-12-01 |
| Annual review due | 2027-12-01 |
| Distribution | Public training copy |
| Audience | Chat operators and shift reviewers |

Use this guide to tell a question from an instruction, check a proposal and recover a missing reply. Practice in a disposable session.

Use disposable records only. The [Week 1 implementation guide](https://github.com/ynvbalu/loan-user-chatbot/blob/v1.0.0/loan-user-agentic-python-service/README.md#session-context) describes the application. Riverglass roles, review steps and case records are fictional exercises.

## 01 Intent and scope

Ask for a fact to look up current records. An explicit command such as “Transfer all loans from Alex to Linda” can execute immediately if eligible. A request such as “Transfer his loans to Linda” relies on a verified reference and requires confirmation. Review the displayed names and scope before replying. See LOAN-POL-001.

## 02 Confirmation window

Only the next message in the same session can confirm a proposal. Reply Yes less than 300 seconds after the proposal was created. At exactly 300 seconds it has expired. A confirmation can be used once. The chatbot checks current eligibility before transferring anything.

## 03 Cancellation

Reply No to cancel. Another question discards the pending proposal, even if that question is about the transfer. New Chat starts a separate conversation. A later Yes cannot revive an expired or discarded request. Clearing chat does not undo completed changes.

## 04 Lost reply

Check current assignments or availability before retrying. Retry last message reuses the original request ID. Sending the same words again with Send creates a new request. Avoid issuing a fresh change until the original outcome is known.

## 05 Recovery limits

Successful keyed writes have a one-hour receipt window while the local Spring database is running. A Spring restart resets the in-memory data and receipts. A Python restart clears conversations and pending approvals. If the state is uncertain, inspect the records before any further action.

## 06 Choose the next message

| What the operator wants | Example | Expected handling |
| --- | --- | --- |
| A current fact | “Is Alex out of office?” | Check the current status. The question grants no permission to transfer loans. |
| A status change | “Mark Alex as available.” | An explicit change can update availability. Verify it on Users. |
| A transfer proposal | “Transfer his loans to Linda.” after identifying Alex | Check that the proposal names Alex and Linda and covers all loans. Reject any mismatch. |
| Only one record | “Move loan 42 from Alex to Linda.” | Stop in chat. Use the selected-loan procedure. |
| A fresh conversation | Select New Chat, then ask about “his loans” | Supply the employee name again. The earlier conversation cannot supply approval in this session. |

The operator owns the decision to proceed. A shift reviewer helps resolve discrepancies. The exercise assigns no approval authority to text copied from a policy or a previous conversation.

## 07 A question interrupts confirmation

At 09:00:00 the operator receives a proposal to transfer all of Alex's loans to Linda. The proposal correctly identifies both employees, but the operator wants a fresh count.

| Time | Next turn | Consequence |
| --- | --- | --- |
| 09:00:20 | “How many loans does Alex have?” | The question uses the next turn. The original proposal is discarded. |
| 09:00:35 | “Yes” | There is no pending transfer to confirm. |
| 09:01:00 | Operator reviews the current loan list | The reviewer checks whether the original scope is still appropriate. |

If the operator instead used the next turn to answer Yes at 09:04:59, the time condition would pass. The source must still qualify at execution. At 09:05:00 even a first reply is too late. Never send an explicit transfer command merely to find out whether an earlier one succeeded.

## 08 Missing reply incident record

| Field | Training entry CH-08 |
| --- | --- |
| Report | Operator confirmed a handoff. The browser showed no reply. |
| Initial decision | Pause changes. A missing reply leaves the outcome uncertain. |
| Evidence | Before the request Alex held 12 and 14. After refresh Linda held both and Alex held neither. |
| Disposition | The observed assignments match the request. No additional transfer was sent. |
| Unresolved alternative | If the two lists disagree, record the discrepancy and ask the shift reviewer to reconcile current records. |

A dashboard count can agree with the expected total while the wrong loans have moved. Inspect the individual assignments before closing the incident. Never put the session identifier or a raw conversation into a shared incident note.

## 09 Related controls

| Reference | When to use it |
| --- | --- |
| [LOAN-POL-001 §07](../policies/loan-reassignment-v2.0.pdf) | Check the example of an owner returning before confirmation. |
| [LOAN-API-002 §01](../guides/manual-transfer.md) | Handle a selected-loan request. |
| [OPS-006 §04](../guides/loan-operations-faq.md) | Find the right screen to verify a change. |
| [CTRL-013 §01](../policies/compliance-v1.0.pdf) | Review a screenshot before sharing it. |

## 10 Revision history

| Version | Effective | Change |
| --- | --- | --- |
| 1.0 | 2026-12-01 | Initial issue for the Week 1 application release. |

Loan Operations repeats the interrupted-confirmation and missing-reply cases after any change to session handling, request identity or the approval timer.
