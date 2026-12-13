# W2.1 · Riverglass training library

**2026-12-13 · Prepared for review.** The collection contains 12 current documents, two historical versions and a separate answer key for 30 questions. The records, support desks, credit limits and deadlines are fictional training examples. These documents do not authorize actions or describe a real lender's policies. The running chatbot cannot search them yet.

## Try three questions by hand

1. **Can I move only loan 42 in chat?** Compare section 01 of [Loan reassignment](../loan-user-agentic-python-service/knowledge_base/policies/loan-reassignment-v2.0.pdf) with section 01 of the [Manual transfer guide](../loan-user-agentic-python-service/knowledge_base/guides/manual-transfer.md). Chat moves all loans. The manual path requires an explicit nonempty list to select individual loans. Neither source establishes whether loan 42 exists.
2. **Who reviews a standard-risk USD 350,001 request?** Find the inclusive limits in the [approval matrix](../loan-user-agentic-python-service/knowledge_base/policies/approval-matrix-v1.0.pdf). A credit manager is the first role covering that amount. A high-risk exception would change the answer.
3. **Did the first-review target change for home loans?** Compare [the November version](../loan-user-agentic-python-service/knowledge_base/historical/processing-targets-v1.0.pdf) with [the December version](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf). The target fell from seven to five business days. Both refer to first review, not a loan decision.

## Current documents

| ID | Source | What it teaches |
| --- | --- | --- |
| LOAN-POL-001 | [Loan reassignment v2.0](../loan-user-agentic-python-service/knowledge_base/policies/loan-reassignment-v2.0.pdf) | Demo scope, eligibility, confirmation and the fictional Desk B |
| OOO-003 | [Out-of-office procedures](../loan-user-agentic-python-service/knowledge_base/policies/employee-availability-v1.0.pdf) | Fresh status checks and the distinction between absence and assignment |
| AUTH-007 | [Approval matrix](../loan-user-agentic-python-service/knowledge_base/policies/approval-matrix-v1.0.pdf) | Inclusive role limits and risk overrides |
| RISK-008 | [Risk classification](../loan-user-agentic-python-service/knowledge_base/policies/risk-classification-v1.0.pdf) | Fictional file flags and missing evidence |
| SLA-009 | [Processing targets v2.0](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf) | Business days, holds and missed review targets |
| LOAD-010 | [Workload limits](../loan-user-agentic-python-service/knowledge_base/policies/workload-capacity-v1.0.pdf) | Projected active workload by role |
| ESC-011 | [Escalation](../loan-user-agentic-python-service/knowledge_base/policies/escalation-v1.0.pdf) | Overlapping alerts and acknowledgment deadlines |
| DOC-012 | [File requirements](../loan-user-agentic-python-service/knowledge_base/policies/file-requirements-v1.0.pdf) | Required documents and the handoff to SLA timing |
| CTRL-013 | [Training controls](../loan-user-agentic-python-service/knowledge_base/policies/compliance-v1.0.pdf) | Synthetic examples and handling accidental disclosures |
| LOAN-API-002 | [Manual transfer guide](../loan-user-agentic-python-service/knowledge_base/guides/manual-transfer.md) | Selected loans, transactional checks and optional absence flag |
| CHAT-004 | [Chatbot user guide](../loan-user-agentic-python-service/knowledge_base/guides/chatbot-user-guide.md) | Expiry, cancellation, retries and receipt limits |
| OPS-006 | [Operations FAQ](../loan-user-agentic-python-service/knowledge_base/guides/loan-operations-faq.md) | Product boundaries and where to verify changes |

The guides consolidate the earlier six-guide proposal. Confirmation and recovery now share CHAT-004. The two history examples use actual version pairs in the training corpus. [LOAN-POL-001 v1.0](../loan-user-agentic-python-service/knowledge_base/historical/loan-reassignment-v1.0.pdf) names Desk A. Neither support desk is a real service.

## How to interpret the manifest

The [manifest](../loan-user-agentic-python-service/knowledge_base/manifest.json) lists every source relative to `knowledge_base/`. Use only its allowlisted paths. The project maintainer owns the dataset. Department names identify fictional business owners.

- **Basis.** `demo` describes [Week 1 v1.0.0](https://github.com/ynvbalu/loan-user-chatbot/releases/tag/v1.0.0). `mixed` combines the demo transfer rules with a fictional support desk. `fictional` covers training-only material. Check actual behavior in [Python tools](../loan-user-agentic-python-service/src/core/tools.py), [session routes](../loan-user-agentic-python-service/src/api/routes.py) and [Spring transactions](../loan-user-backend-service/src/main/java/com/loan/service/impl/LoanServiceImpl.java).
- **Dates.** At the fixed reference date 2026-12-13 use the 12 active records by default. Include the start date and exclude the end date. Archived revisions cover September 1 through November 30. Only retrieve a previous revision for a dated or comparison request. A missing date range calls for an evidence gap.
- **Integrity.** Hash PDF bytes directly and Markdown as UTF-8 after converting CRLF to LF. Track revisions by document ID and version. Recheck section labels and evidence anchors when revising any file. Keep the original and revised passages distinguishable.
- **Separation.** Keep [questions](../loan-user-agentic-python-service/evaluation/questions.json), [reference answers](../loan-user-agentic-python-service/evaluation/expected_evidence.json) and [synthetic scenarios](../loan-user-agentic-python-service/evaluation/fixtures/scenarios.json) outside the index. The untrusted passage belongs only to case 15. Cases 13 and 14 need current business reads during later integration.

## Verification on Windows

From the repository root, run the [offline dataset tests](../loan-user-agentic-python-service/tests/test_knowledge_dataset.py) in the existing Python service environment. The PDF extraction check skips when the optional reader is absent.

```powershell
.\loan-user-agentic-python-service\.venv\Scripts\python.exe -m unittest discover -s .\loan-user-agentic-python-service\tests -p test_knowledge_dataset.py -v
```

For all five checks, including passage verification, use an isolated environment. The first run may download the PDF reader.

```powershell
uv run --no-project --python 3.11 --with pypdf .\loan-user-agentic-python-service\tests\test_knowledge_dataset.py -v
```

Each answer references the document ID, version, section and an exact text anchor after whitespace normalization. Verify the complete referenced section when scoring. A matching phrase alone cannot establish the entire answer. The [evaluation plan](WEEK2_EVALUATION_PLAN.md) defines scoring.

## Before W2.2

Review the three examples above and verify that the fictional rules suit the intended exercise. Preserve the approved revision for comparisons. The next increment will read the manifest, extract Markdown and PDF text and report changes on refresh. No loader, embedding model, vector service or agent integration ships in W2.1.
