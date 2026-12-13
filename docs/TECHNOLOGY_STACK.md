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
| BM25 keyword search and reciprocal rank fusion (RRF) | Exact IDs may be missed by semantic search. RRF combines ranked lists without equating their raw scores. | Compare lexical, dense and fused rankings. Introduce a cross-encoder reranker only if improved evidence selection warrants its latency. |

Keep embedding configuration independent of answer generation. Record model revision, vector dimension, distance metric, normalization and chunking version with each index. A generation-only provider switch can reuse a compatible index. Rebuild into a separate index when the embedding space changes, even if dimensions match. Validate before switching and retain a rollback option.

## Optional services and credits

| Opportunity | Intended use | Boundary |
| --- | --- | --- |
| Mistral | Existing generation path and the [W2.4.1 embedding trial](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-mistral-embeddings-on-windows) | Account for generation and embedding costs separately. |
| OpenRouter | Compare tool calling across models through an optional provider | Check endpoint compatibility, routing, usage reporting, retention and spend before adoption. |
| Langfuse | Compare sanitized traces and evaluation runs with the existing metrics dashboard | Keep tracing optional. Test redaction, sampling, retention and behavior during outages. |

Promotional access can expire. Keep claim links, codes, credit balances, renewal terms and account details private. Verify current billing and expiry in the provider account before an experiment. No trial or subscription is necessary to run offline tests. The embedding preview does not redeem credits or submit text. The optional live command uses the existing Mistral account.

See [production readiness](PRODUCTION_READINESS.md) for possible deployment components. LangGraph, MCP, Redis and AWS remain outside the current implementation scope.
