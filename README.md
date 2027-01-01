# Loan User Chatbot

**Loan User Chatbot shows how a LangChain agent turns a conversation into tool calls.** The Python service selects relevant skills for each message. OpenAI or Mistral chooses from the tools available for that request. LangChain runs the selected tool against the loan API and passes the result back to the model or directly to the user.

## Project guide

Week 1 runs locally on Windows with sample loans. Start with the [setup instructions](#first-run-on-windows) or the [browser tests](docs/TESTING.md). Week 2 adds [optional read-only policy chat](loan-user-agentic-python-service/README.md#read-only-policy-chat). It is disabled by default. Business tools still use live Spring Boot records.

The [financial document search](loan-user-agentic-python-service/README.md#financial-document-chat) is a separate, opt-in source choice inside the same chatbot. With Mistral configured and the reviewed index available, enable `FINANCIAL_CHAT_ENABLED=true` in the service's local `.env`, restart FastAPI and select a CFPB or archived VA source from **Chat source**. This mode quotes indexed passages and cannot access loan operations.

Enable [View retrieval details](loan-user-agentic-python-service/README.md#view-retrieval-details) to inspect the original ranking, model inputs, citations and timings below a document reply. Expanding a saved reply makes no new request.

Week 3 adds [Review file](loan-user-agentic-python-service/README.md#explicit-file-review) to the existing chatbot. Start FastAPI with `REVIEW_GRAPH_ENABLED=true` and [Mistral financial search](loan-user-agentic-python-service/README.md#financial-document-chat) enabled. Open **Loan assistant → Review file**, select a public source, enter a public question and choose **Start live review**. Each new review incurs provider usage. Four [offline examples](loan-user-agentic-python-service/README.md#scripted-file-review) remain available for local testing.

Expand **Supervisor decisions** under the result to see why the workflow selected each step. The [supervisor](docs/WEEK3_IMPLEMENTATION_PLAN.md#w314--supervisor-transitions) skips model assessment if the search is empty. It can request clarification or stop for manual review without taking any loan action.

Open **Validation checks** to see how many passages passed the source checks and how many supported the question. A review can pass every check and still report **Insufficient evidence**. Each new review starts with [its own working memory](docs/WEEK3_IMPLEMENTATION_PLAN.md#w315--shared-state-and-specialist-validation).

For a [local application check](loan-user-agentic-python-service/README.md#application-pdf-check), enable `REVIEW_GRAPH_ENABLED=true` and open **Loan assistant → Review file → Application PDF**. Use a fictional training PDF up to 5 MiB and 20 pages. Confirm the file and choose **Upload and validate**. The service flags unreadable pages without sending application data to a provider. Follow the [narrated demo](docs/W3.2.1_DEMO.md) to generate both samples and replace a scanned page.

With `LLM_PROVIDER=mistral`, a successful check offers **Extract fields with Mistral**. Confirm separately that Mistral may receive **all page text, including values**, from this fictional file. Each new extraction can make one paid call. Expand an [extracted field](loan-user-agentic-python-service/README.md#application-extraction) to inspect its quote and page. Try the [letter, table and conflicting-amount demo](docs/W3.2.2_DEMO.md).

In **Clarify application**, select a cited value for a conflict or supply a missing field. Choose **Leave open** if you need more evidence. The original quotes stay visible. [Reviewer answers](loan-user-agentic-python-service/README.md#application-clarification) stay in the local session, with no further model calls. Try the [two-file walkthrough](docs/W3.2.3_DEMO.md).

**Intake check** shows how many fields have PDF evidence. Open **Review field sources** to see the current values and pages. A typed answer can close a question while the file still needs evidence. Try the [three-file walkthrough](docs/W3.2.4_DEMO.md). **Ready for policy review** covers the displayed fields only.

When ready, open **Policy specialist**, confirm sharing the matched product and training clauses with Mistral, and choose **Run policy check**. **Why these policies apply** shows how the application date selects the checklist and the last required receipt selects the timing rule. Expand **Policy sources** to verify the product row. Missing receipts withhold timing. Uncovered dates require manual review.

Open **View rules** to see the required documents, any missing item and the pages supporting each condition. Once the final required receipt arrives, this panel shows day zero, how to count business days and when to pause. Expanding details makes no model calls. Try the [business-loan comparison](docs/W3.3.3_DEMO.md) or read the [three-page evidence PDF](docs/W3.3.3_POLICY_EVIDENCE.pdf).

Earlier examples cover [two dated home loans](docs/W3.3.2_DEMO.md) and [the initial business checklist](docs/W3.3.1_DEMO.md). See [Week 3 coverage](docs/WEEK3_COVERAGE.md) for remaining work.

When a previous policy gives a different target, open **Compare source rows**. For example, a home loan completed on December 9 uses the five-day rule. The panel shows when the seven-day rule expired and cites both pages. Overlapping dates or competing rows stop the check for human review. See the [two live examples](docs/W3.3.5_DEMO.md) and [screenshots](docs/W3.3.5_POLICY_EVIDENCE.pdf).

Choose **Verify policy** to check a saved finding against the current application evidence and a fresh read of the training policies, including any excluded row. The panel shows the receipts, pages, clause count and result. A verified request for a missing item still blocks timing. If the check fails, the panel hides the finding and offers a retry or a fresh intake check. See the [walkthrough](docs/W3.3.4_DEMO.md) and [live screenshots](docs/W3.3.4_POLICY_EVIDENCE.pdf).

**Recover policy result** reads the original response after an interrupted selection. **Verify again** repeats the source check. Both actions run without another model call. Build both services from the same checkout. The browser checks the [training manifest](loan-user-agentic-python-service/knowledge_base/manifest.json) and [reviewed clause text](loan-user-frontend/src/services/policySources.json). Follow the [update procedure](loan-user-agentic-python-service/README.md#policy-verification) when policies change.

After **Verify policy**, scroll to **Exception and review specialist**. Confirm sharing the required and reported document names and training rules with Mistral, then choose **Review exceptions**. The [walkthrough](docs/W3.4.1_DEMO.md) shows a missing cash-flow summary and a complete file with a provisional first review date. Open **Evidence for this draft** to check the receipts and source pages. A person must check original documents and holds. The chatbot cannot decide or assign a loan.

For a complete draft, choose **Add hold register** and attach a fictional register for that file. **Recalculate date** shows the original date, the revised calendar and the source page for each record. In the [documented holds walkthrough](docs/W3.4.2_DEMO.md), two entries for the same Friday move the review by one working day. A corrected half-day record restores the original date. The register stays local.

In **Exception flags**, choose **Add flag report** to check a dated fictional report for the same file. The [flag walkthrough](docs/W3.4.3_DEMO.md) explains why two mentions of one flag count once, how a verified closure changes the count and when to request a correction. The check runs locally and leaves the receipt calendar intact. Any critical report needs a human check, even if the count is missing.

Choose **View review brief** after reviewing exceptions to see the file, review date, missing receipts, holds, risk tier, suggested role and next action together. Open **Sources and calculations** to trace each finding to its page. The [brief walkthrough](docs/W3.4.5_DEMO.md) shows how a correction changes the date while preserving the supported referral. Opening the draft checks current evidence locally and makes no model call.

Choose **Review decision** inside the brief. When **LangGraph paused** appears, you can close the brief and return in the same chat. Reopen **View review brief → Review decision** to continue. Only a confirmed choice resumes the review. Changing the evidence requires a new review of that version. [Try the pause and return steps](docs/W3.5.2_REVIEW.md).

[Accept the checked brief, request a correction or escalate](docs/W3.5.1_DEMO.md), then confirm. Missing evidence or a critical exception blocks acceptance. A correction identifies which document to replace. Acceptance and escalation close only this review. The decision stays in the current session and makes no loan change or external notification.

Look for **Suggested reviewer** after reconciling a report. A USD 100,000 request at Standard tier goes to a loan officer for review. One open flag raises the minimum to senior loan officer. Open **Referral evidence** to compare the application page, flag report and review limits. The [referral walkthrough](docs/W3.4.4_DEMO.md) covers all four roles and a missing answer. The chatbot suggests a role only. It cannot assign the file or approve a loan.

| Question | Where to look |
| --- | --- |
| What are we building, and how does it work? | [Project vision and architecture](docs/PROJECT_VISION.md) · [Technology choices](docs/TECHNOLOGY_STACK.md) |
| What shipped and how was it verified? | [Implementation progress](docs/IMPLEMENTATION_PROGRESS.md) · [Original Week 1 snapshot](docs/WEEK1_IMPLEMENTATION.md) |
| Why did we choose this approach? | [Decision log](docs/DECISION_LOG.md) · [Brainstorming and open questions](docs/BRAINSTORMING.md) |
| How did Week 2 retrieval perform? | [Implementation plan](docs/WEEK2_IMPLEMENTATION_PLAN.md) · [Evaluation plan](docs/WEEK2_EVALUATION_PLAN.md) · [Financial comparison](docs/WEEK2_FINANCIAL_EVALUATION_REPORT.md) |
| What comes next? | [Cohort roadmap](docs/COHORT_ROADMAP.md) · [Week 3 loan file review plan](docs/WEEK3_IMPLEMENTATION_PLAN.md) · [30 scenarios and business pilot](docs/WEEK3_EVALUATION_PLAN.md) |
| What would block a deployment? | [Production readiness](docs/PRODUCTION_READINESS.md) |
| How should a contributor or coding assistant work here? | [Repository instructions](AGENTS.md) |

## From a follow-up question to a tool call

1. **Is Alex out of the office?**
2. **How many loans does he have?**

For the first question, the agent calls `check_user_ooo`. Once the API verifies Alex, the session can retain that username even when the original exchange drops out of the prompt. For the second question, the agent resolves **he** to **Alex** and uses `check_user_loans` to fetch a current count. [Session context](loan-user-agentic-python-service/README.md#session-context) explains what is remembered and when it is cleared.

## LangChain features used in this project

| Feature | How the chatbot uses it |
| --- | --- |
| [Versioned prompts](loan-user-agentic-python-service/README.md#prompt-versions) | The agent and four extraction tools share a prompt version, defaulting to `v1`. LangChain inserts the current message, recent history and tool results at runtime. |
| [Conversation memory](loan-user-agentic-python-service/src/core/memory.py) | `InMemoryChatMessageHistory` keeps the last 10 exchanges per session so follow-ups can refer to people mentioned earlier. |
| [Model integration](loan-user-agentic-python-service/src/core/llm_factory.py) | `ChatOpenAI` connects to OpenAI or Mistral's compatible endpoint. The same client helps tools extract usernames and requested status changes from natural language. |
| [Custom tools and tool binding](loan-user-agentic-python-service/src/core/tools.py) | Each tool extends `BaseTool`. The agent uses `convert_to_openai_tool` and `llm.bind` to tell the model what each tool does and which inputs it accepts. |
| [Agent execution](loan-user-agentic-python-service/src/core/agent.py) | LangChain Classic's `AgentExecutor` runs one tool at a time. The agent pairs each result with its tool call so the model can decide whether to request another action or answer the user. |

The default is OpenAI with `gpt-5.6-terra`. Mistral defaults to `mistral-small-latest`. See [provider settings](loan-user-agentic-python-service/README.md#choose-a-provider) for model overrides.

## Agent skills

The [skill loader](loan-user-agentic-python-service/src/core/skills.py) discovers local instructions when Python starts. A conversation can move from checking availability to counting loans and then requesting a reassignment. The model receives only the matching skill instructions and tool schemas for each turn. User count remains available independently.

| Example | Skill |
| --- | --- |
| Is Alex out of office? | [OOO management](loan-user-agentic-python-service/src/skills/ooo-management/SKILL.md) |
| How many loans does he have? | [Loan analysis](loan-user-agentic-python-service/src/skills/loan-analysis/SKILL.md) |
| Transfer his loans to Linda. | [Loan reassignment](loan-user-agentic-python-service/src/skills/loan-reassignment/SKILL.md) |

See [how skills are selected](loan-user-agentic-python-service/README.md#agent-skills) for the supported wording, tool restrictions and how to add a skill.

## The five custom tools

These five business tools are available without an index. When enabled, the separate `search_loan_policies` tool answers training questions such as **Which desk handles coverage questions?** with numbered sources. A policy answer cannot move loans or create a proposal.

| Tool | Example request | Action |
| --- | --- | --- |
| `get_user_count` | How many users are there? | Reads the total user count. |
| `check_user_ooo` | Is Alex out of the office? | Checks Alex's out-of-office (OOO) status. |
| `check_user_loans` | How many loans does he have? | Fetches the loan count for the user identified from context. |
| `set_user_ooo` | Mark Brian as available. | Updates Brian's OOO status. |
| `transfer_loan` | Transfer all loans from Alex to Linda. | Checks that Alex is out of office and has loans before reassigning them to Linda. |

If you say **"Transfer his loans to Linda"** after discussing Alex, the chatbot asks you to confirm the names before moving any loans. A fully specified transfer can run immediately. **New Chat** clears the conversation and cancels any pending transfer.

## Structured chat responses

The widget sends each submission once to `POST /api/v1/process/structured`. With [policy chat enabled](loan-user-agentic-python-service/README.md#read-only-policy-chat), ask **Which desk handles coverage questions?** and expand the numbered entry under **Policy sources** to read the supporting quote. The original `POST /api/v1/process` remains available to plain-text clients. See the [response contract](loan-user-agentic-python-service/README.md#structured-chat-responses).

## Token usage per request

Open the [local API docs](http://localhost:8000/docs) and submit a loan lookup to `POST /api/v1/process/structured`. The `metadata` field shows how many times the model ran and how many input and output tokens it reported. Check [usage status](loan-user-agentic-python-service/README.md#token-usage) before interpreting incomplete counts.

## Estimated AI cost

Check `metadata.estimated_cost_usd` and `metadata.cost_status` in the structured API. Plain-text clients can inspect the `X-AI-Cost-Status` and `X-AI-Estimated-Cost-Usd` headers. [Pricing and examples](loan-user-agentic-python-service/README.md#estimated-cost-per-request) explain which models are covered and when a price is unavailable.

## Local AI metrics

The Python service saves request measurements in `loan-user-agentic-python-service/var/metrics.sqlite3`. They survive restarts and **New Chat**. The file is separate from the Spring H2 database. See [how to inspect recent requests in PowerShell](loan-user-agentic-python-service/README.md#local-sqlite-metrics).

Open [AI Metrics](http://localhost:3001/metrics) in the sidebar to filter by provider and see totals update after chat requests. If the Python service was started before Phase 2.6, restart it to load the summary endpoint.

Open the [AI metrics summary](http://127.0.0.1:8000/api/v1/metrics/summary) to view aggregate usage, estimated cost and latency. The [API guide](loan-user-agentic-python-service/README.md#metrics-summary-api) explains provider filtering and missing totals.

## Chat request timing

The structured response includes `latency_ms`, `model_latency_ms`, `tool_latency_ms` and `tool_calls`. In the browser, select `structured` under **Network** and inspect `metadata` in **Response**. Use [request timing](loan-user-agentic-python-service/README.md#request-timing) to interpret overlapping model and tool work.

## Handling slow requests

Chat requests have a 60-second deadline by default. Temporary lookup failures can retry automatically. If confirmation of a change is lost, check the current assignments or availability before submitting again. See [timeouts and retries](loan-user-agentic-python-service/README.md#timeouts-and-retries) for configuration.

## Recovering a lost chat reply

If the browser loses a reply, check current records and use **Retry last message** to recover the result. The widget reuses the original request ID. Sending the same words again with **Send** creates a new request. Each transfer proposal and its approval share one operation ID.

The [chat service](loan-user-agentic-python-service/README.md#duplicate-requests) keeps recent replies in memory. The [Spring backend](loan-user-backend-service/README.md#duplicate-write-protection) protects successful keyed changes for one hour while its local H2 database is running. Restarting the backend loses this protection.

## Running the project

Moving from Windows to macOS? Follow the [MacBook restore and startup guide](MACBOOK_SETUP.md).

The [Python chatbot](loan-user-agentic-python-service/README.md) exposes the LangChain agent through FastAPI. The [React dashboard](loan-user-frontend/README.md) provides the chat window, and the [Spring Boot API](loan-user-backend-service/README.md) stores users and loans in H2.

[Chatbot health](http://localhost:8000/health) / [Dashboard](http://localhost:3001/) / [Backend user count](http://localhost:8080/api/users/count)

### First run on Windows

Clone this repository once. Each application uses its own dependency manager.

Install Node.js with npm, JDK 21, Maven, and uv. Make sure Java and Maven are on PATH or set JAVA_HOME and add Maven to PATH.
Run these commands in PowerShell from the repository root.

```powershell
npm.cmd ci --prefix .\loan-user-frontend
Push-Location .\loan-user-agentic-python-service
uv venv --python 3.11
uv pip install -r requirements.txt
Pop-Location
.\Start-Chatbot.cmd
```

To start with Mistral, use `.\Start-Chatbot.cmd --provider mistral` in place of the last command. Use `--provider openai` to switch back. Stop any running Python chatbot first because the launcher reuses healthy services. The launcher prompts privately for the selected provider's key unless configured in the environment or the Python service's ignored `.env` file. Never commit credentials.

To save settings between runs, follow the [Python service setup](loan-user-agentic-python-service/README.md#optional-local-settings) and copy the [environment template](loan-user-agentic-python-service/.env.example) to a private `.env`. The template covers both chat providers, Mistral embeddings and Qdrant Cloud.

### Browser tests on Windows

Run `.\Run-E2E-Tests.cmd` from the repository root after installing the application dependencies. Playwright opens headless Microsoft Edge, starts isolated test services and uses scripted Mistral responses by default. No API key is required. Add `--headed` to watch the browser. See [E2E testing](docs/TESTING.md) for OpenAI mode, reports and the optional live check.

### Daily use

Double-click Start-Chatbot.cmd to start missing services and open http://localhost:3001/.
Run `.\Start-Chatbot.cmd --check` to check the services without starting them.
Use `.\Start-Chatbot.cmd --no-browser` to skip opening a tab.

Keep the launcher open and press Ctrl+C to stop the services it started. Existing services stay under their original launchers.
The backend uses an in-memory H2 database. Restarting it resets the data.

The launcher writes backend.log, chatbot.log and frontend.log here for services it starts.
Python also writes loan_service_debug.log inside its own folder. Logs can contain user data. Keep them local.
