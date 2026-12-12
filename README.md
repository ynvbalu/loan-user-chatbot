# Loan User Chatbot

Loan User Chatbot combines a **React dashboard**, a **Python chatbot powered by OpenAI and LangChain**, and a **Spring Boot backend**. You can ask who is out of office, check how many loans someone manages, and reassign loans when a team member is away.

The Python service uses LangChain's `ChatOpenAI` client with **`gpt-5.6-terra`** as the [default model](loan-user-agentic-python-service/src/config/settings.py). Set `OPENAI_MODEL` to use another model that supports tool calls. The model interprets the request and selects a tool. LangChain runs the Python function, which calls the backend to read or update the actual records.

## How the three applications work together

| Application | Role | Local URL |
| --- | --- | --- |
| [Frontend](loan-user-frontend/README.md) | React, TypeScript, and Vite power the dashboard. It reads users and loans from Spring Boot and sends chat messages to FastAPI. | [Dashboard](http://localhost:3001/) |
| [Python chatbot](loan-user-agentic-python-service/README.md) | FastAPI receives each message. A LangChain Classic agent uses recent conversation history to interpret follow-ups and run tools. | [Health check](http://localhost:8000/health) |
| [Backend](loan-user-backend-service/README.md) | Java and Spring Boot expose the REST API, validate transfers, and store users and loans in an in-memory H2 database. | [User count](http://localhost:8080/api/users/count) |

## What the five LangChain tools do

| Tool | Example request | Action |
| --- | --- | --- |
| `get_user_count` | How many users are there" | Reads the total user count. |
| `check_user_ooo` | Is Alex out of the office" | Checks Alex's current out-of-office (OOO) status. |
| `check_user_loans` | How many loans does he have" | Uses the conversation to identify Alex and fetches his current loan count. |
| `set_user_ooo` | Mark Brian as available. | Updates Brian's OOO status. |
| `transfer_loan` | Transfer all loans from Alex to Linda. | Checks that Alex is out of office and has loans before reassigning them to Linda. |

The chatbot remembers the last 10 exchanges in each session. If you say **"Transfer his loans to Linda"** after discussing Alex, it asks you to confirm the names before moving any loans. **New Chat** clears the conversation and cancels any pending transfer.

See the [chatbot walkthrough](loan-user-agentic-python-service/README.md) for a step-by-step example, or explore the [agent](loan-user-agentic-python-service/src/core/agent.py) and [tool implementations](loan-user-agentic-python-service/src/core/tools.py).

## First run on Windows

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

The launcher prompts privately for an OpenAI API key when starting Python unless OPENAI_API_KEY is set in the environment or the Python project's local .env file. Never commit credentials.

## Daily use

Double-click Start-Chatbot.cmd to start missing services and open http://localhost:3001/.
Run `.\Start-Chatbot.cmd --check` to check the services without starting them.
Use `.\Start-Chatbot.cmd --no-browser` to skip opening a tab.

Keep the launcher open and press Ctrl+C to stop the services it started. Existing services stay under their original launchers.
The backend uses an in-memory H2 database. Restarting it resets the data.

The launcher writes backend.log, chatbot.log and frontend.log here for services it starts.
Python also writes loan_service_debug.log inside its own folder. Logs can contain user data. Keep them local.
