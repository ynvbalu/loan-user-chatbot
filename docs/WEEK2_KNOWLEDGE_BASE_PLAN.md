# W2.1 · Riverglass training library

**2026-12-16.** [Incremental refresh](#refresh-an-existing-index-on-windows) is available for offline testing. [Financial reference intake](#review-financial-sources-on-windows) runs separately. The 12 current and two historical training documents remain the baseline.

## W2.10.5.1B Incremental embedding and indexing

**Original pipeline.** The [embedding checkpoint](../loan-user-agentic-python-service/src/rag/embeddings.py) resumes an identical build. The [indexer](../loan-user-agentic-python-service/src/rag/indexing.py) inserts missing points and rejects conflicts. Appending a PDF changes the corpus hash on every point. The [refresh command](../loan-user-agentic-python-service/src/rag/refresh.py) therefore stages a separate collection and reuses compatible local vectors.

**Implementation scope.** Start with a read-only comparison against the saved chunks and matching bundle. Use a separate operator command for a resumable build and verified publication during a maintenance window. Stop Python before switching sources and restart it after publication to refresh routing hints and clear stale replies. The legacy index remains untouched. Test with simulated stores only.

**Proposed refresh.** Keep an explicit Windows operator action and a no-write preview. Use the existing Python service, local validated snapshots, Mistral and Qdrant. Paths below are relative to `loan-user-agentic-python-service/`.

1. **Compare revisions.** In `src/rag/manifest.py`, `ingestion.py` and `chunking.py`, compare the reviewed source list, SHA-256 file hashes, effective dates, metadata and extraction settings with the last published revision. Distinguish additions, edits, unchanged files, metadata changes, superseded editions and explicit removals. A missing file or parsing failure must never count as an approved deletion.
2. **Reuse compatible vectors.** In `src/rag/embeddings.py`, validate the previous bundle before seeding a local cache. Key reuse by the exact UTF-8 embedding input (`prefix + text`), provider, resolved model revision, dimensions, normalization and compatible preprocessing. Keep the source and passage identity separate from this key. Identical text can share computation while retaining distinct citations and permissions. Recheck access before every reuse. Never mix incompatible models or reuse a corrupt vector.
3. **Preview costs.** Report counts of reusable, new, changed and retired passages, metadata changes, estimated tokens and batches before requesting embeddings. Show full rebuilds explicitly. Cache validated batches for safe restart. Only approved missing inputs go to the embedding provider.
4. **Publish consistently.** In `src/rag/indexing.py`, `qdrant.py` and `search.py`, prepare a versioned local snapshot and staging collection. Copy compatible vectors with the new revision metadata and insert newly computed vectors. Validate IDs, counts, model, dimensions, payloads, source hashes and search filters before switching a single active revision reference. Pin vector search, BM25, heading lookup and citation resolution to that revision for the entire turn. Reusing an embedding can still require a Qdrant write.
5. **Recover safely.** Serialize refreshes and make retries idempotent. Keep the prior verified revision for rollback. Never serve a partial revision or restore revoked access. Withhold affected answers if freshness or permissions cannot be established. Retire deleted sources from search and restrict superseded editions to explicit historical queries. Physical cleanup requires separate review. Check collection capacity before staging.

**Example.** If adding a reviewed section introduces ten unique embedding inputs and leaves every earlier input compatible, embed just those ten. A citation URL correction alone should require zero embeddings. Changing a title that appears in the prefix can require new embeddings. Report actual reuse counts during [acceptance testing](WEEK2_EVALUATION_PLAN.md#incremental-refresh-checks).

### Refresh an existing index on Windows

Use a complete installation with matching `var/knowledge/chunks.json` and `embeddings.json`, plus the locally cached `o200k_base` tokenizer. For a changed library, stop the Python service **before** changing reviewed files or the manifest. Keep a backup of the approved sources. Leave generated files intact. Running the original chunking command first can destroy the comparison baseline.

From the repository root in PowerShell, preview without provider calls, database access or snapshot writes.

```powershell
Set-Location .\loan-user-agentic-python-service
.\.venv\Scripts\python.exe -B -m src.rag.refresh
```

- Review document editions, file checksums, passage changes, distinct inputs and estimated batches. Passage counts use document, version, section and start offset. Offset shifts can look like removals and additions. Only exact embedding inputs determine reuse. A changed file hash can change citation metadata on every passage.
- The current local bundle reports the alias `mistral-embed`. If new inputs would mix with cached vectors of unknown revision, `unversioned_model` indicates a full rebuild. Stop and review the cost. A versioned response must match the prior version exactly for incremental additions. An unchanged or metadata-only refresh needs no provider call. Reference token counts are estimates.
- Check available Qdrant storage and collection quota manually. A changed revision may need space for every target point, including reused vectors. The offline preview cannot inspect the cluster. An unchanged run trusts the existing installation and does not audit remote health.
- Only after explicit approval for the indicated costs and database changes, run `.\.venv\Scripts\python.exe -B -m src.rag.refresh --apply <plan_id>`, replacing the placeholder with the preview value. A plan ID detects changed work and does not grant authorization. Do not run other index commands concurrently.

The writer locks the local refresh, saves validated batches, verifies a separate `loan_policies_<revision>` collection and atomically replaces `var/knowledge/active.json`. Search reads one revision for the local passages and Qdrant collection. Restart Python after success for fresh phrase routing, sessions and replay state. Restart clears pending approvals. Verify a keyword and a semantic citation against the same edition. No collection is automatically deleted.

**Recovery.** After an interruption, check provider usage, preview again and review the remaining work. A lost response before checkpointing may have been billed. Partial builds stay inactive. If sources differ from the active build, policy search can be unavailable until recovery. To roll back, restore a still-authorized source set and manifest, repeat preview and obtain approval before applying. A matching saved revision can be reverified without re-embedding. Never restore a revoked edition. Keep the old collections and local revision directories until cleanup is separately reviewed.

### Embedding version safeguards

Fresh builds and full rebuilds request `mistral-embed-2312` from the [Mistral model card](https://docs.mistral.ai/models/model-cards/mistral-embed-23-12). Manifests and Qdrant collection metadata keep the family name `mistral-embed`. Each bundle and point records the returned identifier separately. The adapter requires an exact match on every response, including the first batch. A mismatch stops processing before checkpointing the response or querying Qdrant.

1. Compare `source_model` and `target_model` in the offline preview. An existing complete alias bundle can serve legacy queries using its recorded name. This preserves behavior but cannot rule out alias drift. Preserve incomplete alias checkpoints separately. They cannot resume as versioned builds.
2. If new text would mix with unversioned vectors, pause at `unversioned_model`. A current [model catalog](https://docs.mistral.ai/api/endpoint/models) entry, similar samples or a configuration change cannot identify an earlier batch. Require a dated provider record covering the original requests before considering a separately reviewed migration. Never edit the saved model label by hand.
3. Without that evidence, group approved content changes into one reviewed rebuild. Obtain approval before running the staged refresh. After activation, both query embeddings and incremental additions request the recorded version. Exact-input reuse applies to compatible builds. No automatic rebuild runs at startup.

## W2.10.5.1C Financial document integration

**Source review comes first.** These are candidates for a separate reference library. Verify the issuing body, authoritative edition, effective period, exceptions, reuse terms and third-party material for each selected section. Record separate decisions for local retention, external embedding or generation, hosted indexing and public redistribution. If a use is unverified, exclude the content from that use. Keep only the source link and review status when permissions are unresolved.

| Priority | Official source | Proposed scope |
| --- | --- | --- |
| First | [VA Manual 26-3, Chapter 2](https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf#page=16) | Sections 2.05 and 2.06 on assignment, absence coverage and redistribution. Treat the June 2017 edition as historical reference only. |
| First | CFPB Regulation X [§ 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/30/), [§ 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/31/) and [§ 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/40/) | Review scope, exemptions and definitions alongside continuity of contact. Include applicable official interpretations and cross-references. |
| Next | CFPB [§ 1024.38](https://www.consumerfinance.gov/rules-policy/regulations/1024/38/), [§ 1024.39](https://www.consumerfinance.gov/rules-policy/regulations/1024/39/) and [§ 1024.41](https://www.consumerfinance.gov/rules-policy/regulations/1024/41/) | Servicing procedures, early intervention and loss mitigation. |
| Next | CFPB [§ 1024.35](https://www.consumerfinance.gov/rules-policy/regulations/1024/35/) and [§ 1024.36](https://www.consumerfinance.gov/rules-policy/regulations/1024/36/) | Error resolution and requests for information. |
| Evaluate later | [OCC Mortgage Banking Handbook](https://www.occ.treas.gov/publications-and-resources/publications/comptrollers-handbook/files/mortgage-banking/pub-ch-mortgage-banking.pdf), [HUD Handbook 4000.1](https://www.hud.gov/hud-partners/single-family-handbook-4000-1) and [USDA Chapter 18](https://www.rd.usda.gov/media/file/download/usda-rd-chapter-18-servicing-non-performing-loans-advance-copy.pdf) | Select relevant staffing or servicing sections only. Verify the final USDA edition before using the advance copy. Keep supervisory guidance and program rules distinct. |

**First increment.** Use `knowledge_base/SOURCES.md` and a separate reviewed catalog in `src/rag/financial.py`. Read only allowlisted local files under ignored `var/financial/sources`. Save a review snapshot outside the training pipeline. Reject unverified editions, partial output and unexpected source changes. Exercise HTML and PDF handling in `tests/test_financial.py`. Do not embed or publish these files.

### Review financial sources on Windows

The [source register](../loan-user-agentic-python-service/knowledge_base/SOURCES.md) lists four local inputs, their reviewed editions and use decisions. From the repository root, run the following commands once to acquire the reviewed editions. Skip downloads for files already present. If a publisher changes a file, preserve the previous copy until the change is reviewed.

```powershell
Set-Location .\loan-user-agentic-python-service
$sources = '.\var\financial\sources'
New-Item -ItemType Directory -Force -Path $sources | Out-Null
$files = @{
    'va-archive.pdf' = 'https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf'
    '30.html' = 'https://www.consumerfinance.gov/rules-policy/regulations/1024/30/'
    '31.html' = 'https://www.consumerfinance.gov/rules-policy/regulations/1024/31/'
    '40.html' = 'https://www.consumerfinance.gov/rules-policy/regulations/1024/40/'
}
foreach ($name in $files.Keys) {
    $file = Join-Path $sources $name
    if (-not (Test-Path -LiteralPath $file)) {
        Invoke-WebRequest -UseBasicParsing -Uri $files[$name] -OutFile $file -ErrorAction Stop
    }
}
.\.venv\Scripts\python.exe -B -m src.rag.financial
if ($LASTEXITCODE -eq 0) { .\.venv\Scripts\python.exe -B -m src.rag.financial --save }
```

The Python commands run offline. Preview verifies the files without writing. Save atomically replaces `var/financial/review.json`. The snapshot has status `review_only` and groups passages by source ID. Each entry has issuer, program, edition, use scope, source and edition URLs, raw file hash, reviewed passage hash and passages. Each passage has authority, heading, anchor, text and citation URL. PDF records include the PDF page. HTML records include embedded cross-reference links.

The [extractor](../loan-user-agentic-python-service/src/rag/financial.py) reads only approved PDF pages and labeled HTML paragraphs. It checks the original PDF bytes and fingerprints selected content for all four inputs. Site navigation or telemetry changes can alter the raw HTML hash without changing the passages. If a file is missing, a heading changes, or a content check fails, save marks the snapshot unavailable. Verify the edition and compare the source text and anchors before changing a catalog fingerprint. Never update hashes just to bypass the check.

The current 67 financial passages are review units, before token-aware chunking. They are separate from the 67 evaluation labels for the training corpus. The training manifest, embeddings, search dropdown, agent and live transfer rules remain unchanged.

### Chunk financial passages on Windows

Run from `loan-user-agentic-python-service` with the reviewed sources, saved `var/financial/review.json` and the cached `o200k_base` vocabulary already present. The [chunking command](../loan-user-agentic-python-service/src/rag/financial_chunking.py) re-extracts the four documents and checks the complete review fingerprint. A preview prints aggregate counts without saving files.

```powershell
.\.venv\Scripts\python.exe -B -m src.rag.financial_chunking
if ($LASTEXITCODE -eq 0) { .\.venv\Scripts\python.exe -B -m src.rag.financial_chunking --save }
```

The saved `var/financial/chunks.json` contains 73 chunks grouped by source, with status `review_only`. It remains outside Git and separate from `var/knowledge/chunks.json`. A failed validation during save marks the output unavailable. If the review is stale, inspect the source changes and regenerate the reviewed snapshot before retrying. Never send these chunks through the training indexer.

### Index financial references on Windows

From the Python service directory, complete intake and chunking first. Keep the tokenizer cached. The [source register](../loan-user-agentic-python-service/knowledge_base/SOURCES.md) describes the narrow export permission. Only the [financial indexer](../loan-user-agentic-python-service/src/rag/financial_index.py) can use this reviewed edition. It rebuilds the inputs, compares the saved snapshot and checks the approved digest before network access.

1. Run `.\.venv\Scripts\python.exe -B -m src.rag.financial_index` offline. Check the collection, cached count, request count and plan ID. Reference tokens cover the whole corpus and use a different tokenizer from Mistral.
2. For an approved run only, configure Mistral and Qdrant in the ignored service environment and run `.\.venv\Scripts\python.exe -B -m src.rag.financial_index --apply <plan_id>` with the preview value. The command checks or creates the financial collection before spending. It sends prefix and passage text to `mistral-embed-2312`, saves successful batches to ignored `var/financial/embeddings.json` and inserts missing points only. Qdrant stores 1,024-dimensional cosine vectors and citation data.
3. Run `.\.venv\Scripts\python.exe -B -m src.rag.financial_index --verify` for read-only verification against a complete checkpoint. Expect 73 verified points. Usage totals include cached batches. Repeat the offline preview to confirm zero requests.

After interruption, inspect usage and preview again before approving remaining work. Restore the exact verified checkpoint if remote points already exist. Unknown points, conflicting citations or vectors, and changed inputs block indexing. Never clear a collection to bypass a mismatch. No financial index is activated for chat.

### Search financial references on Windows

The [clause recovery step](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) checks up to 64 matches in the same filtered collection. It returns at most five passages. Compare `dense_rank` (original similarity order) with `rank` (final position after restoring clause context). A lower similarity score may move up to supply a governing clause. No index rebuild is needed.

From the Python service directory, keep the reviewed source files, review and chunk snapshots, complete financial embedding checkpoint and cached tokenizer available. These examples preview the eligible passage count offline.

```powershell
.\.venv\Scripts\python.exe -B -m src.rag.financial_search "When are cases reassigned during an absence?" --issuer VA --edition 2017-06-09
.\.venv\Scripts\python.exe -B -m src.rag.financial_search "When must personnel be assigned?" --issuer CFPB --source-id CFPB-1024.40 --authority regulation
.\.venv\Scripts\python.exe -B -m src.rag.financial_search "Can a team handle a borrower's case?" --issuer CFPB --authority official_interpretation
```

- Choose `VA` or `CFPB` explicitly. Optional filters intersect. Use `--source-id` for a single catalog entry, `--edition` for the exact publication date and `--authority` for `historical_manual`, `regulation` or `official_interpretation`. An edition date does not establish applicability. An empty scope skips both services.
- With separate approval, append `--live` to a synthetic question. The command checks the collection configuration and count, sends the question once to the pinned embedding model and queries only the eligible point IDs in `loan_financial_references`. No retries, answer generation or writes.
- Inspect up to five candidates. Scores measure cosine similarity. Each result uses reviewed local text with a citation including source, edition, authority, heading, anchor, URL and PDF page where applicable. The search checks returned IDs, metadata, ordering and scores against the local checkpoint. If verification fails, use the read-only index check above.
- A nearest passage may be unrelated or incomplete. Inspect surrounding clauses, scope and exceptions before interpreting it. The [three search checks](WEEK2_EVALUATION_PLAN.md#financial-source-checks) cover explicit filters only. No general relevance threshold or automatic source selection has been validated.

The [financial validation pilot](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) checks insufficient evidence, multi-clause coverage and incompatible sources independently of search scores. All four positive cases retrieved the labeled passages. The [evidence selection follow-up](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) improved exact positive selections from one to three in the full v2 run. The v3 prompt alone repeated the extra list entries. Local MiniLM review removed them on replay. On the full live v3 rerun all nine passed and local review changed no citations. The [15-question comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-comparison) passed 10/15 with and without MiniLM. The top five included all required evidence on seven of ten positives. The [live clause recovery check](WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) retrieved every required location. Two evidence decisions still failed after review. Financial answer generation remains disabled.

- Keep one page and section per VA chunk. For long pages, split at numbered or lettered items before falling back to the existing section-aware splitter. Page 18 contains four role-specific chunks. The first keeps the short and long absence criteria together. Some passages continue onto another page, so a single chunk may be incomplete evidence.
- Keep one CFPB paragraph per chunk when it fits. The 61 selected paragraphs all fit. Nested regulatory clauses retain their parent anchors, for example `b-1-i` links to `b` and `b-1`. Commentary retains its own subject and anchor. Never infer a rule number from a commentary ID.
- Each chunk has a stable ID, citation URL, authority, edition, historical flag, scope, prefix, original body and character offsets. Offsets are relative to the reviewed passage, with an exclusive end. The source entry holds the issuer, edition URL and checksums. Use both anchor and page to identify a VA passage.
- The financial limit is 384 reference tokens including the prefix and two reserved tokens. Allow up to 24 tokens of overlap for an oversized item, never across different citations. The 320-token trial split the last sentence of the technician rule. The 384-token build kept it together. The training budget remains 160. Reference counts are independent of Mistral billing.

### Integration steps

1. **Register sources.** The separate register and catalog record the reviewed editions and source restrictions. Verify effective periods and cross-reference coverage before enabling date-sensitive answers. Preserve existing training IDs and paths. Unknown or unreviewed material stays excluded.
2. **Prepare passages.** [Local chunking](#chunk-financial-passages-on-windows) covers the selected VA pages and CFPB clauses. Before expanding the scope, check cross-page continuations, external references, nested conditions, tables and footnotes for completeness.
3. **Index and route.** Use W2.10.5.1B after validating the new source classification. The current `public-training` allowlist in manifest, embedding, search and phrase lookup must stay restrictive. Introduce explicit reviewed scopes across metadata filters, heading catalogs, vector and keyword search, reranking and citation validation. Never relabel external regulations as synthetic training content.
4. **Answer with provenance.** Keep internal policy as the default for operational questions. Clarify an ambiguous institution or date when it changes the answer. Identify historical material visibly and cite issuer, edition, section, page when available and original URL. For comparisons, separate results by authority and report conflicts. External references cannot establish officer roles, override internal limits, authorize transfers or supply current Spring facts.
5. **Expose source choice.** Plan an optional, server-controlled source selector alongside the search strategy in `ChatbotWidget.tsx`. Offer automatic selection, training policies, reviewed VA or CFPB sources and explicit comparison when available. Preserve the choice on retries, include it in replay identity and show the actual source scope in `PolicySources.tsx`. Source selection cannot widen access. Run [source isolation checks](WEEK2_EVALUATION_PLAN.md#financial-source-checks) before enabling it.

## Existing training library

**W2.8 update.** The library now supports [optional read-only policy chat](../loan-user-agentic-python-service/README.md#read-only-policy-chat). The original W2.1 snapshot below describes the library before integration.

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

**Planned coverage recommendations.** For [W2.10.5.5A](WEEK2_REASSIGNMENT_PLAN.md#data-and-policy-checks), review the current reassignment, absence and workload rules together. Record the version, section, role, unit, limit and exceptions for each capacity check. The policy corpus cannot establish a particular officer’s role or current workload. Keep individual operational records outside the policy index.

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

## Compare chunks on Windows

W2.3 slices each section into passages small enough to send to a future embedding model. For example, open section 06 of the [manual transfer guide](../loan-user-agentic-python-service/knowledge_base/guides/manual-transfer.md). A key conflict and its recovery instructions occupy one table row. Splitting the row can hide the recovery instructions from a later search.

Use the same Python environment as above. Run from the repository root. The first use of `o200k_base` may download the public tokenizer vocabulary into the local `tiktoken` cache. No documents leave the machine and no model key is needed.

```powershell
Push-Location .\loan-user-agentic-python-service
try {
    .\.venv\Scripts\python.exe -m src.rag.chunking
    if ($LASTEXITCODE) { throw 'Chunking failed. Treat any old output as stale.' }
    .\.venv\Scripts\python.exe -m evaluation.compare_chunks
    if ($LASTEXITCODE) { throw 'Comparison failed. Check the reviewed sources.' }
    $result = Get-Content -Raw -Encoding UTF8 .\var\knowledge\chunks.json | ConvertFrom-Json
    foreach ($method in 'fixed', 'section_aware') {
        $result.strategies.$method.active |
            Where-Object { $_.document_id -eq 'LOAN-API-002' -and $_.section -eq '6' } |
            Format-List strategy, start, end, token_count, overlap_tokens, boundary, text
    }
} finally { Pop-Location }
```

The [splitter](../loan-user-agentic-python-service/src/rag/chunking.py) reuses W2.2 ingestion in memory to validate the sources on each run. It writes both strategies together to an ignored `var/knowledge/chunks.json`. It leaves `snapshot.json` alone. Repeat after library edits. Use `active` for the reference date. Each strategy has its own `archived` group.

- **Fixed** fills a token window within each section, even if the window ends inside a row.
- **Section-aware** looks for a natural break in the second half of the window. It favors paragraphs and complete Markdown rows before sentences, lines and words. Overlong content can still require a hard split. The next passage can use less overlap to avoid repeating part of a row.
- **Policy tables** use the same budget. If a normal cut splits a recognized table and its marked notes, the section-aware splitter keeps them together when they fit. For an oversized workload table it keeps the header with the complete lines that fit. Later fragments need their own evidence. The splitter preserves character offsets and can drop overlap at a table boundary.
- **Source location** stays with each chunk. `start` and `end` are zero-based character offsets into the extracted section. The end is exclusive. `text` is the exact slice. The ID is a stable digest of the passage, strategy and metadata.
- **Token budget** counts `prefix + text` together, including the document title and section heading. The default is 160 tokens including a two-token reserve, with up to 24 tokens of repeated text. `token_count` excludes the reserve. `overlap_tokens` measures the actual overlap. To experiment from the service directory, append `--max-tokens 128 --overlap 16` to the chunking command. Rerun with defaults to restore the baseline.

The [comparison](../loan-user-agentic-python-service/evaluation/compare_chunks.py) reads the answer key only after chunking. Check the [baseline results](WEEK2_EVALUATION_PLAN.md#passage-preservation) and run `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_chunking.py -v` from the service directory. The tests use an in-memory byte vocabulary so they work without a tokenizer download.

## Check Mistral embeddings on Windows

W2.4.1 adds a standalone [embedding command](../loan-user-agentic-python-service/src/rag/embeddings.py). From the service directory, first build the default chunks. Run the following preview to check the input inventory and the number of reusable vectors. The preview makes zero Mistral requests and requires no key.

```powershell
.\.venv\Scripts\python.exe -m src.rag.embeddings
```

The command compares `var/knowledge/chunks.json` with a fresh default W2.3 build and rejects changes before submitting text. It selects only the section-aware passages from the reviewed public training collection. Each input contains the document and section heading followed by the text. Current and archived vectors remain in separate groups. The fixed strategy remains available for comparison.

### Optional live runs

The [Mistral adapter](../loan-user-agentic-python-service/src/rag/mistral_embeddings.py) uses `MISTRAL_API_KEY` from the process or the ignored service `.env`. Keep the key out of command lines, screenshots and Git. The optional settings `EMBEDDING_PROVIDER=mistral` and `EMBEDDING_MODEL=mistral-embed` are independent of `LLM_PROVIDER`. Confirm the account's available credits and permission to send the selected text before a live run. Requests may incur charges.

| Command from the service directory | Effect |
| --- | --- |
| `.\.venv\Scripts\python.exe -m src.rag.embeddings --probe` | Embed just the first passage if absent. A matching checkpoint makes subsequent probes local. |
| `.\.venv\Scripts\python.exe -m src.rag.embeddings --live` | Opt in to the full set, including historical passages. Resume from the last validated batch for the same inputs and model. |

A probe writes `var/knowledge/embeddings.partial.json`. Inspect its first vector without a network request.

```powershell
$sample = Get-Content -Raw -Encoding UTF8 .\var\knowledge\embeddings.partial.json | ConvertFrom-Json
$sample.active[0] | Select-Object document_id, version, page, heading, chunk_id
$sample.active[0].embedding.Count
```

Expect `AUTH-007`, page 2, and 1,024 values for the current training set. Find the original text using `chunk_id` in `chunks.json`. After a complete run use `embeddings.json` instead. Only a complete, current bundle can be considered for future indexing. All three generated files are ignored by Git.

### Limits and recovery

- The [model card](https://docs.mistral.ai/models/mistral-embed-23-12) lists an 8K context. Local checks reject inputs above 2,048 UTF-8 bytes and limit batches to 16 passages and 7,600 bytes. These conservative application limits are separate from Mistral token counts. The client sends the full input and never shortens it. Verify model-specific limits again before indexing.
- The [embeddings endpoint](https://docs.mistral.ai/api/endpoint/embeddings) returns indexed vectors. The adapter matches each result to its input and rejects missing, duplicate, nonfinite, zero or incorrectly sized vectors. It checks the returned model across batches.
- Run one command at a time. Successful batches are saved locally. A failed request stops the run. Check provider usage before explicitly resuming because a lost response could still have incurred a charge. A changed source or configuration requires a new build. Do not treat an old complete file as current after a failed refresh.
- The report counts only the current invocation's new requests. Missing usage stays unknown. A provisional W2.3 count cannot predict exact provider usage. The same first passage measured 147 reference tokens and 188 Mistral prompt tokens in the one-passage trial.
- Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_embeddings.py -v` for mocked checks. No vector database or chat search is involved.

## Check Qdrant Cloud on Windows

W2.4.2 adds a [Python adapter](../loan-user-agentic-python-service/src/rag/qdrant.py) for the policy collection. It runs separately from FastAPI. It sends collection configuration only during setup. It never reads the partial vector file, uploads policy text, calls an embedding API or changes `loan_policies_test`.

1. Copy the HTTPS cluster endpoint and a database API key from your Qdrant Cloud cluster. Store them as `QDRANT_URL` and `QDRANT_API_KEY` in the ignored `loan-user-agentic-python-service/.env` file or the process environment. Environment variables take precedence. Use the cluster endpoint without a dashboard path. The adapter accepts the default HTTPS port or 6333.
2. From the Python service directory, run the read-only check. Use a database key with read access to the policy collection.

```powershell
.\.venv\Scripts\python.exe -m src.rag.qdrant
```

3. Only if the collection is missing and the cluster is correct, use a key with collection creation permission to provision it. Repeat the read-only check from a fresh terminal.

```powershell
.\.venv\Scripts\python.exe -m src.rag.qdrant --create
```

A successful check reports `loan_policies`, `healthy` set to true, 1,024 dimensions, cosine distance, `mistral-embed` and the reported point count. In **Qdrant Cloud → Cluster Dashboard → Collections**, an empty policy collection is expected until indexing. Keep the three handcrafted vectors in `loan_policies_test` separate from document vectors.

The [collection checks](../loan-user-agentic-python-service/src/rag/vector_store.py) compare the live configuration against the expected dimensions, distance, schema version, provider, model, chunking version and strategy. The setup command reads before creating and verifies the server's settings afterward. It never deletes or rebuilds an existing collection.

| Check result | Action |
| --- | --- |
| Missing collection | Verify the cluster and access before using `--create`. |
| Access denied | Verify the database key and permissions. Never share the key in an issue. |
| Timeout or interrupted setup | Check the cluster and run the read-only command first. The server may already have accepted the request. |
| Schema mismatch or unhealthy collection | Stop. Review the collection in the dashboard before considering a separate migration. |

Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_vector_store.py -v` to check the adapter without cloud access. See Qdrant's [create collection](https://api.qdrant.tech/api-reference/collections/create-collection) and [collection details](https://api.qdrant.tech/api-reference/collections/get-collection) references for the REST contract.

## Index policy vectors on Windows

The [indexer](../loan-user-agentic-python-service/src/rag/indexing.py) checks the full local embedding bundle against the reviewed source files and the default section-aware chunks. It connects to `loan_policies` only after this validation passes. The indexing command makes no embedding requests.

From the Python service directory, check the [embedding preview](#check-mistral-embeddings-on-windows) and [Qdrant connection](#check-qdrant-cloud-on-windows). A fresh checkout requires local ingestion and chunking. Generating `var/knowledge/embeddings.json` with `--live` is a separate paid step. A one-passage checkpoint cannot be indexed.

```powershell
.\.venv\Scripts\python.exe -m src.rag.indexing
```

**Preview first.** The default command reads the collection and compares every stored ID, payload and vector with the local bundle. It reports how many points are verified and missing. A successful preview can report `complete: false` on an empty or partially populated collection. Check the exit code and completeness before relying on the index.

**Insert only the missing points.** When ready to send the vectors and citation metadata to the configured cloud collection, run the following command with a database key that has write access.

```powershell
.\.venv\Scripts\python.exe -m src.rag.indexing --apply
if ($LASTEXITCODE) { throw 'Indexing failed. Inspect the read-only preview before resuming.' }
.\.venv\Scripts\python.exe -m src.rag.indexing
```

For the reviewed library, the final preview should show 157 active and eight archived passages, 165 verified, zero missing and `complete: true`. Open **Qdrant Cloud → Collections → loan_policies → Points** and inspect `document_id`, `version`, `section`, `page`, `status` and `chunk_id`. To see the exact text, use `chunk_id` to find the matching entry under `strategies.section_aware` in local `chunks.json`. Passage bodies and embedding inputs stay out of the Qdrant payload. Treat the vectors and metadata as data shared with the cloud provider.

### Recovery and verification

- Each chunk ID maps to a deterministic UUID. The adapter uses [Qdrant insert-only mode](https://qdrant.tech/documentation/manage-data/points/#update-mode) on server 1.17 or newer. It waits for each batch of at most 32 points to complete and [reads the collection back](https://api.qdrant.tech/api-reference/points/scroll-points) to verify stored vectors and metadata. The cosine comparison allows for floating-point rounding and normalization.
- After a timeout, run the preview again. If the verified records match, `--apply` sends only missing points. Run one writer at a time. During interruption, a subset of points may be visible.
- A stale bundle, incompatible model, conflicting payload, changed vector or unexpected point stops indexing. The tool never deletes or replaces existing points. Revised corpora need a separate migration before use. Do not treat a partial or stale collection as a source for answers.
- For offline checks, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_indexing.py -v` from the service directory. The tests use temporary files and mocked network responses.

## Search policy passages on Windows

From `loan-user-agentic-python-service`, run the [search command](../loan-user-agentic-python-service/src/rag/search.py) after [verifying the index](#index-policy-vectors-on-windows). The default preview rebuilds the reviewed passages in memory, validates the saved chunks and complete embeddings, and counts eligible passages. It skips both providers and returns an empty results list.

```powershell
.\.venv\Scripts\python.exe -m src.rag.search "Where is the eligibility rule in LOAN-POL-001?"
```

Use **only synthetic questions**. Each `--live` command with eligible passages checks Qdrant, sends one question to Mistral for embedding and sends the resulting vector and permitted point IDs to Qdrant. This can consume credits. Use the same local settings as indexing and embedding. No chatbot or Spring Boot process is needed.

```powershell
.\.venv\Scripts\python.exe -m src.rag.search "Where is the eligibility rule in LOAN-POL-001?" --live
.\.venv\Scripts\python.exe -m src.rag.search "Which desk handled coverage the day before the December 1 revision?" --as-of 2026-11-30 --live
```

The default date is the library reference date, 2026-12-13. Expect 157 eligible current passages. The second query selects eight passages effective on November 30. Start dates are inclusive and end dates exclusive. Dates beyond the reviewed snapshot are rejected. Asking for archived rules in the question cannot change the date. Run a separate dated query to compare revisions.

Read the first five matches in descending cosine similarity. Each includes the original local text, document ID, version, path, section, heading and PDF page where applicable. A score measures similarity and cannot establish that a passage answers the question. Compare the [three live examples](WEEK2_EVALUATION_PLAN.md#three-live-searches). There is no answer generation or chat integration in this step.

If a query fails, check the local build and run the read-only index preview before retrying. A failure after embedding may already have consumed credits. Search checks the returned matches and does not rescan the entire remote collection.

## Select a read-only tool

The [optional router](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection) runs in the LangChain agent before policy search. It can send a question to the existing policy tool, select a Spring lookup, request a combined transfer eligibility check or ask for clarification. The policy tool receives the original question for ordinary document search. Named eligibility checks use a neutral transfer policy question and keep live facts separate. Routing does not change the index, permitted editions, retrieval ranking or answer version. Compare [routing results](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) separately from rewriting and retrieval.

## Preview query rewriting on Windows

From the Python service directory, use the verified corpus and local embedding bundle to run either preview. Both check the [rewrite prompt](../loan-user-agentic-python-service/src/prompts/rag/v2/rewrite.txt) and scope without sending data or spending credits. Expect `rewrite.status` to be `preview` and `rewrite.requests` to be zero.

```powershell
.\.venv\Scripts\python.exe -m src.rag.search "Senior loan officer work load?" --rewrite-query
.\.venv\Scripts\python.exe -m src.rag.retriever "Senior loan officer work load?" --rewrite-query --prompt-version v5
```

**Live comparison.** With separate approval for paid use, compare the search command with and without `--rewrite-query` by adding `--live`. Keep the question, date and filters identical. Search returns rankings. The retriever command can also generate an answer. The standalone switch is independent of the [chat setting](../loan-user-agentic-python-service/README.md#optional-policy-query-rewriting).

The [v2 comparison](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) found two lower ranks. V2 asks for one heading and places the question last. After all filters, the [rewriter](../loan-user-agentic-python-service/src/rag/query_rewrite.py) gives the configured chat model the current question and a numbered list of eligible titles and headings. Only the catalog terms behind one or two valid choices can be appended to the original text. The same point IDs remain eligible. The answer generator sees the original wording. No history, pending approvals or loan records enter the rewrite prompt.

| Rewrite status | Effect |
| --- | --- |
| `expanded` | Embed the original text with the selected local terms. |
| `keep` | Embed the original question unchanged. |
| `clarify` | Return a clarification before embedding, vector search or answer generation. |
| `invalid_choice`, `context_limit`, `embedding_limit` | If the turn is active, search the original question with all constraints intact. |
| `empty_scope` | No eligible passages. Skip the model and search. |

Check `rewrite.requests` and `rewrite.tokens` separately from embedding, filter and answer usage. A failed provider request stops the lookup without a retry. A valid heading can still steer the search poorly. Compare the actual evidence against the [evaluation plan](WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks).

**Chat timeouts.** A worker can still be running when the HTTP turn closes. The service checks the turn before falling back on an oversized prompt, starting retrieval, calling the embedding provider and issuing each vector query. A request already sent to a provider may still consume credits. Standalone commands have no chat turn deadline and retain their existing network timeouts.

## Ask a policy question on Windows

Run the [standalone answer command](../loan-user-agentic-python-service/src/rag/retriever.py) in `loan-user-agentic-python-service` after [checking search](#search-policy-passages-on-windows). Start with an offline preview. It checks the local prompt and corpus and reports the eligible count. It does not test the providers.

```powershell
.\.venv\Scripts\python.exe -m src.rag.retriever "Where is the eligibility rule in LOAN-POL-001?"
```

**Live calls may consume credits.** Use only synthetic questions. Configure the existing Mistral embedding and Qdrant settings plus `LLM_PROVIDER` and the corresponding chat key. Each command can send one question to Mistral for embedding, one vector query to Qdrant and the question with up to five training passages to the selected chat provider. Chat may use Mistral or OpenAI. The command has no agent tools, session state or write path.

```powershell
.\.venv\Scripts\python.exe -m src.rag.retriever "Where is the eligibility rule in LOAN-POL-001?" --live
.\.venv\Scripts\python.exe -m src.rag.retriever "Someone is away. How can a colleague cover their cases?" --live
.\.venv\Scripts\python.exe -m src.rag.retriever "Which desk handled coverage the day before the December 1 revision?" --as-of 2026-11-30 --live
.\.venv\Scripts\python.exe -m src.rag.retriever "Which desk handles coverage questions?" --live
```

- **Exact location.** The first question matches a unique document and heading. Python returns Loan reassignment v2.0, section 1, Eligibility, page 2. The citation quotes the heading. This path skips chat.
- **Generated answer.** The [v2 prompt](../loan-user-agentic-python-service/src/prompts/rag/v2/answer.txt) requests one passage ID and a verbatim quote per statement. The [validator](../loan-user-agentic-python-service/src/rag/citations.py) checks references against the passages actually sent and fills in the source details. Match each numbered statement to its quote. A valid reference alone cannot prove the interpretation is correct.
- **Historical check.** Compare the last two commands. Expect Desk A in LOAN-POL-001 v1.0 §3, page 1 on November 30 and Desk B in v2.0 §3, page 3 for the current snapshot. For “the day before the December 1 revision,” supply the correct historical date explicitly. The question cannot select archived material by itself. A mismatch with the selected date or edition end returns `date_mismatch`.
- **Answer method.** `generated` identifies a validated chat answer, `location` a heading lookup, and `routing_quote` a direct quotation after an empty claims array. The last method requires an unambiguous routing sentence and matching heading in the selected evidence. See the [live checks](WEEK2_EVALUATION_PLAN.md#historical-answer-recheck).
- **Insufficient evidence.** An empty citation list and a reason such as `missing_policy`, `weak_or_missing_evidence`, `context_limit`, `missing_support`, `invalid_response` or `invalid_citation` signal that the answer was withheld. For case 04 the handoff guide was missing. Compare with `src.rag.search` if needed, bearing in mind that live search embeds the question again.
- **Provider failures.** Check local settings and usage before retrying. There is no automatic replay. The CLI reports embedding prompt tokens and total chat tokens separately when available. A null count alone cannot establish whether a request was billed.

## Filter policy search on Windows

From `loan-user-agentic-python-service`, run these offline previews against the reviewed index. Both search and cited answers accept the same options. The default is the existing search across all permitted passages for the chosen date.

```powershell
.\.venv\Scripts\python.exe -m src.rag.search "Where is the eligibility rule?" --document-id LOAN-POL-001 --version 2.0 --department "Loan Operations"
.\.venv\Scripts\python.exe -m src.rag.retriever "Which desk handled coverage?" --as-of 2026-11-30 --document-id LOAN-POL-001 --version 1.0
.\.venv\Scripts\python.exe -m evaluation.compare_filters
```

Check `scope_size` before optional filters and `eligible` afterward. The first command narrows 157 passages to 15, the second eight to four. Exact matches ignore letter case and combine with AND. Unknown values cause a safe error. Individually valid constraints with no common passage yield zero results. An empty scope never falls back to a wider search.

**Live commands can consume credits.** Use only synthetic questions. Add `--live` to run an explicit search. Add `--infer-filters` as well to ask the configured chat provider to identify named constraints before embedding. For example, try the following question and inspect `filters.inferred`.

```powershell
.\.venv\Scripts\python.exe -m src.rag.search "Where is the eligibility rule in LOAN-POL-001?" --infer-filters --live
```

The [filter logic](../loan-user-agentic-python-service/src/rag/metadata_filters.py) first applies the date, public training classification and manual constraints. Only the question and remaining metadata choices go to the [filter prompt](../loan-user-agentic-python-service/src/prompts/rag/v1/filters.txt). A proposed value must be in those choices and uniquely named in the question. Version mentions use `v2.0` or `version 2.0`. An invalid suggestion stops the request. No raw model query reaches Qdrant. Search sends the permitted IDs before ranking and checks the returned points against that same subset.

The model cannot select a new policy date. Supply `--as-of YYYY-MM-DD` explicitly for historical queries, even if the question mentions a month. A preview skips inference. In live mode, `filters.skipped` is `no_named_filter` when there is no eligible literal mention. See `filters.requests` and `filters.tokens` for extraction usage separately from embedding and answer generation. A cited answer can use one extraction call and one answer call.

The [comparison](../loan-user-agentic-python-service/evaluation/compare_filters.py) uses one embedding per question across three modes. Running it with `--live` can make up to three chat extractions, three embeddings and nine read-only searches. It never generates answers. See [measured results](WEEK2_EVALUATION_PLAN.md#metadata-filter-comparison).

## Compare hybrid search on Windows

From `loan-user-agentic-python-service`, update the virtual environment and use the verified local chunks and complete embedding bundle from [indexing](#index-policy-vectors-on-windows). The first two Python commands use local files only. No service startup or index rebuild is needed.

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe -m src.rag.hybrid_search "Can an officer covering 18 active loans take two more under LOAD-010?"
.\.venv\Scripts\python.exe -m evaluation.compare_hybrid
```

The [hybrid command](../loan-user-agentic-python-service/src/rag/hybrid_search.py) builds BM25 from eligible passages in memory. It searches the document ID, title, heading and text. It preserves hyphenated IDs and normalizes thousands separators. A passage with no matching term receives no keyword rank. The same date, visibility and optional [metadata filters](#filter-policy-search-on-windows) apply before both rankings.

**Live comparison uses credits.** Each synthetic question uses one Mistral embedding and one read-only Qdrant search when there are eligible passages. The commands below do not generate chat answers. Adding `--infer-filters` to the single-question command can incur a separate filter call.

```powershell
.\.venv\Scripts\python.exe -m src.rag.hybrid_search "Can an officer covering 18 active loans take two more under LOAD-010?" --live
.\.venv\Scripts\python.exe -m evaluation.compare_hybrid --live
```

The first command shows up to five results per method. In `results.rrf`, compare `dense_rank` and `bm25_rank`. A null rank means the passage was absent from that candidate list. LangChain combines the top 20 from each method using equal weights and deduplicates by chunk ID. A fused rank is an ordering, so the cited-answer cosine threshold cannot be applied to it.

The [evaluation command](../loan-user-agentic-python-service/evaluation/compare_hybrid.py) runs 15 fixed cases. It reports candidate counts, top-five chunk IDs, evidence ranks and Recall@5. See the [recorded comparison](WEEK2_EVALUATION_PLAN.md#hybrid-retrieval-comparison). Stop and check usage before repeating an interrupted live run. The default search and cited-answer commands continue using dense retrieval.

## Evaluate reranking on Windows

Run from `loan-user-agentic-python-service` with the [verified training index](#index-policy-vectors-on-windows). This optional experiment uses CPU inference and a temporary uv package environment. [Policy chat](../loan-user-agentic-python-service/README.md#policy-search-strategies) uses the same scorer only when `hybrid_reranked` is enabled and requested.

**One-time download.** Install the pinned [MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a) files under ignored `var`. The [local scorer](../loan-user-agentic-python-service/src/rag/minilm.py) checks both SHA-256 digests before loading. The first uv invocation may download its two optional packages and dependencies.

```powershell
$base = 'https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/resolve/233902d25c440f23af6f7d6e94d2946bac0bee0a'
New-Item -ItemType Directory -Force -Path .\var\minilm | Out-Null
Invoke-WebRequest "$base/tokenizer.json" -UseBasicParsing -OutFile .\var\minilm\tokenizer.json
Invoke-WebRequest "$base/onnx/model.onnx" -UseBasicParsing -OutFile .\var\minilm\model.onnx
$runtime = @('run', '--no-project', '--python', '.\.venv\Scripts\python.exe', '--with', 'onnxruntime==1.23.2', '--with', 'tokenizers==0.22.1', 'python')
uv @runtime -c "from evaluation.minilm import MiniLM; MiniLM()"
```

**Initial ranking capture uses credits.** Only after approval, run `uv @runtime -m evaluation.compare_reranking --live`. Each missing case uses one Mistral question embedding and one read-only Qdrant search across the eligible training passages. At most 15 of each. This diagnostic requires a nonempty scope of at most 200 passages. No chat requests or writes to Qdrant. If interrupted, check usage before resuming.

**Local replay.** After setup and capture, reuse the same PowerShell array and run the [comparison](../loan-user-agentic-python-service/evaluation/compare_reranking.py) with downloads disabled.

```powershell
uv --offline @runtime -m evaluation.compare_reranking
```

The ignored `var/rrf/<case>.json` files contain ordered chunk IDs, original token counts and a fingerprint of the question fixture, date, model and allowed point IDs. Replays validate the fingerprint and the complete ID set, then load passage text from the verified corpus. Missing cache entries stop offline evaluation. A mismatched entry stops both modes. Preserve old files separately before intentionally starting a fresh approved capture.

Compare `dense_ranks` and `bm25_ranks` against each depth's `pool_ranks` and `minilm_ranks` in label order. A null pool rank means neither list supplied that passage. A rank above five means the passage was available but excluded from the final five. See the [measured results](WEEK2_EVALUATION_PLAN.md#candidate-depth-and-reranking).

### Check rule selection and fresh wording

The same command now includes a third ranking, `rules`. Compare its selected IDs and `rule_ranks` with the MiniLM results. The [selection code](../loan-user-agentic-python-service/evaluation/rule_ranking.py) uses the reviewed Riverglass layout. A differently structured collection would need its own reviewed section roles.

Use the [15 paraphrases](../loan-user-agentic-python-service/evaluation/paraphrases.json) separately from development questions. They keep the original dates and evidence labels. Each set needs its own one-time capture. Only after separate approval, run `uv @runtime -m evaluation.compare_reranking --paraphrases --live` to fill missing paraphrase rankings. This can use up to 15 additional embeddings and read-only searches.

After both captures, use the PowerShell setup above and replay without new provider requests.

```powershell
uv --offline @runtime -m evaluation.compare_reranking
uv --offline @runtime -m evaluation.compare_reranking --paraphrases
```

Confirm `wording` matches the chosen set and each replay shows zero `embedding_requests`. The second set uses `var/rrf/paraphrases/`. Both runs compute candidate coverage, top-five recall and local timing for the same three depths. See the [rule selection results](WEEK2_EVALUATION_PLAN.md#rule-selection-and-wording-validation).

## Compare document retrieval on Windows

Use the [MiniLM setup and PowerShell runtime](#evaluate-reranking-on-windows) above. The [document selector](../loan-user-agentic-python-service/evaluation/document_retrieval.py) shortlists up to three eligible manual editions before ranking their passages. This benchmark uses the full verified dense order from the small training index. The shortlist reduces the passages passed to MiniLM. It does not reduce the size of the Qdrant response.

**Capture costs.** The two development sets reuse their existing rankings. The [new wording set](../loan-user-agentic-python-service/evaluation/document_validation.json) has its own cache at `var/rrf/document_validation/`. Only with separate approval, use `uv @runtime -m evaluation.compare_reranking --documents --validation --live` to populate missing entries. A full capture uses up to 15 Mistral embeddings and 15 read-only Qdrant searches. Check usage after interruptions.

After capture, replay locally. The last command scores W2.7 on the same validation questions.

```powershell
uv --offline @runtime -m evaluation.compare_reranking --documents
uv --offline @runtime -m evaluation.compare_reranking --documents --paraphrases
uv --offline @runtime -m evaluation.compare_reranking --documents --validation
uv --offline @runtime -m evaluation.compare_reranking --validation
```

Check `manuals` and `faq_targets` for selection, then `ranks` for the references that reached the top five. Compare `manuals_found` with `required_manuals` and `mean_recall_at_5` separately. The [results](WEEK2_EVALUATION_PLAN.md#document-retrieval-and-fresh-wording) explain why finding a manual alone is insufficient.

### Compare passage selection on Windows

All `--documents` runs now score W2.7.1 and [W2.7.2](../loan-user-agentic-python-service/evaluation/passage_selection.py) on one shared MiniLM ranking. Use the commands above to replay the three development sets. The original fields still describe W2.7.1. Compare `summary.mean_recall_at_5` with `summary.passages.mean_recall_at_5`. Inspect each case's `passages.added` and `passages.lost` to catch changes that cancel out in the total.

The [fresh wording set](../loan-user-agentic-python-service/evaluation/passage_validation.json) has its own cache under `var/rrf/passage_validation/`. To fill missing entries only after separate approval, use `uv @runtime -m evaluation.compare_reranking --documents --passage-validation --live`. A full capture can use 15 Mistral embeddings and 15 read-only Qdrant searches. Both selectors share that capture. Check usage before resuming an interrupted run.

After setup and capture, replay both selectors locally in PowerShell.

```powershell
$run = uv --offline @runtime -m evaluation.compare_reranking --documents --passage-validation | ConvertFrom-Json
$run.summary
$run.summary.passages
$run.cases.'09'.passages
```

Check that `wording` is `passage_validation` and all replayed cases show zero `embedding_requests`. See the [paired results](WEEK2_EVALUATION_PLAN.md#passage-selection-within-the-same-manuals).

### Evaluate retrieval accuracy on Windows

Use the [PowerShell runtime](#evaluate-reranking-on-windows) above. The `--documents` comparison also reports [W2.7.3](../loan-user-agentic-python-service/evaluation/retrieval_accuracy.py) under `refined`. Both versions start from the same dated candidates. W2.7.3 can follow one reviewed link into the eligible collection. `additional_editions` identifies any edition outside the initial shortlist.

The [new wording set](../loan-user-agentic-python-service/evaluation/accuracy_validation.json) uses a separate cache under `var/rrf/accuracy_validation/`. Only after approval, run `uv @runtime -m evaluation.compare_reranking --documents --accuracy-validation --live` to fill missing rankings. A full capture uses up to 15 Mistral embeddings and 15 read-only Qdrant searches. Check usage before resuming an interrupted capture.

Replay locally after setup and capture.

```powershell
$run = uv --offline @runtime -m evaluation.compare_reranking --documents --accuracy-validation | ConvertFrom-Json
$run.summary.passages
$run.summary.refined
$run.cases.'20'.refined
```

Compare `mean_recall_at_5` and check `refined.added` and `refined.lost` for changes relative to W2.7.2. See the [accuracy results](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording).

### Prepare structured evidence

The [live v5 check](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions) recovered the missing headings on the workload and business loan questions. A complete source excerpt can still accompany an incomplete answer. Check the wording of the answer against every required condition, including strict time limits.

V5 runs after scope filtering and ranking. The original text, chunk identifiers, embeddings and vector index stay unchanged. [Evidence preparation](../loan-user-agentic-python-service/src/rag/evidence.py) uses a verified copy of the relevant PDF page for layout. Only text inside the retrieved passage can supply headings and values. For example, the model can receive the following row from the current workload guide.

```json
{"first_line":5,"last_line":5,"cells":{"Coverage role":"Senior loan officer","Maximum active":"30 loans","Example free capacity":"24 active leaves 6 slots"}}
```

- PDF support covers horizontal rectangular rows with aligned columns and a bold header. A wrapped final cell must be fully present in the passage. Scans, rotated text, merged cells and arbitrary table layouts remain outside the supported format.
- Markdown support uses a pipe header, an alignment separator and rows of matching width. Fenced examples, duplicate headers and missing headings do not create column names.
- [Workload citations](../loan-user-agentic-python-service/README.md#preserve-policy-tables) require a role, one maximum column and a consistent unit in the heading, value or unit column. Repeated PDF headers require a unique match to the adjoining row. A condition can come from the row itself or a complete marked note immediately below the table. The service checks the requested role before adding that condition to the answer. A missing marker definition blocks the value.
- Keep the section heading and group prose by paragraph or list item. The model can see a nearby qualification within that block. No neighboring chunk is added to repair a missing header or complete a split rule.
- A citation to a recognized row displays a continuous excerpt from its header through that row. The service validates numbers using only the model-selected lines. A selection crossing blocks, an unavailable source or a quote over 900 characters fails validation. Unknown layouts remain prose.

### Compare answer prompts on Windows

From the Python service directory, save the local replay above and preview one case with each prompt. Use the same report for all versions. These commands require the verified local corpus and make no provider calls.

```powershell
$file = '.\var\rrf\accuracy-report-accuracy.json'
$run | ConvertTo-Json -Depth 30 | Set-Content -Encoding UTF8 -LiteralPath $file
.\.venv\Scripts\python.exe -m evaluation.answer_validation $file 08 --prompt-version v2
.\.venv\Scripts\python.exe -m evaluation.answer_validation $file 08 --prompt-version v3
.\.venv\Scripts\python.exe -m evaluation.answer_validation $file 08 --prompt-version v4
.\.venv\Scripts\python.exe -m evaluation.answer_validation $file 08 --prompt-version v5
```

Verify the date and ordered chunk IDs match. Questions come from the checked-in wording set. The evaluator resolves five distinct IDs against the local dated training scope. After separate approval, adding `--live` to one preview can send that question and up to five passages to the configured chat provider once. Check usage before repeating. No embeddings or searches are requested. Grade the answer and each citation against the [comparison](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison).

The standalone `src.rag.retriever` command defaults to v2 and accepts `--prompt-version v3`, `--prompt-version v4` or `--prompt-version v5` independently of the chatbot setting. It uses normal dense retrieval when live. V2 and v3 ask the model to copy quotations. V4 uses [numbered source lines](WEEK2_IMPLEMENTATION_PLAN.md#w2101-evidence-grounded-answers). V5 uses [structured evidence](#prepare-structured-evidence). Review `reason` and `failure_detail` for an ambiguous request, invalid range, uncited required document, unknown source, inline reference, mismatched quote or unsupported number. Rejected statements stay out of the report.
