# Loan management dashboard

Use this React and TypeScript app to browse users and loans, see who is out of office (OOO), and send requests through the chat widget. The dashboard reads data from the [Spring Boot API](../loan-user-backend-service/README.md). Only chat needs the [Python service](../loan-user-agentic-python-service/README.md).

## Run locally

Start the Spring Boot API on port 8080. With Node.js 22 and npm installed, open PowerShell in this folder. Run `npm.cmd ci` on first setup or after the lockfile changes.

```powershell
npm.cmd ci
npm.cmd run dev -- --host localhost
```

Open [the dashboard](http://localhost:3001/). Use `localhost` because the backend allows the browser origin `http://localhost:3001`. Vite exits if port 3001 is occupied. If you used the [repository launcher](../README.md), check the existing tab before starting another server.

## Check the screens

| Route | What to check |
| --- | --- |
| `/` | On a fresh backend, the dashboard shows 4 users and 8 loans. |
| `/users` and `/users/:id` | Find ALEX and open the user record to check OOO status. |
| `/loans` and `/loans/:id` | Look for the OOO marker next to an assigned user and open a loan. |

With the Python service running, ask **How many loans does ALEX have?** A fresh database has two. The widget displays the conversation locally and sends only the latest message. Include the username in each request.

## Where to make changes

- [App.tsx](src/App.tsx) defines the routes. The [loan transfer component](src/pages/LoanTransfer/index.tsx) has no route in the current app.
- [api.ts](src/services/api.ts) sets the Axios base URL to `http://localhost:8080/api`. If records fail to load, check [the user count](http://localhost:8080/api/users/count).
- [ChatbotWidget.tsx](src/components/ChatbotWidget.tsx) posts JSON to `http://localhost:8000/api/v1/process`, reads plain text, and refreshes both Redux lists after a successful response. If only chat fails, check [chatbot health](http://localhost:8000/health).
- [vite.config.ts](vite.config.ts) sets the ports and build output. Run `npm.cmd run lint` for ESLint and `npm.cmd run build` for TypeScript checks and a build in `build/`. The config selects Terser, which is missing from the current installation. If Vite reports a missing minifier, install it with `npm.cmd install --save-dev terser`. Stop the dev server before running `npm.cmd run preview -- --host localhost` because both use port 3001.
