# Manual loan transfer guide

**Riverglass / Loan Operations** · LOAN-API-002 · v1.0 · Effective 2026-12-01 · Active

Synthetic training guide for Loan User Chatbot v1.0.0. Use disposable records only.

## 01 Selected loans

Use the Spring Boot endpoint `POST /api/loans/transfer` for individual loans. Supply the source and destination usernames and a nonempty `loanIds` list. An empty or omitted list means all loans. Check the chosen scope before sending anything.

Chat always requests the full group. If only loan 42 should move, use the manual path after verifying ownership. This example does not imply that loan 42 exists.

## 02 Ownership checks

Both users must exist. Every selected ID must exist and belong to the source. If any selected loan fails validation, the transaction leaves all assignments unchanged. Read the current assignments again before correcting the selection.

## 03 Source availability

Spring checks source absence when `requireSourceOoo` is true. Chat always sets this flag. The manual API makes the flag optional. A missing flag cannot establish permission to bypass an organizational rule. Follow the applicable procedure before making a change.

## 04 Recovery

If the result is uncertain, review both owners before trying again. A matching idempotency key can recover a recorded result during the receipt window. A request without a key has no cross-request replay protection. See CHAT-004 for the chatbot recovery flow.
