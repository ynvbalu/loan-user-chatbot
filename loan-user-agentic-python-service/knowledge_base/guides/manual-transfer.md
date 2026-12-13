# Manual loan transfer guide

**Riverglass Financial Services** · Loan Operations · LOAN-API-002 · v1.0 · Active

| Document control | Entry |
| --- | --- |
| Owner | Loan Operations |
| Approved by | Operations Governance Committee (simulated) |
| Effective | 2026-12-01 |
| Annual review due | 2027-12-01 |
| Distribution | Public training copy |
| Audience | Coverage coordinators and API operators |

Use this runbook when the coverage request names particular loans. The main risk is turning an incomplete selection into a full transfer.

Use disposable records only. The [Week 1 implementation guide](https://github.com/ynvbalu/loan-user-chatbot/blob/v1.0.0/loan-user-backend-service/README.md#transfer-behavior) describes the application. Riverglass roles, review steps and case records are fictional exercises.

## 01 Selected loans

Use the Spring Boot endpoint `POST /api/loans/transfer` for individual loans. Supply the source and destination usernames and a nonempty `loanIds` list. An empty or omitted list means all loans. Check the chosen scope before sending anything.

Chat always requests the full group. If only loan 42 should move, use the manual path after verifying ownership. This example does not imply that loan 42 exists.

## 02 Ownership checks

Both users must exist. Every selected ID must exist and belong to the source. If any selected loan fails validation, the transaction leaves all assignments unchanged. Read the current assignments again before correcting the selection.

## 03 Source availability

Spring checks source absence when `requireSourceOoo` is true. Chat always sets this flag. The manual API makes the flag optional. A missing flag cannot establish permission to bypass an organizational rule. Follow the applicable procedure before making a change.

## 04 Recovery

If the result is uncertain, review both owners before trying again. A matching idempotency key can recover a recorded result during the receipt window. A request without a key has no cross-request replay protection. See CHAT-004 for the chatbot recovery flow.

## 05 Preflight for a selected transfer

1. **Coordinator** — Read the request back to the requester. Capture the two usernames and the exact set of loan IDs. Stop if “all except” has no verified list of loans to move.
2. **Operator** — Read both current portfolios with `GET /api/loans/username/{username}`. Check that the employees differ. Reconcile every requested ID against the source. Check the absence record again if coverage depends on it.
3. **Reviewer** — Compare the count and the actual IDs against the request. An empty selection means stop. Never convert a failed lookup into an empty array.
4. **Operator** — Use one fresh UUID in the `Idempotency-Key` header for the agreed operation. Retain the same key for a matching recovery request. Keep keys out of shared notes.
5. **Reviewer** — After submission, read both portfolios again. Verify the exact IDs moved, the excluded IDs stayed with the source and the destination kept its prior loans. Record any discrepancy before closing.

The example below represents a single selected loan in a disposable dataset. Verify every field before use.

```json
{
  "fromUsername": "ALEX",
  "toUsername": "LINDA",
  "loanIds": [42],
  "requireSourceOoo": true
}
```

## 06 Response and exception handling

| Result | Meaning | Operator action |
| --- | --- | --- |
| HTTP 200, empty body | Spring completed the transfer or returned an earlier receipt. | Verify both portfolios. The response contains no inventory. |
| HTTP 404, selected loan missing | The requested selection could not be resolved. | Stop. Check the ID against the current list. Do not submit the remaining rows on their own. |
| HTTP 409, ownership conflict | A selected loan belongs to someone else. | Review the entire selection with the coordinator. |
| HTTP 409, key already used for a different operation | The new request differs from the recorded operation. | Compare the endpoint and request to the original. Investigate the original outcome before considering a new operation. |
| Connection lost | The outcome is unknown. | Reconcile first. Never schedule a second write on a timer. |

Reordering or repeating IDs does not change the selected set for receipt matching. Changing the selected set changes the request. Matching a receipt does not establish that a later transfer left the same owner in place.

## 07 A stale list stops the batch

At 10:05 the coordinator requests loans 42 and 43 from Alex for Linda. The current list shows 42 with Alex and 43 with a third employee. The operator stops during preflight. If the discrepancy arose after preflight, the backend ownership check would reject the entire selection. Loan 42 would remain with Alex.

At 10:12 the coordinator withdraws the original instruction and requests only loan 42. The reviewer confirms the narrower scope. The operator treats this as a new operation. Removing 43 silently would have changed the instruction.

## 08 Completed reconciliation record

| Field | Training entry MT-12 |
| --- | --- |
| Agreed scope | Loan 42 only, from Alex to Linda |
| Before | Alex holds 42 and 44. Linda holds 51. |
| Preconditions | Both users verified. Alex away. Reviewer checked the one-item list. |
| After | Alex holds 44. Linda holds 42 and 51. |
| Reconciliation | Source decreased by one. Destination increased by one. Both excluded loans retained their owners. |
| Disposition | Reviewer closed the corrected request. The earlier two-loan selection remains withdrawn. |

## 09 Related controls

| Reference | When to use it |
| --- | --- |
| [LOAN-POL-001 §01](../policies/loan-reassignment-v2.0.pdf) | Compare the all-loan chat path with this selection. |
| [CHAT-004 §05](../guides/chatbot-user-guide.md) | Check the receipt window before attempting recovery. |
| [OOO-003 §01](../policies/employee-availability-v1.0.pdf) | Confirm the source status for absence coverage. |
| [CTRL-013 §01](../policies/compliance-v1.0.pdf) | Choose safe data for the exercise. |

## 10 Revision history

| Version | Effective | Change |
| --- | --- | --- |
| 1.0 | 2026-12-01 | Initial issue for the Week 1 application release. |

Loan Operations repeats the stale-list exercise whenever the API changes its selection, conflict or receipt behavior.
