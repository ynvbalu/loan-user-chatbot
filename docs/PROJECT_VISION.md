# Loan operations assistant

A loan operations employee covering for an absent colleague needs three things. Who is out today? Which loans need coverage? What can I do about them? This project uses that workflow to learn how an AI agent can look up current facts, explain a rule and carry out a permitted action.

The six-week goal is a single application that can demonstrate those steps end to end. The current application runs locally on Windows and macOS with synthetic users and loans. It has no underwriting or money movement capability. Keep real customer data out of the demo.

## Follow one conversation

| Employee message | Expected behavior | Status |
| --- | --- | --- |
| Is Alex out of office? | Look up Alex in Spring Boot. Remember the verified username in this chat. | Week 1 |
| How many loans does he have? | Resolve the reference and read the current count. A fresh sample database gives Alex two loans. | Week 1 |
| Transfer his loans to Linda. | Show the resolved source and destination. Wait for the next reply in this session. | Week 1 |
| Yes | Consume the proposal once. Check current eligibility and request the transfer through Spring. | Week 1 |
| What rule applies when a loan owner is away? | Select a training policy search. Cite the applicable version and section or explain missing evidence. | [Week 2 · Opt-in policy chat](../loan-user-agentic-python-service/README.md#read-only-policy-chat) |
| Given that rule, could Alex's loans go to Linda? | Combine policy evidence and fresh read-only facts. Explain any missing conditions. Leave ownership unchanged. | Proposed coverage check |
| How does the historical VA absence procedure differ from our training policy? | Look up each source separately in Week 2. A combined, cited comparison remains a proposal. | [Week 2 · Separate searches](../loan-user-agentic-python-service/README.md#financial-document-chat) |
| Alex is away. Who could take all his loans? | Compare available officers against verified workload limits, explain gaps and cite the rules. Make no transfer proposal. | [W3.8 · Deferred](WEEK3_IMPLEMENTATION_PLAN.md#follow-up-work) |

Run the last example on fresh data or expect different facts after the transfer. See [manual scenarios](WEEK1_IMPLEMENTATION.md#local-regression-scenarios). A direct, fully specified command such as **Transfer all loans from Alex to Linda** can execute immediately. Use a question for advice.

## How a message becomes an action today

```mermaid
flowchart LR
    UI[React dashboard] -->|User and loan reads| API[Spring Boot]
    UI -->|Chat text and request identifiers| Chat[FastAPI]
    Chat --> Agent[LangChain AgentExecutor]
    Agent <-->|Select a tool and interpret results| Model[OpenAI or Mistral]
    Agent --> Tools[Validated Python tools]
    Tools -->|Business requests| API
    API --> DB[(In-memory H2)]
    Chat --> Metrics[(Local SQLite metrics)]
    UI -->|Metrics summary| Chat
```

1. [Routes](../loan-user-agentic-python-service/src/api/routes.py) separate a confirmation or replay from a new model request. [Memory](../loan-user-agentic-python-service/src/core/memory.py) keeps pending transfers separate from the transcript. A proposal expires after 300 seconds, an intervening turn, cancellation or reset.
2. The [skill selector](../loan-user-agentic-python-service/src/core/skills.py) matches phrases and priority. The [agent](../loan-user-agentic-python-service/src/core/agent.py) supplies the allowed tool descriptions, current prompt and budgeted history. The model chooses a tool and can rewrite a follow-up as a self-contained request.
3. Four of the [five tools](../README.md#the-five-custom-tools) use another model call to extract fields. [Tool code](../loan-user-agentic-python-service/src/core/tools.py) validates the fields and checks write intent against the employee's original words. A model's rewritten command cannot expand a selected-loan request to all loans.
4. [Spring Boot](../loan-user-backend-service/src/main/java/com/loan/service/impl/LoanServiceImpl.java) owns the transaction. The chat path requests a fresh out-of-office check inside the transaction. Losing a reply can leave the outcome uncertain. Use [the original request ID](../README.md#recovering-a-lost-chat-reply) for recovery.
5. The widget displays text. API clients can also inspect a [structured result](../README.md#structured-chat-responses). The metrics page shows usage, cost coverage and latency across requests.

## Proposed Week 3 business outcome

A processor reviewing a business loan needs a clear answer to two questions. What is missing, and when does the review clock start? In the [proposed file review](WEEK3_IMPLEMENTATION_PLAN.md#worked-example), the same chatbot asks for a missing cash-flow summary, resumes when it arrives and explains how a documented hold changes the due date. A reviewer checks the cited brief and can correct it or escalate. No credit decision or loan transfer follows from accepting that brief.

The [business pilot](WEEK3_EVALUATION_PLAN.md#business-pilot) will compare staff time, missed exceptions and rework against manual review. Any expected capacity gain is a hypothesis until measured.

## Week 2 demonstration

Ask the same question before and after a policy revision. A successful Week 2 demo identifies the applicable version, shows the supporting passage and declines to invent an answer when that passage is absent. A separate explicit business command must still pass the existing checks.

Use the [roadmap](COHORT_ROADMAP.md) for sequencing, the [evaluation plan](WEEK2_EVALUATION_PLAN.md) for measurement and the [deployment checklist](PRODUCTION_READINESS.md) for the conditions that would allow wider use.
