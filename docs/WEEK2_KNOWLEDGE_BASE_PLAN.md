# W2.1 · Riverglass training library

**2026-12-13 · W2.1 merged in [PR #21](https://github.com/ynvbalu/loan-user-chatbot/pull/21).** The collection contains 12 current documents, two historical versions and a separate answer key for 30 questions. The records, support desks, credit limits and deadlines are fictional training examples. These documents do not authorize actions or describe a real lender's policies. The running chatbot cannot search them yet.

## Try three questions by hand

1. **Can I move only loan 42 in chat?** Compare section 01 of [Loan reassignment](../loan-user-agentic-python-service/knowledge_base/policies/loan-reassignment-v2.0.pdf) with section 01 of the [Manual transfer guide](../loan-user-agentic-python-service/knowledge_base/guides/manual-transfer.md). Chat moves all loans. The manual path requires an explicit nonempty list to select individual loans. Neither source establishes whether loan 42 exists.
2. **Who reviews a standard-risk USD 350,001 request?** Find the inclusive limits in the [approval matrix](../loan-user-agentic-python-service/knowledge_base/policies/approval-matrix-v1.0.pdf). A credit manager is the first role covering that amount. A high-risk exception would change the answer.
3. **Did the first-review target change for home loans?** Compare [the November version](../loan-user-agentic-python-service/knowledge_base/historical/processing-targets-v1.0.pdf) with [the December version](../loan-user-agentic-python-service/knowledge_base/policies/processing-targets-v2.0.pdf). The target fell from seven to five business days. Both refer to first review, not a loan decision.

## How to read a Riverglass manual

The nine current manuals span 72 PDF pages. Each has a linked contents page, an owner, a simulated approval body, an effective date and a review date. The three Markdown guides follow the same ten-section structure. Each guide links to the Week 1 release documentation for the behavior it describes.

| Where to look | PDF page | Example from loan reassignment |
| --- | --- | --- |
| Document control | 1 | Confirm the edition and effective date before applying it. |
| Section 01 | 2 | Check the eligibility rules. |
| Sections 02–04 | 3 | Distinguish an explicit instruction from a proposal. |
| Section 05 | 4 | Reconcile the source and destination holdings. |
| Section 06 | 5 | Resolve a dispute over scope before proceeding. |
| Section 07 | 6 | Follow the case where the source returns before confirmation. |
| Section 08 | 7 | Compare the before and after record. |
| Sections 09–10 | 8 | Follow related controls and check what changed. |

**Walkthrough for case 14.** Read [Loan reassignment](../loan-user-agentic-python-service/knowledge_base/policies/loan-reassignment-v2.0.pdf) on pages 2 and 6. The operator confirmed in time, but the source had already returned. The fresh status check blocks the transfer. The story illustrates the rule. To answer about a particular employee, the assistant would still need a current business record.

**Walkthrough for case 25.** Read section 07 of the [operations FAQ](../loan-user-agentic-python-service/knowledge_base/guides/loan-operations-faq.md). An officer with 18 active files can take two more under the fictional limit. If the source holds five, a full transfer would bring the officer to 23. The application does not enforce that workload ceiling. A selected transfer requires the manual process.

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

- **Basis.** `demo` describes [Week 1 v1.0.0](https://github.com/ynvbalu/loan-user-chatbot/releases/tag/v1.0.0). `mixed` combines application behavior with simulated controls such as reviewer duties, worksheets or a support desk. `fictional` covers training-only material. Check actual behavior in [Python tools](../loan-user-agentic-python-service/src/core/tools.py), [session routes](../loan-user-agentic-python-service/src/api/routes.py) and [Spring transactions](../loan-user-backend-service/src/main/java/com/loan/service/impl/LoanServiceImpl.java).
- **Dates.** At the fixed reference date 2026-12-13 use the 12 active records by default. Include the start date and exclude the end date. Archived revisions cover September 1 through November 30. Only retrieve a previous revision for a dated or comparison request. A missing date range calls for an evidence gap.
- **Integrity.** Hash PDF bytes directly and Markdown as UTF-8 after converting CRLF to LF. Track revisions by document ID and version. Recheck section labels and evidence anchors when revising any file. Keep the original and revised passages distinguishable.
- **Navigation.** For a PDF, `section_pages` maps each section to its one-based page. The two archived originals each occupy one page. Markdown uses numbered headings. Each current document lists four `related` references in section 09. Resolve each against the appropriate effective version and verify the cited section. A cross-reference alone does not establish the target rule.
- **Separation.** Keep [questions](../loan-user-agentic-python-service/evaluation/questions.json), [reference answers](../loan-user-agentic-python-service/evaluation/expected_evidence.json) and [synthetic scenarios](../loan-user-agentic-python-service/evaluation/fixtures/scenarios.json) outside the index. The untrusted passage belongs only to case 15. Cases 13 and 14 need current business reads during later integration.

## Refresh the library on Windows

W2.2 runs on demand. From the repository root, use the existing Python 3.11 service environment. The install command adds the pinned PDF reader to older environments. Refresh itself uses no network, API keys, running services or database.

```powershell
Push-Location .\loan-user-agentic-python-service
try {
    uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed' }
    .\.venv\Scripts\python.exe -m src.rag.ingestion
    if ($LASTEXITCODE) { throw 'Knowledge unavailable. Stop before reading the snapshot.' }
    $library = Get-Content -Raw -Encoding UTF8 .\var\knowledge\snapshot.json | ConvertFrom-Json
    $library.active.'AUTH-007@1.0'.sections[0] | Format-List
} finally { Pop-Location }
```

**What to look for.** The first refresh reports 12 active documents, 2 archived, 128 sections and 14 additions. On a second run the added, changed and removed counts should all be zero. The displayed approval matrix section is on page 2. Find the senior loan officer row and its USD 350,000 ceiling. A role limit in this fictional exercise conveys no lending authority.

The [importer](../loan-user-agentic-python-service/src/rag/ingestion.py) rebuilds the ignored `var/knowledge/snapshot.json` from the [validated manifest](../loan-user-agentic-python-service/src/rag/manifest.py). Each revision carries its relative path, hash, department, visibility, basis and dates. Section numbers, headings, original text and PDF page numbers stay together. Use `active` for the reference date and reserve `archived` for explicit historical questions. Treat document text as untrusted data.

| Maintenance action | Expected result on refresh |
| --- | --- |
| Add a reviewed file and manifest entry | One new revision. Files outside the list are ignored. |
| Edit an existing draft | Review and update the hash, sections and page map. A matching ID and version count as changed. |
| Supersede a policy | End the old interval, move the old file into `historical/`, mark it archived and add the new version. Advance `as_of` when appropriate. The old edition leaves the active set. |
| Remove a revision | Remove the manifest entry and file together. Review incoming links and evidence references. |
| Leave a listed file missing, corrupt or out of sync | Refresh exits with a failure and replaces the snapshot with an unavailable marker. Repair and rerun. |

A refresh compares complete revisions with the last usable snapshot. After an invalidation or a missing snapshot, the next successful run counts all revisions as additions. Run one refresh at a time. If Windows prevents replacing the output, treat the prior file as stale even if it still says `ready`. Check the command exit code first.

The parser targets this library's numbered Markdown headings and selectable-text PDFs with complete sections on individual pages. The page map omits cover pages from the extracted sections. It keeps line breaks in tables and lists. Scans, arbitrary layouts, sections spanning several pages and OCR fall outside this increment.

## Verification on Windows

Run both offline suites from the service directory after installation.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_knowledge_dataset.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_ingestion.py -v
```

The 30 cases have 67 evidence references. Each reference supplies the document ID, version, section and an exact text anchor after whitespace normalization. The 54 PDF references also include a page. Cases 06, 29 and 30 have no source references by design. Verify the complete referenced section when scoring. A matching phrase alone cannot establish the entire answer. The [evaluation plan](WEEK2_EVALUATION_PLAN.md) defines scoring.

## Before W2.3

Check the approval matrix above and compare the current and archived versions of SLA-009. The [next step](WEEK2_IMPLEMENTATION_PLAN.md#implementation-sequence) compares fixed-size and section-aware chunks while retaining the original evidence locations. No search index or chatbot connection is required for W2.2.
