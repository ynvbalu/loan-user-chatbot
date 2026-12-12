# Week 1 implementation

Snapshot of [loan-user-chatbot](https://github.com/ynvbalu/loan-user-chatbot) at `057e584`, the starting point for Phase 4. This is a source review. The [progress log](IMPLEMENTATION_PROGRESS.md) distinguishes inspection from test results.

## Request paths

| Layer | Local entry point | Responsibility |
| --- | --- | --- |
| Windows | [Start-Chatbot.cmd](../Start-Chatbot.cmd) and [launch.py](../launch.py) | Use the Python virtual environment, check ports, start missing processes and stop processes started by this launcher. |
| React, TypeScript, Vite | [App.tsx](../loan-user-frontend/src/App.tsx) on 3001 | Dashboard, user and loan lists and detail pages. Redux slices use [Axios](../loan-user-frontend/src/services/api.ts) to reach Java directly. The LoanTransfer page has no route. |
| Chat widget | [ChatbotWidget.tsx](../loan-user-frontend/src/components/ChatbotWidget.tsx) | Sends the current message and UUID via fetch to Python. Refreshes loan and user lists after a successful response. |
| FastAPI | [main.py](../loan-user-agentic-python-service/src/main.py) on 8000 | Exposes health, API docs and chat. [Routes](../loan-user-agentic-python-service/src/api/routes.py) coordinate session state, confirmations and the shared executor. |
| Spring Boot, Java 21 | [Controllers](../loan-user-backend-service/src/main/java/com/loan/controller) on 8080 | User and loan CRUD, counts, existence checks, ownership queries, out-of-office (OOO) status and reassignment. JPA persists to in-memory H2. |

The [seed data](../loan-user-backend-service/src/main/java/com/loan/config/DataInitializer.java) gives ALEX, LINDA, BRIAN and SOPHIA two loans each. ALEX and SOPHIA start OOO. Restarting Java resets records. Restarting Python clears sessions independently. The widget can still display a cached conversation after either restart.

## Chat contract and state

- `POST /api/v1/process` accepts JSON with `text` (1–4,000 characters, blank rejected) and optional `session_id` (UUID). Success returns plain text. Invalid input yields 422, unavailable session capacity 503, executor failure 500 and missing usable output 502. Some tool failures arrive as ordinary text.
- The widget saves up to 20 messages and a random UUID in tab `sessionStorage`, restoring entries under an hour old. New Chat rotates the UUID, clears the view and requests `DELETE /api/v1/sessions/{session_id}` (204). If deletion fails, the old server state may remain.
- [memory.py](../loan-user-agentic-python-service/src/core/memory.py) holds up to 256 sessions in one process. A per-session async lock serializes turns. Lookup prunes unlocked sessions after one idle hour and can evict the least recently used unlocked session at capacity. Without a UUID each request has fresh state.
- Each conversation retains ten complete question/answer pairs plus a separate pending transfer. A `ContextVar` holds the current original text and proposed transfer during agent execution. The tool scratchpad stays within the invocation. There is no token budget or structured store of resolved business references.

## What the model can do

[agent.py](../loan-user-agentic-python-service/src/core/agent.py) builds a system prompt, optional history, current input and tool scratchpad. The model is selected through [settings.py](../loan-user-agentic-python-service/src/config/settings.py) and `OPENAI_MODEL`. Older GPT-3.5 descriptions in service metadata and notes are stale. The executor disables parallel calls, parses one action at a time, handles parsing errors and caps iterations at three. If final text is blank, the route can return a nonempty tool observation without repeating the action.

[tools.py](../loan-user-agentic-python-service/src/core/tools.py) binds five tools. All except the count tool use a further model call to extract JSON. Paths below are relative to Spring Boot's `/api`.

| Tool | Backend calls | Current boundary |
| --- | --- | --- |
| `get_user_count` | GET `/users/count` | Total users |
| `check_user_ooo` | GET `/users/username/{name}` | Reports availability from the user record |
| `check_user_loans` | GET `/loans/username/{name}/has-loans` | Presence and count. An unknown name can also return zero because the controller counts matching loans. |
| `set_user_ooo` | PUT `/users/username/{name}/ooo` | Sets availability. The prompt requests explicit intent. Missing extracted status currently defaults to false. |
| `transfer_loan` | GET `/users/username/{name}/ooo`, GET loan presence, POST `/loans/transfer` | Reassigns all loans. The transfer tool returns directly. |

### Approval and ownership

1. A command matching the explicit transfer pattern with both extracted names can run immediately. Equal names are rejected. Other resolved transfers produce a proposal. Without a session the caller must supply an explicit command.
2. Only the next message in that session can confirm, within 300 seconds. The route consumes the proposal before acting. Cancellation, an unrelated turn or reset discards it. Confirmation uses the saved names without another model extraction.
3. Python requires true OOO and loan presence, then sends `requireSourceOoo=true`. [LoanServiceImpl.java](../loan-user-backend-service/src/main/java/com/loan/service/impl/LoanServiceImpl.java) rechecks OOO when requested within the transfer transaction. Manual callers can omit that flag. Empty or omitted `loanIds` means all loans. Selected IDs must exist and belong to the source before any ownership changes.

## Local regression scenarios

Use the [Windows setup](../README.md#first-run-on-windows) with fresh sample data. Live chat invokes OpenAI. Run independent scenarios against their stated starting conditions.

| Scenario | Expected observation |
| --- | --- |
| Ask whether ALEX is OOO, then ask how many loans he has | OOO and two loans, with a fresh loan lookup |
| Request an inferred transfer to LINDA, then cancel | Both owners retain two loans. A later Yes cannot execute it. |
| Start a new proposal and use New Chat | The new session cannot confirm the old proposal. |
| Confirm a fresh ALEX to LINDA proposal once | ALEX has zero and LINDA four. Repeating Yes causes no transfer. |
| Request an explicit transfer from in-office LINDA | Rejected without changing assignments |

## Remaining gaps

System and extraction prompts are inline. Tool registration is static and there are no application skill files. Transfer HTTP calls set a ten-second timeout each. Other Python backend requests lack explicit timeouts, and model timeout and retry behavior rely on client defaults. There is no end-to-end deadline or operation key for repeated writes. Debug logging can include inputs and model output. Session UUIDs provide continuity without authenticated identity. The local H2 console, permissive FastAPI CORS and process-local state limit deployment readiness.

See the [roadmap](COHORT_ROADMAP.md) for proposed changes and the [test inventory](IMPLEMENTATION_PROGRESS.md#existing-automated-coverage) for coverage.
