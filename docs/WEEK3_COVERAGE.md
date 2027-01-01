# Week 3 · Financial review project coverage

**January 1, 2027 · Python track · Project 3B.** The chatbot uses three specialists to extract a fictional application, check dated policies and recommend the next review action. A reviewer can [pause and return](W3.5.2_REVIEW.md) to [request a correction, accept the checked brief or escalate](W3.5.1_DEMO.md) in the current session. Recovery after a service restart remains open.

## What the project needs

| Capability | Current evidence | Remaining work |
| --- | --- | --- |
| 1. Extract terms | [Mistral extraction](../loan-user-agentic-python-service/src/review/extraction.py) finds fields in different layouts. The service verifies quotes and pages. Reviewers can resolve competing values. | Include one disputed field and its correction in the final walkthrough. |
| 2. Check the rules | The [policy specialist](../loan-user-agentic-python-service/src/review/policy.py) checks requirements, receipts, owner and target. [Dated retrieval](W3.3.2_DEMO.md) demonstrates a coverage gap. [Rule selection](W3.3.3_DEMO.md) cites conditions. [Verification](W3.3.4_DEMO.md) checks the sources. [Conflict handling](W3.3.5_DEMO.md) explains excluded rows and stops on ambiguous rules. | Evaluate the policy handoff cases against the full scorecard. |
| 3. Explain exceptions and summarize | The [Exception and Review Specialist](W3.4.1_DEMO.md) identifies missing receipts. The [calendar](W3.4.2_DEMO.md) explains documented holds. The [flag review](W3.4.3_DEMO.md) reconciles distinct IDs and highlights critical events. The [referral](W3.4.4_DEMO.md) explains which review role the full request and tier require. The [consolidated brief](W3.4.5_DEMO.md) presents a cited draft and next action. The [decision screen](W3.5.1_DEMO.md) records a confirmed choice on that version. | Demonstrate a durable pause and resume. |
| Orchestrate the specialists | The [supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) enforces transitions and budgets. The widget connects three separately consented specialist graphs to the same extraction and revision. A [review graph](../loan-user-agentic-python-service/src/review/human.py) waits for human confirmation on that evidence. | Add durable checkpoints and continuation across restarts. |
| Sample output | The [exception review](W3.4.1_EXCEPTION_EVIDENCE.pdf) compares a missing receipt with a provisional review date. The [hold review](W3.4.2_HOLDS_EVIDENCE.pdf) shows the date before and after a correction. The [flag review](W3.4.3_FLAGS_EVIDENCE.pdf) shows five assessments and their recovery. The [referral evidence](W3.4.4_REFERRAL_EVIDENCE.pdf) shows four roles and a withheld recommendation. The [verification PDF](W3.3.4_POLICY_EVIDENCE.pdf) shows the policy rows. The [worked brief](W3.4.5_DEMO.md) traces a correction and a critical exception. The [decision evidence](W3.5.1_REVIEWER_EVIDENCE.pdf) shows all three outcomes. | Select examples for the final report. |

## What the syllabus adds

The course presents several designs. The project uses LangChain and LangGraph. It does not require implementing every alternative.

| Theme | How to demonstrate it |
| --- | --- |
| Goals, observations and feedback | Show a file stopping for evidence, a reviewer correction and the revised result. Explain what the model chooses versus what the supervisor permits. |
| Architecture and planning | Draw the bounded workflow and compare it with a free-form tool loop, planning before execution and routing to specialist tools. The review uses explicit transitions. It does not rely on an LLM supervisor. |
| Tool use and state | Distinguish local PDF parsing, consented model calls, read-only policy lookup and response recovery. Session state is temporary. SQLite metrics do not resume a review. |
| Coordination | Show the approved inputs and validated outputs at each step, who owns the next decision, and how a changed answer invalidates a result. |
| Human oversight | The [live pause and resume evidence](W3.5.2_INTERRUPTS_EVIDENCE.pdf) shows a pending review reopened, corrected and accepted on a new version. Demonstrate blocked acceptance and explain why escalation needs separate human follow-up. A typed clarification alone cannot establish PDF evidence. |
| Cost, reliability and latency | Record end-to-end success, blocked unsupported claims, handoffs, elapsed time, calls and token usage. Show recovery after a lost response without repeating a paid call. Use the [30-case plan](WEEK3_EVALUATION_PLAN.md) and report failures separately. |
| MCP and A2A | Explain the difference between a shared tool interface and delegation to another service. The local graph needs neither protocol today. Revisit W3.9 and W3.12 when there is a second client or independent agent. |
| Memory, caching and advanced agents | Discuss working state versus durable preferences, consent, retention, isolation and cache invalidation. Replaying a verified revision differs from a semantic cache. Mem0, extra frameworks and an alternate no-code build are extensions. |

## Submission checklist

- [ ] **Working pipeline and sample report.** Show three distinct specialist outputs plus orchestration. Include a verified complete file and a defensible blocked case. Keep the application read-only.
- [ ] **Google Doc.** Explain the user problem, datasets and provenance, architecture, tools, state lifetime, human decisions, failure paths, representative AI coding prompts, revisions, measured results and lessons learned. Include the sample report and a diagram. Use only fictional case material.
- [ ] **Video of five minutes or less.** Introduce the goal, show the real application, explain how Codex helped build and test it, walk through the final brief and a failure or correction, and close with the main lesson. A narrated policy step alone covers only part of the project.
- [ ] **GitHub.** Link the tested Week 3 revision with setup and reproduction notes. Keep keys, voice samples, private course materials and runtime logs outside Git.
- [ ] **Delivery.** Verify the current cohort destination and deadlines before sharing. Confirm viewer access to the repository, video and document. Use the instructor-designated external submission form only after authorization.

The 30-case scorecard, durable resume and the specific milestone numbers are goals of [this implementation plan](WEEK3_IMPLEMENTATION_PLAN.md#implementation-sequence). Keep them separate from the course's basic deliverables. No submission or sharing change is part of this review.
