# Working in Loan User Chatbot

This repository evolves a Week 1 cohort project one feature at a time. Read the [current implementation](docs/WEEK1_IMPLEMENTATION.md), [Phase 4 plan](docs/COHORT_ROADMAP.md) and [progress log](docs/IMPLEMENTATION_PROGRESS.md) before changing behavior. Preserve existing instructions and check for more specific guidance in the directories you touch.

## Scope and approval

- Follow the owner's current scope and implement one feature at a time. See the progress log for completed increments.
- Inspect the affected code, callers, tests and working tree first. Keep unrelated edits intact. After approval, implement one feature with automated regression tests, verify it on Windows and record evidence before moving on.
- Keep React, Spring Boot, in-memory H2, FastAPI, LangChain Classic `AgentExecutor` and OpenAI. Avoid unrelated rewrites. Keep RAG, MCP, LangGraph, Redis and AWS out of this phase.
- Follow the [root setup guide](README.md). Use the outer `loan-user-agentic-python-service/src` tree. The repeated project directory contains package markers only. Keep dependency declarations and lockfiles consistent if dependencies change.

## Contracts to preserve

- Dashboard reads go to Spring Boot. Chat uses a plain-text success response, optional UUID sessions and New Chat reset. Requests without a session are independent.
- Keep session history, pending transfers and per-turn tool state separate. Use prior turns for references. Read current facts from Spring Boot. Treat model output as untrusted input.
- Preserve the explicit and confirmed transfer paths, single-use next-turn approval, source OOO checks and backend transaction. Never infer approval from history or replay a write to recover an answer. Preserve manual API support for selected loans.
- Keep credentials in the local environment or ignored service `.env`. Never print, commit or paste secrets, live session IDs, personal records, raw model traffic or private logs. Use synthetic data and mocked network calls in tests. Keep services local.

## Windows verification

Run relevant checks from the repository root in PowerShell after setup. Use the service's virtual environment. Python tests use `unittest`. The frontend currently has lint and build scripts only for verification.

```powershell
Push-Location .\loan-user-agentic-python-service
try { .\.venv\Scripts\python.exe -m unittest discover -s tests -v } finally { Pop-Location }
mvn.cmd -f .\loan-user-backend-service\pom.xml test
npm.cmd --prefix .\loan-user-frontend run lint
npm.cmd --prefix .\loan-user-frontend run build
```

For [browser regression tests](docs/TESTING.md), use `.\Run-E2E-Tests.cmd` with `E2E_LIVE` unset. Run one suite at a time. Keep failure traces and reports local. For manual checks, `.\Start-Chatbot.cmd --no-browser` starts missing services. Run `.\Start-Chatbot.cmd --check` in another terminal. Health probes alone do not verify model calls or writes. Use the [sample scenarios](docs/WEEK1_IMPLEMENTATION.md#local-regression-scenarios) with disposable data. Report checks run, failures and anything skipped. Keep the baseline historical and update progress as features land.
