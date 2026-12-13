# Production readiness

**2026-12-13 · Week 1 baseline · Local demo only.** Keep the services local and use synthetic data. The existing build, working model integrations and test history are useful starting points. Public access, live loan records and production credentials require a separate review.

## Why deployment waits

The immediate learning goal is retrieval and evidence quality. Continue testing, protecting secrets and isolating configuration during Weeks 1–4. Revisit a controlled staging environment in Week 5. Treat Week 6 as a possible release review. These are engineering proposals, independent of the official course schedule.

## Open release checks

| Area | Evidence or current gap | Demonstration required before release |
| --- | --- | --- |
| Identity and permissions | A session UUID identifies a conversation. The business and AI endpoints need authenticated authorization. | Enforce identity, roles and record access on the server. Test cross-user reads, writes, session reset and metrics access, including direct API calls. |
| Business controls | [Spring's transfer check](../loan-user-backend-service/src/main/java/com/loan/service/impl/LoanServiceImpl.java) depends on `requireSourceOoo`. Manual clients can omit it. | Define who can use exceptions. Enforce rules independently of the client flag, preserve permitted selected-ID operations and audit changes. |
| Durable data | [Spring settings](../loan-user-backend-service/src/main/resources/application.properties) use in-memory H2 and automatic schema updates. Receipts disappear on restart. | Evaluate PostgreSQL and Flyway. Separate demo seeding, test migration, restart with data intact, restore a backup and replay a keyed write safely. |
| Session consistency | Python stores approvals, references and reply history per process. SQLite stores local measurements. | Verify safe expiry and single use across restarts and replicas. Decide on shared storage and a metrics retention plan before scaling. |
| Exposure and secrets | [FastAPI](../loan-user-agentic-python-service/src/main.py) allows wildcard origins. Spring enables the H2 console and SQL logging. | Use a production configuration with restricted origins, TLS, private service networking, secret rotation, sanitized logs and development consoles disabled. Test denied access. |
| AI usage and data | Requests can create provider charges. Model inputs and external traces could contain sensitive text. | Approve providers and data flows. Enforce quotas, request limits and spend controls. Exercise a rejected key, timeouts, unavailable usage and provider outage. Verify log and trace redaction. |
| Future retrieval | No policy index exists at this baseline. | Test access filters before retrieval, document deletion, stale versions and injected instructions. Secure the vector endpoint, separate ingestion and query privileges, and rehearse index recovery. |
| Deployment and recovery | Windows launchers and local tests are the current operating model. | Build repeatable artifacts, automate verification, run staging smoke and load tests, test readiness and rollback, and assign an incident owner. |

## Candidate staging design

Package a production React build behind a TLS reverse proxy, with Spring and FastAPI reachable through explicit routes. Evaluate Docker Compose for repeatable integration runs, OpenID Connect for identity and CI in GitHub Actions. Select hosting, persistent storage, backup frequency and recovery objectives after confirming cost, load and data constraints. A local Qdrant trial alone does not establish production suitability.

Record each check with environment, commit, date, reviewer, redacted evidence, outcome and outstanding risks. Require owner approval for external deployment. If a critical check remains open, continue with synthetic data in a controlled environment.

[Deployment decision](DECISION_LOG.md#d06--stage-deployment-work-around-cohort-learning) · [Current stack](TECHNOLOGY_STACK.md) · [Verification commands](../AGENTS.md#windows-verification)
