# Technology stack

The first table describes Week 1 at `20104c8`. Later sections describe experiments. The [Windows setup guide](../README.md#first-run-on-windows) remains sufficient for the current application.

## In use

| Responsibility | Implementation | Operational consequence |
| --- | --- | --- |
| Web client | [React, TypeScript, Vite](../loan-user-frontend/package.json) on 3001 | Dashboard reads go to Spring. Chat and AI metrics go to Python. |
| Business API | [Java 21, Spring Boot and JPA](../loan-user-backend-service/pom.xml) on 8080 | H2 holds sample users, loan ownership and write receipts in memory. Restarting resets them. |
| Agent | [Python service](../loan-user-agentic-python-service/pyproject.toml) on 8000 with FastAPI and LangChain Classic | The executor runs tools one at a time. Local prompts and skill files guide selection. |
| Model access | [Shared client factory](../loan-user-agentic-python-service/src/core/llm_factory.py) for OpenAI and Mistral | Select a provider at startup. Use its key only. Check actual tool support and usage reporting with each provider. |
| State and measurement | Process-local [chat memory](../loan-user-agentic-python-service/src/core/memory.py) and [SQLite metrics](../loan-user-agentic-python-service/src/core/metrics_store.py) | Restarting Python loses conversations and approvals. Stored measurements survive. |
| Verification | Python unittest, Spring tests, frontend lint/build and [Playwright in Edge](TESTING.md) | The browser suite uses real local services and simulated provider responses by default. |

## Retrieval experiments

**Cohort trial.** [Qdrant Cloud](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-qdrant-cloud-on-windows) is the first hosted vector store. Use the [same evaluation cases](WEEK2_EVALUATION_PLAN.md) before selecting a production service. The default Week 1 path should work with retrieval disabled.

| Candidate | Why consider it | What would change the choice |
| --- | --- | --- |
| Qdrant Cloud | Exercise the managed REST API through the existing HTTPX dependency without a local database server | Verify availability, retention, backup and cost for the intended environment. |
| Qdrant Server on loopback with a persistent Docker volume | Alternative if documents must remain local | Test Windows installation, restart persistence, cleanup, backup and recovery. Embedded local mode is an alternative for small experiments. |
| PostgreSQL with pgvector | Could consolidate operations if the business database later moves to PostgreSQL | Compare filtered search performance and administrative effort at realistic volume. |
| FAISS or Chroma | Useful local alternatives for a small collection | Account for source tracking, metadata filtering, persistence and service operations in the comparison. |
| Managed service such as Pinecone | Could reduce infrastructure work | Requires a cost, privacy, data location and portability review before sending content. |
| Local sentence embeddings such as `all-MiniLM-L6-v2` or hosted Mistral embeddings | Compare offline operation after model download with a hosted API | Check model input limits, truncation, quality, model license, hardware, data handling and cost. |
| Local `rank-bm25` and LangChain Classic [EnsembleRetriever](https://reference.langchain.com/python/langchain-classic/retrievers/ensemble/EnsembleRetriever) | W2.7 uses keyword matches and combines ranks by chunk ID through reciprocal rank fusion. | [Hybrid results](WEEK2_EVALUATION_PLAN.md#hybrid-retrieval-comparison) established the comparison baseline. |
| MiniLM cross-encoder | [Optional CPU evaluation](WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-reranking-on-windows) uses ONNX Runtime 1.23.2 and tokenizers 0.22.1 in a temporary uv environment. | [Reranking](WEEK2_EVALUATION_PLAN.md#candidate-depth-and-reranking) reached 75.1% mean Recall@5. Keep it outside the application. |
| Local rule selection | Reorder eligible passages after MiniLM using reviewed manual structure, inline references and section openings. No new model or index. | [Wording validation](WEEK2_EVALUATION_PLAN.md#rule-selection-and-wording-validation) exposed sensitivity to how questions are phrased. Review section roles before applying to other collections. |

Keep embedding configuration independent of answer generation. Record model revision, vector dimension, distance metric, normalization and chunking version with each index. A generation-only provider switch can reuse a compatible index. Rebuild into a separate index when the embedding space changes, even if dimensions match. Validate before switching and retain a rollback option.

## Optional services and credits

| Opportunity | Intended use | Boundary |
| --- | --- | --- |
| Mistral | Existing generation path and the [W2.4.1 embedding trial](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-mistral-embeddings-on-windows) | Account for generation and embedding costs separately. |
| OpenRouter | Compare tool calling across models through an optional provider | Check endpoint compatibility, routing, usage reporting, retention and spend before adoption. |
| Langfuse | Compare sanitized traces and evaluation runs with the existing metrics dashboard | Keep tracing optional. Test redaction, sampling, retention and behavior during outages. |

Promotional access can expire. Keep claim links, codes, credit balances, renewal terms and account details private. Verify current billing and expiry in the provider account before an experiment. No trial or subscription is necessary to run offline tests. The embedding preview does not redeem credits or submit text. The optional live command uses the existing Mistral account.

## Planned knowledge base refresh

[W2.10.5.1B](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051b-incremental-embedding-and-indexing) keeps Mistral and Qdrant. Use Python SHA-256 fingerprints, validated local snapshots and a staged collection to reuse compatible embeddings. Check Qdrant storage headroom before staging. [W2.10.5.1C](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration) adds reviewed PDF sections and regulatory HTML to the plan. Evaluate HTML parsing on saved fixtures before choosing a dependency. No new database or background service is planned.

## LangGraph foundation

[W3.1.5](WEEK3_IMPLEMENTATION_PLAN.md#w315--shared-state-and-specialist-validation) uses the existing Pydantic dependency for frozen specialist inputs and outputs, with strict field types and unknown fields rejected. LangGraph carries the working state for each run. The [widget](../loan-user-frontend/src/services/review.ts) cross-checks the returned validation summary against the path, usage and displayed evidence.

[W3.1.2](WEEK3_IMPLEMENTATION_PLAN.md#w312--langgraph-foundation) uses LangGraph 1.3.5 alongside LangChain Classic 1.1.0, Core 1.9.4 and Pydantic 2.14.4. The [scripted graph](../loan-user-agentic-python-service/src/review/graph.py) uses conditional edges, a two-attempt policy limit and a separate execution limit. The LangSmith tracing context disables remote tracing during local runs. The existing agent keeps its tools. [Officer coverage](WEEK2_REASSIGNMENT_PLAN.md) remains deferred.

[W3.1.3](WEEK3_IMPLEMENTATION_PLAN.md#w313--explicit-workflow-routing) adds a [public review panel](../loan-user-frontend/src/components/EvidenceReview.tsx) and a [FastAPI router](../loan-user-agentic-python-service/src/api/review.py). The [live graph](../loan-user-agentic-python-service/src/review/evidence.py) uses the existing Mistral embedding, Qdrant and evidence classifier. Review and chat share a session lock and use separate in-memory results. The UI checks the source, request ID, citations and sequence of steps before displaying a result.

[W3.1.4](WEEK3_IMPLEMENTATION_PLAN.md#w314--supervisor-transitions) shares a [deterministic supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) between the two LangGraph workflows. It checks the last observation, attempt number, step and call budgets and the turn deadline. Each workflow has its own permitted nodes and terminal edges. No new dependency is required.

See [production readiness](PRODUCTION_READINESS.md) for possible deployment components. MCP, Redis and AWS remain outside the current implementation scope.
