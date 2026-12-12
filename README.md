# Loan User Chatbot

This repository contains three applications. Clone it once and run Git commands from this directory.
Each application uses its own dependency manager.

| Folder | Application | Local URL |
| --- | --- | --- |
| loan-user-frontend | React and Vite | http://localhost:3001 |
| loan-user-backend-service | Spring Boot and H2 | http://localhost:8080/api/users/count |
| loan-user-agentic-python-service | FastAPI and LangChain | http://localhost:8000/health |

## First run on Windows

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
