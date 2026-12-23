# Week 3 · Financial review project coverage

**December 23, 2026 · Python track · Project 3B.** The chatbot helps a loan processor check a fictional application against dated training rules, identify missing evidence and route uncertain cases to a person. Today it can produce a cited checklist. The final project needs a third specialist and a review brief that brings the whole case together.

## What the project needs

| Capability | Current evidence | Remaining work |
| --- | --- | --- |
| 1. Extract terms | [Mistral extraction](../loan-user-agentic-python-service/src/review/extraction.py) finds fields in different layouts. The service verifies quotes and pages. Reviewers can resolve competing values. | Include one disputed field and its correction in the final walkthrough. |
| 2. Check the rules | The [policy specialist](../loan-user-agentic-python-service/src/review/policy.py) checks requirements, receipts, owner and target. [Dated retrieval](W3.3.2_DEMO.md) demonstrates a coverage gap. [Rule selection](W3.3.3_DEMO.md) cites conditions. [Verification](W3.3.4_DEMO.md) checks the sources. [Conflict handling](W3.3.5_DEMO.md) explains excluded rows and stops on ambiguous rules. | Carry the verified finding or unresolved issue into the review brief in W3.4. |
| 3. Explain exceptions and summarize | The current output identifies missing receipts and conditions that require manual review. | Build a distinct **Exception and Review Specialist** in W3.4. Give it verified findings and deterministic calculations. Return a cited draft, unresolved issues and the next action. Keep loan decisions and writes outside its authority. |
| Orchestrate the specialists | The [supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) enforces allowed steps and budgets. The existing widget starts separate consented extraction and policy graphs. | Connect all three specialists through one revision-bound review. Test stop, correction, failure and continuation. The supervisor coordinates the specialists and does not count as the third one. |
| Sample output | The [live verification PDF](W3.3.4_POLICY_EVIDENCE.pdf) compares two versions of the same file and shows the policy rows. | Save a reproducible end-to-end brief with a reference to each source page, a justified exception or handoff, and the next action. |

## What the syllabus adds

The course presents several designs. The project uses LangChain and LangGraph. It does not require implementing every alternative.

| Theme | How to demonstrate it |
| --- | --- |
| Goals, observations and feedback | Show a file stopping for evidence, a reviewer correction and the revised result. Explain what the model chooses versus what the supervisor permits. |
| Architecture and planning | Draw the bounded workflow and compare it with a free-form tool loop, planning before execution and routing to specialist tools. The review uses explicit transitions. It does not rely on an LLM supervisor. |
| Tool use and state | Distinguish local PDF parsing, consented model calls, read-only policy lookup and response recovery. Session state is temporary. SQLite metrics do not resume a review. |
| Coordination | Show the approved inputs and validated outputs at each step, who owns the next decision, and how a changed answer invalidates a result. |
| Human oversight | W3.5 adds pause, checkpoint, correction, escalation and approval for the review itself. Distinguish a required decision from passive monitoring. A typed clarification alone cannot establish PDF evidence. |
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
