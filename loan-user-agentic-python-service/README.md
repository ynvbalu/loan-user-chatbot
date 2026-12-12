# Loan chatbot service

This FastAPI service accepts a message from the [dashboard](../loan-user-frontend/README.md). A LangChain Classic agent uses OpenAI to choose a tool. The tools call the [Spring Boot API](../loan-user-backend-service/README.md) to count users, check loan assignments, read or change out-of-office (OOO) status, and transfer loans.

## Set up locally

Start the backend on port 8080. Install uv, then run these first-time setup commands in PowerShell from the folder containing [requirements.txt](requirements.txt).

```powershell
uv venv --python 3.11
uv pip install -r requirements.txt
```

Set `OPENAI_API_KEY` in the process environment or in a private `.env` file beside `requirements.txt`. The service checks for a key during import, before it can serve health requests. To enter the key privately without saving it, use the [repository launcher](../README.md) after setting up all three projects.

[settings.py](src/config/settings.py) reads `OPENAI_MODEL` and defaults to `gpt-5.6-terra`. If your account lacks access, set `OPENAI_MODEL` to a chat model you can use that supports tool calls. The backend URL is a constant in that file, `http://localhost:8080`.

## Start and verify

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window, check [service health](http://127.0.0.1:8000/health).

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health"
```

A healthy response confirms FastAPI is running. To check OpenAI access and the backend together, send a read-only question. This makes model requests and may incur usage charges.

```powershell
$body = @{ text = 'How many users are in the system?' } | ConvertTo-Json
Invoke-RestMethod "$base/api/v1/process" -Method Post -ContentType 'application/json' -Body $body
```

Expect a plain-text answer reporting four users on a fresh backend. [Interactive API docs](http://127.0.0.1:8000/docs) show the JSON input schema. Each request carries one `text` field, so include the relevant usernames in every message.

## Try the tools

| Example message | Effect |
| --- | --- |
| Is ALEX out of office? | Reads OOO status. ALEX starts out of office. |
| How many loans does LINDA have? | Reads the assignment count. LINDA starts with two. |
| Mark BRIAN as out of office. | Changes the user's status. |
| Transfer all loans from ALEX to LINDA. | Requests reassignment of every loan owned by ALEX. |

Use sample data for changes. The transfer tool requires an explicit OOO confirmation from the backend and checks for existing loans. It sends both usernames and `requireSourceOoo` so the backend checks the status again. The chatbot omits loan IDs and transfers all loans. For a selected subset, use the [backend transfer endpoint](../loan-user-backend-service/README.md#transfer-behavior). Verify both users' assignments after a transfer.

## Troubleshooting

- If startup fails, check the virtual environment and key configuration. Restart the service after changing `.env`.
- If health passes but messages fail, check [the backend user count](http://localhost:8080/api/users/count) and model access. [routes.py](src/api/routes.py) handles requests, [agent.py](src/core/agent.py) selects tools, and [tools.py](src/core/tools.py) calls the backend.
- Keep `.env` and `loan_service_debug.log` private. Debug logs can contain message text and user details.
