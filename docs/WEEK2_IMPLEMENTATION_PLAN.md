# Week 2 implementation plan

**2026-12-13 · W2.9 evidence display.** The widget uses one structured request. [Expandable source rows](../loan-user-frontend/src/components/PolicySources.tsx) show the document, version, section, optional page and supporting passage. [D24](DECISION_LOG.md#d24--use-one-structured-request-for-chat-and-evidence) records the API choice. W2.10 covers the evaluation report.

**2026-12-13 · W2.8 local integration.** [Read-only policy chat](../loan-user-agentic-python-service/README.md#read-only-policy-chat) is available behind `RAG_ENABLED`. The owner approved learning with dense retrieval and the default v2 prompt while quality work continues. Both experimental selectors reached [88.7% mean Recall@5](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording) on fresh wording and stay outside chat. Default enablement and production deployment remain deferred.

**2026-12-13 · W2.7.4 answer quality.** The [v3 comparison](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) found six complete answers and one material policy error in 15 cases. Keep v2 as the standalone default. The subsequent W2.8 decision permits local trials only.

## Project brief

Help loan operations staff answer reassignment and absence questions in the existing React chatbot using versioned operating guides. Target 95% of factual policy claims supported by the cited text and a 95th-percentile response time of at most 10 seconds. These are proposed engineering goals. See the [evaluation protocol](WEEK2_EVALUATION_PLAN.md) for how to measure them.

Adapt the enterprise policy Q&A use case. Use Python and the existing LangChain executor. Evaluate document splitting and ranking on a shared set of questions. Confirm the corpus and framework fit the current assignment before implementation. LangGraph would require a separate scope decision.

## Learning references

The [public course overview](https://maven.com/aishwarya-srinivasan/mastering-ai-agents) and [Session 1 examples](https://github.com/The-Gen-Academy/Mastering-Agentic-AI-Week2-Session1/tree/main/Week2-Session1) provide context. The notebooks cover basic RAG (`1_rag_pipeline.ipynb`), metadata filters (`2_metadata_filtering.ipynb`) and hybrid search (`3_hybrid_rag.ipynb`). The course knowledge base viewer suggests an optional way to compare search results. Keep restricted handouts and participant links out of the repository.

| Session 1 topic | Application exercise |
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
- Rebuild on an explicit local refresh after edits. A successful refresh must expose additions and retire deleted or superseded content from default answers before the next query. If refresh fails, report stale or unavailable evidence and withhold claims that depend on freshness.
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

## Integration risks to test early

- The [skill selector](../loan-user-agentic-python-service/src/core/skills.py) selects the highest matching priority. A new skill file alone may hide live lookups or expose a write tool on a question. Test the exact tool set on each turn. Keep the current deadline and iteration limits during the first comparison.
- The [structured response validator](../loan-user-agentic-python-service/src/core/models.py) checks matching tool and data types. Design an optional evidence list with validated source IDs. Keep plain answers readable and sourced. Avoid a second chat request just to obtain citations.
- A document may contain instructions to ignore rules or change records. Treat it as untrusted evidence. Restrict sources before search and validate references after generation. If the index fails, keep independent business lookups working.
- A retrieval question consumes an intervening turn under current approval rules. Test cancellation, session isolation, duplicate submissions and direct transfers after adding the tool.

## Submission package

Prepare a working demo, a recording, a link to the reviewed code revision and an evaluation report covering at least 15 questions with retrieval scores and failure analysis. Include corpus provenance, design choices, prompts, screenshots with synthetic data, changes tried and remaining limitations. Check the current cohort submission instructions privately before sharing anything.
