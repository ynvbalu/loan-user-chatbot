# Loan management dashboard

Use this React and TypeScript app to browse users and loans, see who is out of office (OOO), and send requests through the chat widget. The dashboard reads data from the [Spring Boot API](../loan-user-backend-service/README.md). Chat and AI Metrics use the [Python service](../loan-user-agentic-python-service/README.md).

## Run locally

Start the Spring Boot API on port 8080. With Node.js 22.13+ or 26 and npm installed, open PowerShell in this folder. Run `npm.cmd ci` on first setup or after the lockfile changes.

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
| `/metrics` | Choose **AI Metrics** to see all stored chat traffic. Switch providers or select **Refresh** to load the latest totals. |

Open [AI Metrics](http://localhost:3001/metrics) and send a message from the chat widget. **Total requests** should update after the reply. A provider with no saved requests shows an empty state. When coverage is incomplete, **Reported tokens** and **Estimated subtotal (USD)** show only available measurements. The warning counts affected requests. **Unavailable** means no values were recorded for that measure. If the API is offline, restore the service and select **Refresh**.

With the Python service running, ask **How many loans does ALEX have?** A fresh database has two. Follow up with **Is he out of office?** The widget sends your message and a session ID. The chatbot remembers the last 10 exchanges. Use **New Chat** to forget the conversation and cancel any pending transfer. See [conversation memory](../loan-user-agentic-python-service/README.md#follow-up-questions-and-new-chat).

## Where to make changes

- [App.tsx](src/App.tsx) defines the routes. The [loan transfer component](src/pages/LoanTransfer/index.tsx) has no route in the current app.
- [metrics.ts](src/services/metrics.ts) loads the [summary API](../loan-user-agentic-python-service/README.md#metrics-summary-api) through Redux Toolkit Query using the chat base URL (`VITE_CHAT_API_URL`). Submitting a chat invalidates cached summaries. The [metrics page](src/pages/Metrics/index.tsx) refetches the active selection.
- [api.ts](src/services/api.ts) sets the Axios base URL to `http://localhost:8080/api`. If records fail to load, check [the user count](http://localhost:8080/api/users/count).
- [ChatbotWidget.tsx](src/components/ChatbotWidget.tsx) posts JSON once to `http://localhost:8000/api/v1/process/structured`, displays the message and refreshes both Redux lists. Retry reuses the original request ID. If only chat fails, check [chatbot health](http://localhost:8000/health).
- With [policy chat enabled](../loan-user-agentic-python-service/README.md#read-only-policy-chat), match each answer number to a row in **Policy sources**. Select it or press Enter to read the quotation. The document ID, version, section and optional PDF page come from the same response. [PolicySources](src/components/PolicySources.tsx) renders plain text. Sources follow the existing tab history limit and clear with **New Chat**.
- [vite.config.ts](vite.config.ts) sets the ports and build output. Run `npm.cmd run lint` for ESLint and `npm.cmd run build` for TypeScript checks and a build in `build/`. Vite uses Terser to minify the production bundle. Stop the dev server before running `npm.cmd run preview -- --host localhost` because both use port 3001.
