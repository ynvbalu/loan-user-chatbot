# Chatbot user guide

**Riverglass / Loan Operations** · CHAT-004 · v1.0 · Effective 2026-12-01 · Active

Synthetic training guide for Loan User Chatbot v1.0.0. Use disposable records only.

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
