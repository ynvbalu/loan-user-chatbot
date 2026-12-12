# Loan and user REST API

This Spring Boot 4.2.0 service stores users, out-of-office (OOO) status, and loan assignments for the [dashboard](../loan-user-frontend/README.md) and [chatbot](../loan-user-agentic-python-service/README.md). It runs independently of both clients.

## Run locally

Install JDK 21 and Maven. Set `JAVA_HOME` to your JDK and put Maven on `PATH`. In PowerShell, run this command from the folder containing [pom.xml](pom.xml).

```powershell
mvn.cmd spring-boot:run "-Dspring-boot.run.arguments=--server.address=127.0.0.1"
```

In another terminal, check the sample data.

```powershell
$api = 'http://127.0.0.1:8080/api'
Invoke-RestMethod "$api/users/count"
Invoke-RestMethod "$api/loans/count"
Invoke-RestMethod "$api/loans/username/ALEX/has-loans"
```

Expect 4 users, 8 loans, and a response with `hasLoans` true and `loanCount` 2 for ALEX. [DataInitializer](src/main/java/com/loan/config/DataInitializer.java) assigns two loans each to ALEX, LINDA, BRIAN, and SOPHIA. ALEX and SOPHIA start out of office.

**Restarting the backend discards changes.** Spring Data JPA uses the in-memory H2 database `jdbc:h2:mem:loandb`. [application.properties](src/main/resources/application.properties) configures the database, HTTP port, and [H2 console](http://127.0.0.1:8080/h2-console).

## Common requests

Paths are relative to `http://127.0.0.1:8080/api`. See [Swagger UI](http://127.0.0.1:8080/swagger-ui.html) or the [OpenAPI schema](http://127.0.0.1:8080/api-docs) for request fields and response types.

| Method | Path | Purpose |
| --- | --- | --- |
| GET, POST | `/users`, `/loans` | List or create records |
| GET, PUT, DELETE | `/users/{id}`, `/loans/{id}` | Read, update, or delete one record |
| GET | `/users/username/{username}` | Look up a user by name |
| GET, PUT | `/users/username/{username}/ooo` | Read status or send a body such as `{"oooStatus":true}` |
| GET | `/loans/user/{userId}`, `/loans/username/{username}` | List one user's loans. Append `/has-loans` to check ownership and count. |
| GET | `/loans/exists/{id}` | Check whether a loan ID exists |
| POST | `/loans/transfer` | Reassign loans between two users |

On creation and update, supply a unique `loanNumber` and a `startDate` such as `2026-01-01` or `2026-01-01T09:30:00`. A date without a time uses local midnight. Invalid dates return 400 and duplicate loan numbers return 409.

## Transfer behavior

The following body requests a change to one loan. Use the numeric database ID returned by the loan list.

```json
{
  "fromUsername": "ALEX",
  "toUsername": "LINDA",
  "loanIds": [1]
}
```

**Omitting `loanIds` or sending an empty list transfers all loans held by the source user.** [LoanServiceImpl](src/main/java/com/loan/service/impl/LoanServiceImpl.java) resolves both usernames case-insensitively and checks that each retrieved loan belongs to the source. A missing loan ID returns 404 and a loan owned by another user returns 409. Either error cancels the entire transfer. The chatbot sends `"requireSourceOoo": true` so the API rechecks the source status before reassignment. Manual transfers omit this flag by default. After a transfer, query both users' loan lists to verify the new assignments.
