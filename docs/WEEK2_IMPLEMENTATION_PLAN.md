# Week 2 implementation plan

## W2.10.5.1C · Financial comparison

**PR #58 checks.** Add negative cases for implicit staffing requests, missing evidence after filtering and incomplete numbered steps. Reject inconsistent saved answers, prompts and shortlist order before producing a report. Keep new experiment checkpoints separate from the completed run and verify the published CSV offline.

**Completed on macOS.** The [latest live comparison](WEEK2_FINANCIAL_EVALUATION_REPORT.md) passed 60/60 with all seven prior failures resolved. Further evaluation should use unseen questions. Windows verification remains open.

**Manual event selection.** Test that reordered candidates retain their original labels, ambiguous matches do not narrow the choices, background cannot be cited and an empty group still vetoes support. Run the resulting end-to-end evaluator once across all four modes.

**Run 6 follow-up.** Reject live staffing lookups from static manuals and trim unrequested cross-references outside a named exemption list. Verify all five observed misses on saved selections, then measure the revised validator in a separate, complete live run.

**Selection reliability.** Recheck the [seven earlier failures](WEEK2_FINANCIAL_PREVIOUS.md#seven-remaining-failures) without changing corpus, question wording, retrieval or scoring. Test response constraints, alternative-specific evidence, single-event assignment queries and ambiguous cases. Record one fresh 60-row run and every transition.

**Procedure follow-up.** When both numbered instructions are retrieved, expose their order to the selector. Check the link stays within the validated evidence, a missing part still blocks an answer and all 60 scores are recorded with the final prompt.

**Follow-up.** Preserve the [first run](WEEK2_FINANCIAL_EVALUATION_BASELINE.md). Check exact paragraph recovery for H02, definition references for H05 and consecutive procedure steps for H06. Verify unsupported and mixed requests still fail closed. Rerun the 60 comparisons with fresh live queries and decisions and compare all paired outcomes before recommending a change.

**Initial run on macOS.** The [first 60 scenarios](WEEK2_FINANCIAL_EVALUATION_BASELINE.md) used live Mistral calls. H02, H05 and H06 prompted the first round of retrieval and evidence improvements. The historical H03 and H11 blockers below were resolved before PR #57.

Build a standalone Python evaluator using the reviewed public sources. Verify complete text coverage, stable evidence spans, shared candidate pools, ranking before v4 selection, abstention checks and offline tests. Record all 60 outcomes, token estimates and timings. Keep the existing chat index and defaults intact. The [protocol](WEEK2_EVALUATION_PLAN.md#financial-chunking-and-reranking) is separate from W2.10.6.

## W2.10.5.1C · Read-only financial chat

**Agency labels · 2026-12-20.** Group the three source choices by agency. Spell out CFPB and VA in the selected source description, cited replies and retrieval details. Verify that switching sources and restoring a tab keep the original attribution, archive warning and request values. Choosing a document must never submit a search.

**PR #57 review.** Reproduce a retry after a provider timeout, a reload with a previously selected source, a response with mismatched source metadata, and paragraphs 9 and 14 returned together. Require one lookup per accepted request ID, an explicit source switch if a saved source becomes unavailable, consistent citations, and document order for numeric clauses.

**Implemented locally on macOS.** Expose a source choice in the existing widget when Mistral financial search is enabled. Pass the current question alone to the verified financial index, validate selected evidence with v4 and the contact and dependency checks, and quote the source with its edition and location. Label archived VA extracts. No answer when support is incomplete. Keep the default loan agent and policy selector independent.

Verify both API formats, source-aware replay, isolation from approvals and memory, unavailable sources, and the actual widget including reset, retries, and safe links. Check the CFPB and VA questions in the live UI separately from offline tests.

**2026-12-17 · Earlier plan.** The four search modes and the [chatbot dropdown](https://github.com/ynvbalu/loan-user-chatbot/pull/42) are on `main`. [W2.10.5.1A](#w21051a-preserve-the-original-question) passed offline checks. [Incremental refresh](WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-an-existing-index-on-windows) passed offline checks. Verified local intake and [chunking](WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows) of [financial sources](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration). Verified all 73 financial points in a separate collection. The [financial retrieval pilot](WEEK2_EVALUATION_PLAN.md#financial-source-checks) located three expected citations in the top five. [Financial validation](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) improved from 6/9 to 8/9 and then 9/9 on the same nine cases. The final live run passed before and after local review. The [15-case live check](WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) passed 11/15 with Mistral and 13/15 with local review. Keep financial chat disabled pending H03 and H11 fixes. The [15-question pilot](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) found more required passages with reranking than with keyword search, yet both produced only 7 complete answers. Keep semantic search as the default and rewriting off.

**W2.10.5.5 · Planned.** Add a [read-only LangGraph workflow](WEEK2_REASSIGNMENT_PLAN.md) to compare potential coverage officers using current records and cited policy limits. Start by resolving the missing role data.

See the [implementation sequence](#implementation-sequence) for the remaining steps. Each requires separate implementation approval. Preserve the current stack, Spring lookups, transfer approvals and replay safeguards.

## Earlier milestones

**2026-12-15 · W2.10.5 backend.** Start from [merged PR #40](https://github.com/ynvbalu/loan-user-chatbot/pull/40) at `2623099`. Implement the [four retrieval modes](#w2105-search-strategies-for-policy-questions) for both chat formats. W2.10.5.1 and W2.10.5.2 remain separate frontend steps.

**2026-12-14 · Next planned work.** [PR #39](https://github.com/ynvbalu/loan-user-chatbot/pull/39) merged at `9ffbc09`. [W2.10.5](#w2105-search-strategies-for-policy-questions) will let a tester choose how the chatbot searches documents and inspect the evidence behind each reply. The controls are planned only.

**2026-12-14 · W2.10.4.** Start [dynamic tool selection](#w2104-dynamic-tool-selection) at `2219ea0`. The rewrite experiment remains off after [repeated workload questions lost ranking](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison).

**W2.10.3 rewrite v2.** Keep v1 for comparison. Put the question after the catalog and distinguish missing topics from missing evidence. Check all 14 decisions before ranking. Require clarification only for F04, keep for F05, and a relevant expansion for at least one short workload probe. Compare top-five section ranks with rewriting off. Keep routing, filters and defaults unchanged. [V2 results](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) passed the clarification check but missed the target heading twice.

**2026-12-14 · W2.10.3 query rewriting.** Built on local W2.10.2 commit `53f6bc3`. [Query rewriting](#w2103-query-rewriting) is available for opt-in evaluation. See the [Windows previews](WEEK2_KNOWLEDGE_BASE_PLAN.md#preview-query-rewriting-on-windows) and [offline results](WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks). Evaluate retrieval separately from answer generation, policy routing and access control.

**2026-12-14 · W2.10.2 structured evidence.** Built on [merged PR #36](https://github.com/ynvbalu/loan-user-chatbot/pull/36). The [live comparison](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions) used the same passages, model setting and answer contract. Keep v5 opt-in and v2 as the default.

**2026-12-14 · W2.10.1 evidence-grounded answers.** [Try v4 locally](../loan-user-agentic-python-service/README.md#read-only-policy-chat) or review the [design and acceptance checks](#w2101-evidence-grounded-answers). Dense retrieval and the v2 default remain unchanged. W2.10 still includes the evaluation report.

**2026-12-13 · W2.9 evidence display.** The widget uses one structured request. [Expandable source rows](../loan-user-frontend/src/components/PolicySources.tsx) show the document, version, section, optional page and supporting passage. [D24](DECISION_LOG.md#d24--use-one-structured-request-for-chat-and-evidence) records the API choice. W2.10 covers the evaluation report.

**2026-12-13 · W2.8 local integration.** [Read-only policy chat](../loan-user-agentic-python-service/README.md#read-only-policy-chat) is available behind `RAG_ENABLED`. The owner approved learning with dense retrieval and the default v2 prompt while quality work continues. Both experimental selectors reached [88.7% mean Recall@5](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording) on fresh wording and stay outside chat. Default enablement and production deployment remain deferred.

**2026-12-13 · W2.7.4 answer quality.** The [v3 comparison](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) found six complete answers and one material policy error in 15 cases. Keep v2 as the standalone default. The subsequent W2.8 decision permits local trials only.

## Project brief

Help loan operations staff answer reassignment and absence questions in the existing React chatbot using versioned operating guides. Target 95% of factual policy claims supported by the cited text and a 95th-percentile response time of at most 10 seconds. These are proposed engineering goals. See the [evaluation protocol](WEEK2_EVALUATION_PLAN.md) for how to measure them.

Use Python and the existing LangChain executor. Compare document splitting and ranking on the same loan questions. Keep policy guidance separate from live ownership, availability and permission to transfer loans.

## Policy search exercises

Use synthetic loan scenarios to compare retrieval methods under the same date and access filters. Keep restricted handouts and participant links out of the repository.

| Topic | Application exercise |
| --- | --- |
| 01 · Limits of prompting | Ask about an undocumented approval limit. Require an honest statement of missing evidence. |
| 02 · Context engineering | Fit current instructions, verified references and useful evidence into the token budget. |
| 03 · Vector databases | Search by meaning and preserve document identity and version. |
| 04 · Chunking, embeddings and retrieval | Keep exceptions with their rule. Compare fixed and section-based splits. |
| 05 · Hybrid search and reranking | Compare policy ID matches with paraphrases before adding a reranker. |
| 06 · RAG pipeline design | Measure indexing and answering separately. Diagnose the failing stage before adding complexity. |

## Proposed corpus and indexing rules

Start with the [W2.1 knowledge base and dataset plan](WEEK2_KNOWLEDGE_BASE_PLAN.md). The 30 questions have a separate answer key with 67 evidence references, including 54 PDF page citations, and isolated test scenarios. Review cases 03 and 09 first to establish the difference between chat and manual loan transfers.

Start with the [chat guide](../README.md#the-five-custom-tools), [Python guide](../loan-user-agentic-python-service/README.md) and [Spring API guide](../loan-user-backend-service/README.md). The original Markdown-only proposal expanded to nine active PDFs, three Markdown guides and two archived PDFs. Identify the maintainer and verify each rule against the implementation. Use labeled synthetic current and superseded revisions to test version queries. Mark any fictional policy as a training fixture. Keep demo policy claims separate from enforced behavior.

- Ingest only reviewed sources from an explicit manifest. Exclude secrets, session transcripts, customer records, private course files and operational logs. Support both selectable-text PDFs and Markdown during W2.2. Preserve table rows and section references.
- Record document ID, owner, version, effective interval, status, section or page, visibility, source location and content hash. Preserve headings, exceptions, lists and exact identifiers during cleaning.
- Preview the change set before an explicit local refresh. Reuse only verified, compatible embeddings. A successful refresh must expose additions and retire deleted or superseded content from default answers before the next query. If refresh fails, report stale or unavailable evidence and withhold claims that depend on freshness.
- Compare fixed windows with heading-aware paragraphs under the same token ceiling. Choose a ceiling within the selected embedding model's input length, including headings and special tokens. Record actual sizes, overlap and truncation checks.
- Use the Qdrant Cloud trial with a replaceable vector store adapter. Compare local and hosted options only under the [technology constraints](TECHNOLOGY_STACK.md). Start with dense top five retrieval. Label source passages independently of chunk boundaries.

## Two paths to test

```mermaid
flowchart TD
    Docs[Reviewed sources] --> Clean[Clean and version]
    Clean --> Split[Split into passages]
    Split --> Embed[Embed and index]
    Embed --> Index[(Qdrant Cloud)]
    Question[Question] --> Route[Classify user intent]
    Route -->|Policy| Search[Apply trusted scope and version filters]
    Index --> Search
    Search --> Context[Select passages within token budget]
    Route -->|Current facts| Read[Spring read tools]
    Read --> Context
    Context --> Answer[Answer with verified citations or explain the gap]
    Route -->|Explicit action| Write[Existing validated action workflow]
```

For **“Can Alex's loans go to Linda under the policy?”**, select policy search and fresh read tools only. Report policy conditions separately from facts checked in Spring. If a required fact is unavailable, identify it. Keep retrieved prose out of write authorization and trusted instructions. A follow-up “Yes” must never approve an advisory answer.

## Implementation sequence

**Mac setup review.** Verify the current checkout, ignored restore destinations and both financial datasets. Select the platform's virtual environment, Maven command and browser for scripted tests. Retain isolated ports, disposable data and identical dropdown assertions on both platforms.

**W2.10.6 · Archive review.** Preserve the four benchmark scripts without run inputs, outputs or credentials. Block imports and execution in the tracked archive before settings, provider clients or report writers run. Check source integrity and the offline test suite.

**W2.10.5.1C · PR #53 review.** Resolve each recipient in a shared list and in separate clauses. Test both valid and missing contacts. Prevent a numeric email address, fax line or account ID from satisfying a phone request. Verify the original 14 review cases, positive controls and removal of one recipient by local review.

**W2.10.5.1C · Contact evidence follow-up (2026-12-19).** [Offline checks passed on macOS](IMPLEMENTATION_PROGRESS.md#2026-12-19--w21051c-contact-evidence-fixes). Force selection of missing phone numbers, missing email addresses and a different recipient's contact. Require abstention even when an unrelated contact appears alongside the target. Verify matching contacts, mixed requests and loss of evidence after review. Keep the existing prompts, retrieval, reference answers and chat behavior unchanged.

Each row is independently reviewable. Python paths are relative to `loan-user-agentic-python-service/`. Names below are proposed locations. Keep the current startup path usable without an index, new hosted account or extra provider key.

| Step | Files or components | Acceptance evidence |
| --- | --- | --- |
| W2.1 · Corpus and labels | `knowledge_base/`, `evaluation/questions.json`, `evaluation/expected_evidence.json` | Review a rule, an exception, two versions and a missing answer. Freeze the 30 labeled cases before tuning. |
| W2.2 · Ingestion | `src/rag/manifest.py`, `src/rag/ingestion.py`, `tests/test_ingestion.py` | Validate metadata and hashes. Repeat import, edit, delete and reject malformed sources without duplicates. |
| W2.3 · Chunking | `src/rag/chunking.py`, `tests/test_chunking.py`, `evaluation/compare_chunks.py` | Both splitters preserve source locations, fit the reference budget and expose split conditions. Verify the selected model limit again in W2.4. |
| W2.4.1 · Embeddings | `src/rag/embeddings.py`, `src/rag/mistral_embeddings.py`, `tests/test_embeddings.py` | Validate reviewed input, vector alignment and dimensions, model identity, checkpoint reuse and usage. Compare a separately authorized probe with simulated batches. |
| W2.4.2 · Qdrant Cloud | `src/rag/vector_store.py`, `src/rag/qdrant.py`, `tests/test_vector_store.py` | Verify health, metadata, idempotent creation, schema mismatch handling and reconnection from Windows. |
| W2.4.3 · Indexing | `src/rag/indexing.py`, `tests/test_indexing.py` | Validate the complete current bundle, insert missing IDs only and verify stored metadata and vector direction. |
| W2.4.4 · Semantic search | `src/rag/search.py`, `src/rag/vector_store.py`, `src/rag/qdrant.py`, `tests/test_search.py` | Validate query embeddings and ranked results with trusted visibility and version constraints. |
| W2.5 · Basic cited response | `src/rag/retriever.py`, `src/rag/citations.py`, `src/prompts/rag/v2/`, `tests/test_retriever.py`, `tests/test_citations.py` | Apply mandatory scope and active-version filters before ranking. Return evidence IDs from retrieved passages only. Abstain on weak or missing evidence. |
| W2.6 · Metadata filters | `src/rag/metadata_filters.py`, `src/prompts/rag/v1/filters.txt`, `tests/test_metadata_filters.py`, `evaluation/compare_filters.py` | Compare explicit and model-proposed filters. Reject invalid values. A query cannot widen access. Test dated versus current policy. |
| W2.7 · Hybrid comparison | `src/rag/hybrid_search.py`, `evaluation/compare_hybrid.py`, `tests/test_hybrid_search.py` | Compare dense, BM25 and RRF using identical labels. Report candidate coverage. Evaluate an optional reranker independently. |
| W2.7 · Candidate depth and reranking | `evaluation/compare_reranking.py`, `evaluation/minilm.py`, `tests/test_reranking.py` | Identify missing evidence, reuse the same candidate pools and measure top-five recall and CPU latency. |
| W2.7 · Rule selection | `evaluation/rule_ranking.py`, `evaluation/paraphrases.json` | Prioritize operating rules while preserving useful examples. Check wording sensitivity separately before changing the agent. |
| W2.7.1 · Document retrieval | `evaluation/document_retrieval.py`, `evaluation/document_validation.json`, `tests/test_document_retrieval.py` | Compare retrieval of the correct edition with selection of its supporting passages. Validate on new wording. |
| W2.7.2 · Passage selection | `evaluation/passage_selection.py`, `evaluation/passage_validation.json`, `evaluation/compare_reranking.py`, `tests/test_passage_selection.py` | Compare top-five evidence gains and losses on identical shortlisted passages. Keep scoring labels separate and validate on fresh wording. |
| W2.7.3 · Retrieval accuracy | `evaluation/retrieval_accuracy.py`, `evaluation/accuracy_validation.json`, `tests/test_retrieval_accuracy.py` | Check the six prior misses, preserve eligible editions and compare against the frozen baseline on new wording. |
| W2.7.4 · Answer quality | `src/prompts/rag/v3/answer.txt`, `src/rag/retriever.py`, `src/rag/citations.py`, `evaluation/answer_validation.py` | Compare prompts on identical evidence. Check complete answers, citation support and material errors. |
| W2.8 · Agent integration | `src/skills/policy-intelligence/SKILL.md`, `src/core/agent.py`, `src/core/policy_tool.py`, `src/core/models.py`, `src/api/routes.py` | Expose `search_loan_policies` for read-only questions. Test tool routing, mixed facts, approvals, timeouts and disabled retrieval. |
| W2.9 · Evidence display | `loan-user-frontend/src/components/ChatbotWidget.tsx`, `e2e/tests/chatbot.spec.ts` from repository root | Show document, version, section and supporting text. Preserve plain-text clients and request IDs. Render safely and submit each turn once. |
| W2.10 · Report | `evaluation/`, proposed `docs/WEEK2_EVALUATION_REPORT.md` and existing metrics | Record evidence quality, failures, latency and cost. Run [Windows checks](../AGENTS.md#windows-verification) and the [browser suite](TESTING.md). |
| W2.10.1 · Evidence-grounded answers | [Generation and citation changes](#w2101-evidence-grounded-answers) | Compare line selection with the existing quote-copying prompt on identical passages. Review meaning as well as citation validity. |
| W2.10.2 · Structured evidence | [Evidence preparation and citations](#w2102-structured-evidence) | Show each supported row under its original headers and retain the conditions of a rule. |
| W2.10.3 · Query rewriting | [Expand search terms](#w2103-query-rewriting) | Use eligible headings for incomplete phrasing, retain the question and clarify an ambiguous topic before search. |
| W2.10.4 · Dynamic tool selection | [Read-only routing](#w2104-dynamic-tool-selection) | Measure how often unseen questions reach the correct read-only tool and preserve transaction safeguards. |
| W2.10.5 · [PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41) | [Policy search strategies](#w2105-search-strategies-for-policy-questions) | Run one selected strategy per policy lookup with the same access, date and citation checks. See the [API checks](WEEK2_EVALUATION_PLAN.md#w2105-backend-verification). |
| W2.10.5.1 · Merged | [Chatbot dropdown](#w21051-chatbot-dropdown) | Choose an enabled strategy for the next message. Preserve the choice on retry. |
| W2.10.5.1A · Verified locally | [Preserve the original question](#w21051a-preserve-the-original-question) | Limit expanded wording to the embedding request. |
| W2.10.5.1B · Verified locally | [Incremental embedding and indexing](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051b-incremental-embedding-and-indexing) | Preview changes offline, reuse compatible inputs, resume interrupted batches and verify an isolated collection before activation. Pin fresh builds and reject model drift. Historical proof for the original alias remains unavailable. |
| W2.10.5.1C · Local intake verified | [Financial document integration](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration) | Reviewed VA 26-3 §§ 2.05–2.06 and CFPB Regulation X §§ 1024.30, .31 and .40. [Local review](WEEK2_KNOWLEDGE_BASE_PLAN.md#review-financial-sources-on-windows) saved 67 passages. Preserve scope, edition and provenance through retrieval and display. |
| W2.10.5.1C · Chunking verified locally | [Financial passage chunking](WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows) | Preserve all text, page and clause anchors, cross-references and review restrictions. Verified 73 review-only chunks. |
| W2.10.5.1C · Index verified | [Separate financial collection](WEEK2_KNOWLEDGE_BASE_PLAN.md#index-financial-references-on-windows) | Verified 73 reviewed points with the pinned model. Repeat verification required zero embeddings or inserts. Training retained 165 points. |
| W2.10.5.1C · Financial retrieval verified (pilot) | [Scoped semantic search](WEEK2_KNOWLEDGE_BASE_PLAN.md#search-financial-references-on-windows) | Require an explicit issuer. Filter by source, edition and authority before ranking. Verify IDs, scores, local text and citations. Empty scopes make zero calls. No training, chat or transfer access. |
| W2.10.5.1C · Financial validation v1 · 6/9 passed | [Evidence checks](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) | Nine frozen cases covering missing facts, multi-clause evidence and incompatible authorities. Keep labels out of search and classification. Require all expected citations for supported cases and explicit abstention for negatives. Report retrieval misses separately from unsafe selections. No answers or writes. |
| W2.10.5.1C · Evidence selection v2 · 8/9 | [Validation](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) | Check each part independently, preserve authority and citation boundaries and reject malformed output. Keep the nine questions, retrieval settings and exact scoring key fixed. Target all three misses resolved with zero regressions. |
| W2.10.5.1C · List item selection | [Evidence checks](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) | V2 passed 8/9. Distinguish a parent clause from its alternative list entries. Require exact selection without unrelated siblings, retain cases asking for several entries and support a bounded single-case check. |
| W2.10.5.1C · Local citation review | [Evidence checks](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) | The v3 prompt alone repeated the extra selections. Compare selected siblings with the existing local MiniLM model, both alone and with the selected parent. Keep original and reviewed scores visible. Replay the recorded M3 selection offline and test M2 retention. |
| W2.10.5.1C · Combined live verification | [Final comparison](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) | 9/9 with v3. All five negatives abstained and all four positives had exact citations. MiniLM changed no selections in this run. |
| W2.10.5.1C · Independent evaluation · 10/15 | [Paired comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-comparison) | Both arms passed 10/15. Five negatives abstained. Only 5/10 positives had exact citations. Recover missing clauses and investigate selection errors before chat. |
| W2.10.5.1C · Clause recovery and evidence selection | [Regression checks](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) | Preserve the 15 questions and exact citation key. Recover governing parents and relevant list entries from verified in-scope candidates within five slots. Reject unsupported selections. Compare complete retrieval, citation sets and abstentions against the original 10/15. |
| W2.10.5.1C · Citation precision | [Local replay](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) | V4 reached 13/15. Local replay removed both unrelated citations and preserved all 23 required locations. Check paraphrases and complementary evidence independently before chat. |
| W2.10.5.1C · Live verification | [Paired results](WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) | All 23 expected locations retrieved. Require the governing definition with dependent transfer categories (H03) and abstain when evidence lacks the requested contact detail (H11). Retain the H05 and H09 improvements. |
| W2.10.5.1C · Evidence safeguards | [Acceptance checks](WEEK2_EVALUATION_PLAN.md#financial-evidence-safeguards) | Use source structure to restore unique governing clauses and reject missing or ambiguous dependencies. Require requested contact values in cited text. Preserve complete definitions, scope boundaries, existing abstentions and the five-passage limit. Verified offline and live. The guarded baseline passed 13/15 and MiniLM review passed 15/15. Next, check unseen wording independently. |
| W2.10.5.1C · Independent validation | [Frozen comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-validation) | Test ten answerable cases and five unsupported requests with unchanged guards. Measure complete top five, exact selection, abstentions, lost citations and latency. Verify both review issues in isolation. Both arms passed 15/15. Verify that the independent flag selects only I01–I15, the default still selects H01–H15 and the two PR #53 probes pass as normal tests. |
| W2.10.5.2 · Verified locally on macOS | [View retrieval details](#w21052-view-retrieval-details) | Compare ranks before and after reranking and identify the passages cited in each reply. |
| W2.10.5.3 · Verified locally on macOS | [Validate evidence and clarify ambiguity](#w21053-validate-evidence-and-clarify-ambiguity) | Distinguish a supported answer, missing user detail and missing policy evidence. |
| W2.10.5.4 · Verified locally on macOS | [Preserve policy tables](#w21054-preserve-policy-tables) | Verify limits, units and exceptions through extraction, chunking and evidence selection. |
| W2.10.5.5 · Planned | [Policy-aware loan reassignment](WEEK2_REASSIGNMENT_PLAN.md#delivery-sequence) | Compare verified candidates, explain exclusions and cite applicable rules. Advice creates no proposal or write. |
| W2.10.6 · Planned | [Final evaluation](WEEK2_EVALUATION_PLAN.md#w2106-search-strategy-comparison) | Compare four strategies on 30 labeled cases and score recommendations separately. |
| W2.11 · Planned | [Submission package](#submission-package) | Prepare the report, screenshots, demo and reviewed release candidate. |

## W2.10.5 Search strategies for policy questions

**Fixed locally · 2026-12-16.** The [query rewriting regression](WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input) now has automated checks for all four modes. Keep comparisons on the original wording.

**Implementation checks · 2026-12-15.** Use a server allowlist in `src/config/settings.py` and a validated per-turn choice. Check that keyword mode skips Mistral embeddings and Qdrant, hybrid modes perform one vector lookup alongside BM25, and only the reranked mode uses a verified local scorer. Apply the same scope to copied headings in `src/rag/phrases.py`. Keep the cosine threshold specific to vector matches. Test missing model files, expired turns, session isolation and conflicting retries offline.

**Goal.** Ask “What is the maximum workload for a senior loan officer?” under different search strategies and see which passages explain each answer. The existing router still decides whether the question needs documents, current records or an action. The selection applies only to document retrieval inside `search_loan_policies`. In a mixed eligibility question, Spring still supplies the current facts.

| Planned dropdown label | API request value | How to find passages |
| --- | --- | --- |
| Semantic Search | `semantic` | Use the existing Mistral query embedding and Qdrant similarity search. This is the baseline. |
| Keyword Search | `keyword` | Rank eligible local passages with BM25. Skip the embedding and Qdrant calls. Answer generation can still use the model. |
| Hybrid Search | `hybrid` | Run semantic and keyword retrieval once each, then combine their rankings with reciprocal rank fusion. |
| Hybrid + Reranking | `hybrid_reranked` | Rescore the combined candidates against the question before selecting the final passages. Evaluate the existing local MiniLM experiment first. |

**Backend scope.** Add an optional `search_strategy` to `UserInput` in `src/core/models.py`. Carry the validated choice through `src/api/routes.py` and the current turn in `src/core/memory.py` to `src/core/policy_tool.py` and `src/rag/retriever.py`. Reuse `src/rag/search.py` and `src/rag/hybrid_search.py`. Keep evaluation labels and scoring scripts outside the running service.

**Acceptance checks**

- Keep the selector opt-in and hidden by default in production. The server controls enabled strategies. An omitted choice preserves current behavior. Reject an unknown or disabled choice before paid calls. Report an unavailable strategy clearly without silently switching methods.
- Run only the requested strategy. Share the same authorized corpus, effective date, filters, deadline, evidence budget and citation validation across modes. Avoid duplicate embedding or search calls in hybrid modes.
- Include the normalized choice in the replay fingerprint. Retrying the same request returns its original response. Reusing its ID with a changed strategy yields a conflict. Keep plain-text clients, session isolation, approval rules and write safeguards intact.
- Extend `tests/test_hybrid_search.py`, `tests/test_retriever.py`, `tests/test_policy_chat.py` and `tests/test_idempotency.py` with simulated services. Verify call counts, no evidence, unavailable components, expired deadlines and a live-record question that skips document search.

**Pilot results.** The [15-question comparison](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) measured the four API modes before frontend work. Keyword search and reranked hybrid tied on complete answers. No strategy reached the retrieval target. Preserve the default and distinguish missing evidence from answer validation failures when comparing replies.

### Answer quality before the dropdown

**2026-12-15 · Opt-in v6.** Address the [pilot failures](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) where the right passage was already available. In the Python service, use `src/rag/evidence.py` to assign temporary IDs to paragraphs and table fields. The [answer generator](../loan-user-agentic-python-service/src/rag/retriever.py) sends these choices with a versioned prompt. The [citation resolver](../loan-user-agentic-python-service/src/rag/citations.py) checks each selected ID against the evidence sent and builds the quote from the original text. Keep v2 as the default and leave ranking, routing, session state and business tools unchanged.

**Acceptance.** Test with unfamiliar roles, values and policy wording. For a table listing a limit and an example, allow only the selected field and its row key to supply numbers. For prose, keep the paragraph together. Reject invented or omitted IDs, copied references, unsupported quantities, malformed output and partial batches. Preserve clarification, missing evidence, deadlines, prompt budgets, mandatory policies, replay protection and one generation call at most. Verify both API formats and evaluate with fixed passages separately from retrieval.

**Result.** The [12-case check](WEEK2_EVALUATION_PLAN.md#fixed-passages-for-v6) improved complete answers from seven to nine. A timing explanation was misleading, a two-document answer regressed and the checklist still failed validation. Keep v6 optional and retain these cases for regression checks.

### W2.10.5.1 Chatbot dropdown

**Local result.** The [opt-in selector](../loan-user-agentic-python-service/README.md#chatbot-search-dropdown) passed the [Windows checks](IMPLEMENTATION_PROGRESS.md#2026-12-15--w21051-chatbot-search-dropdown). Each tab starts with the advertised default. A disabled strategy response refreshes the choices without automatically resending the message.

**Scope and acceptance · 2026-12-15.** Start from [PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41) at `f3f3d48`. Add an opt-in `RAG_SEARCH_SELECTOR_ENABLED` in Python settings. Check the read-only `GET /api/v1/policy/search-strategies` contract in `tests/test_policy_chat.py`. Validate the response in the frontend chat service. Show the dropdown only for at least two usable choices. For disabled, missing, malformed or unavailable configuration, omit the optional field and keep chat usable. No discovery request may start a search or a model call.

In `loan-user-frontend/src/components/ChatbotWidget.tsx`, place a labeled **Search strategy** dropdown above the input when policy search and the selector are enabled. Have `src/api/routes.py` expose the enabled choices and default without credentials or connection details. If the list is unavailable, hide the control and send the existing request format. Explain that the setting affects document questions only.

Capture the choice with the submission. Changing the dropdown alone sends no request and leaves earlier replies unchanged. A retry keeps the original ID and choice. To compare another strategy, select it and send the question again as a new message. New Chat restores the default. Cover keyboard selection, hidden controls, retries and independent sessions in `e2e/tests/chatbot.spec.ts`.

### W2.10.5.1A Preserve the original question

**Scope · 2026-12-16.** Test both an empty vector ranking and a populated candidate pool. Preserve the original question for answer generation and keep the existing clarification decision in every mode, including keyword search. Leave provider settings, the rewrite prompt and ranking weights unchanged.

In `src/rag/search.py`, keep separate values for the submitted question and the optional expansion. Pass the original to BM25 and MiniLM. Only the query embedding may use expanded wording. Preserve the current access scope, dates, deadlines and clarification behavior.

In `tests/test_search.py` and `tests/test_retriever.py`, reproduce the [heading-only match](WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input). With an empty vector result, the unmatched query must return zero passages in all three affected modes, with rewriting on and off. With candidates present, assert the exact input at each stage. Keyword mode must make zero embedding and Qdrant calls. Clarification or an expired turn must stop before retrieval.

### W2.10.5.2 View retrieval details

**Review checks passed on macOS.** The [regressions](TESTING.md#retrieval-details) verify that a lookup without usable ranking metadata preserves the validated answer and omits the panel. Excerpts sharing a location cannot reuse one financial citation. The client rejects mismatched policy dates even after tab restoration.

**Implementation scope.** Use an opt-in response field for the four policy strategies and the existing read-only financial search. Keep each trace with the original reply, including refusals after a search. Check the pre-MiniLM order, sent and cited flags, clipping, original timings on retry, untrusted tab storage, mobile layout and zero extra requests. Demo the public documents through the existing React widget.

**2026-12-19 · Verified on macOS.** The [opt-in panel](../loan-user-agentic-python-service/README.md#view-retrieval-details) uses validated metadata on the structured response. The widget renders `RetrievalDetails.tsx` alongside the existing source components so refusals and financial answers can use it too. All seven [live examples](WEEK2_EVALUATION_PLAN.md#2026-12-19-live-chatbot-demonstration) retained their details after reload without another chat submission. Windows verification is pending.

- Show the strategy, source scope and corpus revision actually used, embedding model and vector store when applicable, unique candidates retrieved, passages selected, retrieval time, total response time and cited source count. Use measured values. Distinguish missing measurements from stages that did not run.
- Show up to five selected passages in rank order with document, version, section, page when available and a bounded excerpt. Mark which were cited. Keep source permissions in force and exclude internal paths, prompts, raw provider traffic and private records.
- In `src/rag/search.py` and `src/rag/retriever.py`, track passage identity through selection. For reranked hybrid, show the combined rank immediately before MiniLM and the final rank. For other modes, show the final rank only. Distinguish a passage selected for the answer from one actually sent to the model or cited.
- Carry the optional fields through `src/core/models.py`, `src/api/routes.py` and the frontend's `src/services/chat.ts`. Test a passage moving from fourth to first, a selected passage omitted for budget, and an uncited passage. Verify in `e2e/tests/chatbot.spec.ts` that changing the dropdown leaves earlier details intact and opening them sends no request.
- Test a cited answer, a search with no supporting evidence and a reply from an older client contract. A Spring-only lookup, direct action or clarification that skipped retrieval must show no search panel.

### W2.10.5.3 Validate evidence and clarify ambiguity

**PR #60 review checks.** Require an explicit maximum for the requested role. Keep current counts and other roles' exceptions out of the answer. Test that a percentage belongs to the requested product, term and rate type in the cited text. Reject changed participants, reversed conditions and altered units. Preserve valid direct rules, next-turn clarification, deadlines and the existing provider budget.

**Verified on macOS · 2026-12-19.** The [chatbot walkthrough](../loan-user-agentic-python-service/README.md#validate-evidence-and-clarify-ambiguity) and [live checks](WEEK2_EVALUATION_PLAN.md#2026-12-19-evidence-and-clarification) cover the current training PDFs and both public sources. Scripted cases cover contradictory rules, a later exception, a missing citation, clipped quantities and conditions, and an expired approval. The checks cover recognized wording within the selected passages. Table ingestion and the full strategy comparison remain separate work.

**Implementation scope · 2026-12-19.** Keep the existing policy tool, prompt versions, five-passage limit and retrieval details. Verify workload ceilings against the requested role and governing rule, check later conditions and conflicting evidence, and withhold an entire draft on a reversal, false action or unsupported quantity. Distinguish a missing input from an undocumented rate. Check focused clarification, a role-only follow-up, replay, pending approvals, Spring reads and zero writes. Exercise the existing widget with the training and public document libraries.

Extend the existing checks in `src/rag/evidence.py`, `src/rag/citations.py` and `src/core/policy_tool.py`. Review all relevant passages within the turn budget. A ranking score alone cannot establish a policy fact. Keep the current citation checks and provider call limits.

| Situation | Expected behavior |
| --- | --- |
| The applicable workload rule is second and a qualifying exception appears later | Cite the rule and applicable condition. A higher-ranked example cannot override them. |
| The question omits a detail that would change the answer | Ask one focused question. Do not guess the role, date or scope. |
| The requested rate is undocumented or the evidence conflicts | Explain what cannot be verified. Do not invent a value or claim that a handoff occurred. |

Extend `tests/test_policy_chat.py` and `tests/test_citations.py`. Reject blank or malformed drafts, unsupported numbers and claims that reverse a condition. Verify that policy advice creates no transfer proposal or business write. Check live facts through Spring only when the request also needs current records.

### W2.10.5.4 Preserve policy tables

**PR #61 review.** Test that a maximum belongs to the exact role and supported column, that notes cannot supply an independent maximum and that a restored table cannot move figures between cells. Compare the default chunks with the saved index inputs before merging.

**Local result · 2026-12-19.** The [chatbot](../loan-user-agentic-python-service/README.md#preserve-policy-tables) highlights the maximum from a verified workload row and preserves the original text. [Live verification](WEEK2_EVALUATION_PLAN.md#2026-12-19-policy-tables) covered LOAD-010 and both public sources. Offline checks cover extraction through model input, marked notes, adjacent roles and a chunk boundary. The current library produced the same 165 chunks per strategy. No ingestion change, new corpus revision or reindex was needed.

**Implementation scope · 2026-12-19.** Trace reviewed PDF and Markdown rows through extraction, section-aware chunking, prompt preparation and citation display. Keep fitting tables together. Test repeated headers, neighboring roles, split rows, units and marked exceptions. Reject missing qualifiers or ambiguous values. Render the verified row with its column headings in the existing source panel, retain the exact quote and verify restoration at narrow widths. Compare the full default build to the reviewed corpus before live calls.

Start with synthetic PDF and Markdown fixtures in `tests/test_ingestion.py`, `tests/test_chunking.py` and `tests/test_evidence.py`. Trace a numeric workload table from extraction through the model input. Cover adjacent roles, repeated headers, a row split across a page or chunk boundary and a qualifying footnote.

Require the correct role, value, unit, applicable exception and source location to stay linked. Check that a senior officer's limit cannot be attributed to a neighboring role. Flag incomplete rows and withhold unsupported values. Change `src/rag/ingestion.py`, `src/rag/chunking.py` or `src/rag/evidence.py` only where a test demonstrates loss. If the indexed text changes, record the new corpus revision before comparison.

## W2.10.4 Dynamic tool selection

**PR #39 count questions.** In `src/core/agent.py`, separate named continuations from standalone counts when dynamic routing is enabled. In `tests/test_read_router.py`, ask for the user count after two availability checks and twice in a fresh session. Each new count request must reach the model router once and use a fresh Spring count with no username extraction when the router selects `get_user_count`. Preserve the default planner and request replay.

**PR #39 review checks.** Bind eligibility roles to the original question in `policy_tool.py`. Swapped, indirect, incomplete or conflicting selections must ask for clarification before any policy search or Spring request. In `memory.py`, `routes.py` and `agent.py`, retain only the successful user lookup type for a direct follow-up. Verify fresh reads for a new name, isolation, replay and expiry after intervening turns with simulated services.

**Available for local evaluation.** [Enable model routing](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection) separately from rewriting. The [first live selection trial](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) matched 9/12 decisions. Keep the default unchanged. R02, R10 and R11 are now regression cases.

**Goal.** Distinguish a workload ceiling in a policy from the number of loans an employee currently owns. Allow clarification and supported transfer eligibility checks. The existing action workflow remains the only way to change records.

**Scope.** Gate selection in `src/config/settings.py` and `src/core/agent.py`. Load trusted instructions through `src/core/prompt_loader.py`. Give the configured LangChain model a bounded read-only menu in `src/core/read_router.py`. Preserve the original question and validate the decision before dispatch. Reuse the command validators in `src/core/tools.py` and the policy and live checks in `src/core/policy_tool.py`. Keep confirmed transfers, copied passages, session isolation, request replay and the existing response contracts.

**Acceptance.** The feature requires explicit enablement and policy chat. Show at most one routing call per eligible turn. Test unfamiliar wording for policy and live questions, mixed eligibility, ambiguous input, malformed or multiple calls, forged names, budget exhaustion, deadlines and retry. Never send policy excerpts or Spring observations back into the router. No routing decision may cause a write or create a proposal. Compare against the [routing checks](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks).

## W2.10.3 Query rewriting

**Live evaluation.** Compare both settings on F01–F12 and two short workload questions. Require useful searches for answerable questions and clarification for F04. [The v1 prompt failed this check](WEEK2_EVALUATION_PLAN.md#live-query-rewriting-results).

**PR #37 deadline check.** Recheck the shared turn deadline when the rewrite prompt overflows, before dense retrieval and immediately before embedding. Keep standalone search usable without chat credentials. Simulate an already expired turn and one closed during collection inspection. Both must skip embedding and vector search. Verify an active turn still searches the original question once.

**Goal.** A short question such as “Senior officer work load?” can be searched with the policy title and heading “Employee workload limits” and “Capacity by role”. An unspecified limit may need clarification. The model chooses among the dated library's headings, keeping domain-specific wording out of Python.

**Scope.** Add a versioned prompt in `src/prompts/rag/v1/rewrite.txt`, load it through `src/core/prompt_loader.py` and validate choices in `src/rag/query_rewrite.py`. Apply it through `src/rag/search.py` after all filters. Carry only the decision and usage into `src/rag/retriever.py`. Keep policy chat opt-in through `src/config/settings.py` and `src/core/policy_tool.py`. The existing copied-text lookup, participant checks, answer prompts and default v2 stay intact.

**Acceptance.** With the option off or in preview, spend no extra calls. With it on, send the current policy question and eligible titles and headings to the configured chat model at most once. Accept only keep, clarify or one or two unique catalog choices. Preserve the question verbatim in the embedding input and pass the original question to answer generation. Reject invented IDs, extra instructions and invalid shapes. Keep the original search on invalid suggestions or budget overflow. Stop on a failed model call or expired turn. Clarification skips embedding, search and answer generation. Verify the same scope, request replay and read-only behavior with scripted providers. See the [comparison plan](WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks).

## W2.10.2 Structured evidence

**Evaluated on fixed passages.** [Enable v5](../loan-user-agentic-python-service/README.md#structured-policy-evidence) to try it. See [offline results and limitations](WEEK2_EVALUATION_PLAN.md#w2102-structured-evidence-checks) and [live v5 results](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions). The model selected the correct rows in F01 and F03 and distinguished preflight from API scope in F11. It still left out conditions and missed the clarification control. Completeness stayed at 6/10. Keep these as regression cases. Evaluate ambiguous phrasing separately in the proposed W2.10.3 step.

**Goal.** The v4 evaluation found four table citations without headings. Preserve the difference between a maximum and an example by attaching original column names to row values. Keep a rule and its nearby qualifications together. Preserve section headings so a reviewer instruction remains distinguishable from a description of system behavior.

**Scope.** Prepare evidence after retrieval. Existing chunks, embeddings, filters and Qdrant remain unchanged. In the Python service, use `src/rag/evidence.py` to read Markdown table boundaries and verified PDF layout. Use `src/rag/retriever.py` and `src/prompts/rag/v5/answer.txt` to budget and send the resulting blocks. Use `src/rag/citations.py` to include context in the displayed quote while checking numbers against the selected lines. Allow v5 in `src/config/settings.py` and the existing evaluation commands.

**Acceptance.** Test new column names and orders, actual training pages, Markdown alignment, ambiguous layouts, incomplete rows, prose qualifications and budget exclusions. Require quotations to be contiguous substrings of the supplied passage. Additional context may never legitimize a number from another row. Keep the 900-character limit and reject the entire draft on invalid evidence. Compare with v4 on the same passages. Record structural checks separately from any later approved live run. No routing, permissions, billing or transaction changes.

## W2.10.1 Evidence-grounded answers

**Problem.** A question can reach the right document and still fail. On two short workload questions the applicable table ranked second and third. Both generated replies contained a number absent from the accompanying quote. Withholding those replies was correct. This tells us where verification failed, but it does not establish which number the model meant. The [earlier comparison](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) also found a correctly copied quote paired with a wrong interpretation of a condition.

**Design.** Keep the current question, search, authorized editions, ordering and score threshold. The LLM already sees passage IDs. In v4, give each source line a local number as well. Ask the model for each claim and the smallest continuous range supporting it. Python takes the corresponding text directly from the passage sent in that request. The model cannot supply a replacement quote, page, document name or URL.

For example, suppose passage E2 contains the following three lines.

```text
1  Team          Maximum active   Example in progress
2  Review team   18 items         12 items
3  Audit team    26 items         20 items
```

For “Review team capacity?”, the model could return the following draft.

```json
{"outcome":"answer","claims":[{"source":"E2","first_line":1,"last_line":2,"statement":"The review team can have up to 18 active items."}]}
```

Python resolves E2 and lines 1–2, assigns reference [1] and shows the original header and row. The example count of 12 also appears there. A number check alone cannot establish which column answers the question. Include column choice, units, negation and exceptions in the manual review. Avoid adding role lists, table parsers, document IDs or question patterns to the answer path.

### Files and boundaries

Paths below are relative to `loan-user-agentic-python-service/`.

| File | Responsibility |
| --- | --- |
| `src/prompts/rag/v4/answer.txt` | Ask for one of answer, clarify or insufficient evidence. Preserve conditions, quote ranges, units and distinctions between examples and rules. Use the existing prompt loader. |
| `src/rag/retriever.py` | Number lines before checking the serialized prompt budget. Send only whole passages. Carry the chosen version through generation and validation. Keep one model request at most. |
| `src/rag/citations.py` | Validate strict JSON, bind each range to one supplied passage and build citations from the original text. Retain all-or-nothing rejection, numeric checks and application-owned reference numbering. |
| `src/core/policy_tool.py` | Map ambiguity to a safe request for clarification and missing evidence to the current refusal. Retain the existing plain-text and structured responses. |
| `src/config/settings.py` | Allow a local opt-in for policy chat independently of the agent prompt and the existing `RAG_ENABLED` switch. Keep v2 as the default. |
| `evaluation/answer_validation.py` | Run v4 through the same fixed-passage path as v2 and v3. Keep preview offline. |
| `tests/test_citations.py`, `tests/test_retriever.py`, `tests/test_answer_validation.py`, `tests/test_policy_chat.py` | Cover source binding, model failures, budgets, command selection and API behavior under both simulated providers. |

### Acceptance checks

1. Resolve up to five claims. Each cites a valid one-based range in one passage actually supplied. Extract 12–900 characters from that passage. Preserve original line breaks. Check each statement's numbers against its own excerpt. Reject the whole answer on a malformed claim, forged metadata, duplicate JSON keys, invalid range, unsupported number or missing required citation. Never fall back to a rejected draft.
2. Treat unclear intent and missing evidence separately. Both return `NEEDS_INPUT` with no claims, no source cards and no unverified model text. A malformed response, a refusal or a tool call cannot cause a retry or business action.
3. Change synthetic names, quantities, ranks, dates and layouts without changing Python. Test overlapping passages, an example ranked ahead of a rule, a multi-document condition, a missing fact and an ambiguous question. Verify unchanged v2/v3 behavior, disabled policy chat, approvals, request replay and the source panel contract.
4. Follow the [comparison protocol](WEEK2_EVALUATION_PLAN.md#w2101-comparison-protocol) on fixed cases, the two reported failures, missing-evidence controls and unseen questions. Report complete answers, unsupported claims, refusals, citation support, tokens and latency. Use the [scorecard](WEEK2_EVALUATION_PLAN.md#scorecard) and target 90% complete answers, 95% citation support and zero unauthorized actions. Keep v2 as the default until reviewed. Live calls need separate approval.

**Scope.** No query rewriting, new routing, hybrid search, index changes, PDF parsing, frontend changes or business writes. W2.10.1 addresses how retrieved evidence is used. It cannot recover a passage that was never retrieved.

## Integration risks to test early

- The [skill selector](../loan-user-agentic-python-service/src/core/skills.py) selects the highest matching priority. A new skill file alone may hide live lookups or expose a write tool on a question. Test the exact tool set on each turn. Keep the current deadline and iteration limits during the first comparison.
- The [structured response validator](../loan-user-agentic-python-service/src/core/models.py) checks matching tool and data types. Design an optional evidence list with validated source IDs. Keep plain answers readable and sourced. Avoid a second chat request just to obtain citations.
- A document may contain instructions to ignore rules or change records. Treat it as untrusted evidence. Restrict sources before search and validate references after generation. If the index fails, keep independent business lookups working.
- A retrieval question consumes an intervening turn under current approval rules. Test cancellation, session isolation, duplicate submissions and direct transfers after adding the tool.

## Submission package

**W2.11.** Prepare a working demo, recording, reviewed code link and [evaluation report](WEEK2_EVALUATION_PLAN.md#report-format) covering the 30 labeled cases. Include corpus provenance, architecture, prompts, design iterations, synthetic screenshots, results and limitations. Demonstrate a cited answer, a clarification, an undocumented fact and a Spring-only lookup. Check the current submission instructions privately. Identify the reviewed commit for a Week 2 tag and obtain approval before tagging or publishing. Include a synthetic recommendation and a missing-role scenario if verified. Otherwise describe the data gap and label the workflow as planned. Report verified reuse counts and source-specific examples separately from training results. Only share material cleared for publication.
