# Browser tests on Windows and macOS

On macOS, follow the [Mac developer checks](../MACBOOK_SETUP.md#8-developer-checks) using Chrome, the service's Unix virtual environment and `mvn`. The same scenarios use native select type-ahead on Mac and arrow keys on Windows. Both paths check the selected values, submitted strategies, and new-chat reset. The commands below use Windows PowerShell.

## Human reviewer decisions

Run the [API tests](../loan-user-agentic-python-service/tests/test_application_decisions.py) and the ten reviewer scenarios in the Mistral Chrome suite with review enabled and live providers off. Check the following behaviors.

- Verify that reading the brief leaves no checkpoint. A direct decision without a pause must fail. Open the form twice concurrently and verify one pending LangGraph interrupt with just the pause ID, brief fingerprint and versions in the state.
- Simulate a timeout during resume. Reopen the same brief and verify that the new pause ID differs. Confirming the old choice must return 409 while leaving the replacement pause and any pending transfer intact. Check that the widget rejects a wrong pause ID during retry and on a reopened receipt.
- Return a gateway error while pausing or a server error while saving. Verify the date disappears, a known critical warning remains and the reviewer can recheck the sources.
- Close without confirming, reopen the same version, then confirm once. Drop a pause response and alter the version on another. The form must wait for a matching receipt. Follow the [manual steps](W3.5.2_REVIEW.md) to see this in the widget.
- On a 375 px viewport, use the keyboard to request a corrected register. Replacing it updates the date. Accept the new brief, then reopen it and check for a single receipt and no edit controls.
- Check missing receipts and critical evidence separately. Acceptance stays disabled. Escalating a critical exception preserves the warning and shows that nobody was contacted.
- Drop a successful response and retry the same decision. Verify the server replays the receipt. Return a stale response and check that the user must verify the sources again.
- Check conflicting requests, cross-session access, expired evidence, reset, source changes and a pending transfer created after the original choice.
- Reorder the same hold or flag rows across pages and confirm the requested correction stays open. At ten reports, a flag correction must be unavailable. At the last available decision, verify acceptance or escalation can still close the review.
- Alter an otherwise valid outcome or timestamp on a reopened receipt and check that the UI keeps the confirmed choice. During a failed decision check, hide the old date while retaining critical attention.

The [pause and resume walkthrough](W3.5.2_REVIEW.md) uses three live Mistral calls. Compare the waiting message, date and final receipt with the [demo evidence](W3.5.2_INTERRUPTS_EVIDENCE.pdf). The earlier [three-decision walkthrough](W3.5.1_DEMO.md) uses six Mistral calls. Keep training uploads, audio and logs outside Git.

## Consolidated review brief

For the PR #80 regression, simulate an unreadable RISK-008 section after saving a two-page critical report. Verify the alert, cited page and supported date remain visible while the tier and referral are withheld. With a noncritical report the next step asks the policy owner to verify the rule. Reject mismatched files, dates, incomplete pages and contradictory critical status. Check that failed timing verification hides the old calendar and preserves a known alert. Retry verification and reopen the brief without another model call.

Follow the [worked walkthrough](W3.4.5_DEMO.md). Verify December 15, then December 16 with a duplicated full-day hold, then December 15 with a half-day correction. Check that the referral survives the correction. Keep a critical event visible even if the count or a receipt is missing. Try a policy gap, an altered page, a stale register and a new chat. Open the brief by keyboard at 375 pixels, expand a clause and close it. One opening should perform one read. Expanding evidence should make no requests.

## Referral roles

For the PR #79 regression, put CAD 49,000 on page 1 and USD 49,000 on page 2. Select USD and verify both page references point to page 2. Select CAD in a separate run and expect no suggestion. With a critical event, test an unreadable AUTH-007 section on submission and a missing section list on recovery. The warning and calendar must remain visible.

Run the [referral walkthrough](W3.4.4_DEMO.md) with fictional files. The Python suite covers each inclusive ceiling and a cent above, all tiers, corrected page selections, recovery, invalid amounts, non-USD requests and changes to the authority matrix. The browser suite exercises the four roles, missing evidence, replacement and recovery. Altering the response must never turn an unsupported suggestion into a displayed reviewer or hide the critical alert. Confirm that a flag check or recovery makes zero provider calls.

## Exception flag reconciliation

For PR #78, remove the final page of a saved report while keeping the totals consistent. Check verification, recovery, identical retry and replacement. In Chrome, change the hold register during a flag submission and recover the corrected date. Reject a replacement after a known critical event. The warning should persist through recalculation and clear only after a verified correction in the same intake.

From the Python service directory run `python -m unittest discover -s tests -p 'test_application_flags.py' -v`. Check the count boundaries, explicit zero, repeated IDs, disputed or unproven closures, unknown fields, critical override, dated policy drift, version conflicts, replay, session reset and independent hold corrections.

Run the Chrome tests matching `flag review` with review enabled and simulated Mistral. Verify row pages and quoted rules on a narrow screen, partial intake with critical attention, rejection of a different file, tampered results and recovery. Delay an upload response and verify that the disabled form remains visible while the check is running. The [live walkthrough](W3.4.3_DEMO.md) uses separate credentials and fictional files. Check the provider request count before and after flag updates.

## Documented holds

For PR #77, change the reference or page sequence in both saved copies and check that recovery, replay and verification reject them. In Chrome, reject a foreign register and fail the subsequent read. The date must disappear. After a successful correction, return an older version on verification. Check that the browser withholds the draft, then recovers the corrected date on a fresh check.

From the Python service directory run `python -m unittest discover -s tests -p 'test_application_holds.py' -v`. Check duplicate dates across pages, weekends, half days, unapproved entries, holds on extended dates, invalid input, stale replacements, recovery and reset. Run the Chrome suite below with review enabled and the simulated Mistral provider for the upload and replacement scenarios.

Keep the [live walkthrough](W3.4.2_DEMO.md) separate. It uses fictional files and three paid model requests on the successful path. Applying, recovering and replacing the register must leave the request count unchanged.

## Explicit review routing

For W3.4.1, run the [exception tests](../loan-user-agentic-python-service/tests/test_application_exceptions.py) with the application suite. The [Chrome tests](../e2e/tests/chatbot.spec.ts) matching `exception specialist` require simulated Mistral and review enabled. Use the [two-file walkthrough](W3.4.1_DEMO.md) separately for live calls.

- Confirm that only verified checklists offer **Review exceptions**. Test missing consent, repeated identifiers, stale revisions, corrections, changed sources, reset and recovery. Invalid findings must withhold the draft. No recovery can repeat a paid call or cancel a later transfer.
- Check December 9 as day zero and December 15 as the provisional four-day target. The partial file must request only the cash-flow summary. Test the home loan with its applicable five-day target.
- Exercise narrow screens and keyboard controls. Alter a counted day, source page, missing item and revision in separate responses. Each must hide the draft. A matching recovery GET restores it.
- Change a rule during the simulated call. Assert HTTP 412, no saved draft and one call even after restoring the rule. Check that expired, conflicting or unavailable evidence hides prior findings and returns keyboard focus to **Retry verification**. After **Verify again**, a saved review must use GET. An exhausted attempt without a response must offer a manual check.

For W3.3.5, run the [policy tests](../loan-user-agentic-python-service/tests/test_application_policy.py) and the nine [Chrome scenarios](../e2e/tests/chatbot.spec.ts) matching `policy specialist` with review enabled and simulated Mistral. Check the [home and business examples](W3.3.5_DEMO.md) separately with consent for live calls.

- Expect the home loan comparison to cite five days on page 2 and exclude seven days on page 1. Open it with Enter at 375 pixels. Incomplete files must expose neither target. Equal business targets need no comparison.
- Test missing history, altered dates, a changed quote and day count, and the wrong page. Hide findings after a failed check. A valid retry must restore them without another model call. Recovery must retain the original snapshot.
- Introduce overlapping editions, duplicate tables and competing product rows in isolated tests. Vary capitalization, tabs, indentation and repeated spaces in both editions. Expect manual review, no checklist and zero policy calls. Keep the reviewed PDFs and manifest intact.
- Repeat a heading on its original page before selection and on a different page during verification. Expect the first case to report `conflicting_rules` and the second to return HTTP 412. Recovery must still return the saved selection.

For PR #74, send competing session, extraction and validation headers in both orders. Try competing revision queries on both GETs and a query revision alongside the POST body. Expect 422 with no returned findings, library read, transfer change or model request. A subsequent valid verification must still succeed. In Chrome, activate **Verify policy** with Enter and check focus on **Verify again**. A failed check should focus **Retry verification** and hide the result.

For W3.3.4, use the same policy suites. Check that the browser reference matches each reviewed clause. Test session and revision changes, changed source text, unavailable sources, unsupported findings, the selected evidence page and pending transfer preservation. A partial checklist must still block timing when verified by keyboard on a narrow screen.

In the [browser regression](../e2e/tests/chatbot.spec.ts), follow one successful verification with a response changing the quoted row, selected rule and target from four to eight days. Expect the previous finding to stay hidden across **Recheck intake**, a false verification flag and HTTP 412. The fifth GET restores the supported four-day result. No verification request may include a body or sharing header. Run the [live comparison](W3.3.4_DEMO.md) separately.

### Earlier rule selection checks

For W3.3.3, run the [policy unit tests](../loan-user-agentic-python-service/tests/test_application_policy.py) and the five Chrome scenarios matching `policy specialist` with review enabled and Mistral simulated. Check all three products, reordered rows, missing or repeated references, swapped conditions, a different product with a plausible target and a saved result with an altered condition. In Chrome, open the rule details by keyboard on a narrow screen. A partial file must name only missing evidence and withhold timing. A complete file must show the start, count, calendar and conditional hold with page references. The recovery scenario rejects 17 altered responses, then displays the saved result after one POST and 17 GETs in total. Opening details must add no requests.

For the separate [live check](W3.3.3_DEMO.md), use fictional files only. Each version needs a fresh extraction and policy request. Check the last receipt against the original application and compare the selected product row with the policy source. Count model calls separately from dashboard smoke tests.

For PR #72, shorten an expected or unconfirmed application date to a plausible receipt. Check that it still needs verification. Alter a date within its valid window, move its page, change a receipt together with its completion date, or move the start of the timing edition. Each altered graph result must fail the API check and leave no recoverable result. In Chrome, also change the library cutoff, edition windows and clause heading. Verify the panel withholds timing through all twelve altered replies before recovering the original using GET.

For W3.3.2 run [the dated policy tests](../loan-user-agentic-python-service/tests/test_application_policy.py) and all five Chrome scenarios matching `policy specialist`. Check November 30 and December 1 separately for timing and checklist coverage. Simulate an edition change between application and completion, a later unrelated receipt, gaps, overlaps and stale reviews. Confirm a partial file sends no timing table. Change the returned application date, completion date, version and end boundary in Chrome. Recovery must reject each mismatch and retrieve the original by GET alone. The [live example](W3.3.2_DEMO.md) uses two fictional PDFs and real Mistral calls.

For PR #71, run the extraction, policy and supervisor tests plus the four Chrome scenarios matching `policy specialist` with review enabled and Mistral simulated. Check shortened quotes that omit expected or rejected status, repeated quotes and a valid receipt below a different pending entry. Replaying a sample retry in the live graph must stop for manual review. Change a requirement, desk, target or quoted rule in the response and verify that no unsupported timing appears. Recovery must use GET only. Rechecking unchanged intake and canceling an edit retain the result. Saving a change must clear it.

For W3.3.1 run [the policy tests](../loan-user-agentic-python-service/tests/test_application_policy.py) as part of normal discovery. They use the actual training library and simulated provider replies. Cover all products, omitted receipts, mislabelled dates, stale or duplicate editions, mismatched rows, consent, session isolation, replay, timeout and a reopened choice. The Chrome tests also exercise mobile layout, the keyboard, a mismatched page, recovery and unsupported products. Keep the [real Mistral demo](W3.3.1_DEMO.md) separate.

For PR #70, test an amount where the model returns only the digits from a CAD quote, and rates that share the same percentage but differ between fixed and variable. Keep the unit when the same quote includes it. Verify that a shortened quote or two possible matches in one quote leave the affected field open. In Chrome, enter the missing rate manually and confirm that the page still needs evidence. Run these tests with the simulated provider before any live checks.

For W3.2.4 run the [application API tests](../loan-user-agentic-python-service/tests/test_application_extraction.py) and the [Chrome tests](../e2e/tests/chatbot.spec.ts) with review enabled and Mistral selected. Use the scripted provider first. Verify a fully cited PDF without questions, a disputed citation, a separate unverified page and a typed entry with no citation. Check that the receipt changes on edit and reopen, remains stable on recheck and disappears after expiration or reset. Reject a forged ready status and an altered field list. Verify mobile layout, keyboard controls and removal of the earlier result on replacement. Run the [live demo](W3.2.4_DEMO.md) separately with consent.

For PR #69, try choosing CAD 49,000 with USD in both orders, including after a valid selection. Verify the API rejects the mismatch and keeps the prior answers, revision and any pending transfer. Check that a bare dollar sign makes no currency assumption. In Chrome, substitute a different valid citation for an earlier answer while saving a new one. Reject the changed answer, a lower revision and a different selection at the same revision before recovering the current state.

For W3.2.3, run the application extraction suite and the Mistral-enabled Chrome review tests. The simulated provider marks the second amount uncertain, so the currency also needs review. Check both cited options, typed answers, validation, deferral, edits, reopening, expiry, reset and isolation. Drop the reply to a successful PUT, reject a mismatched page in the first recovery response and recover through GET without another save. Compare with the [live two-file walkthrough](W3.2.3_DEMO.md). Live counts can vary with the model's output.

For W3.2.2, run the [application extraction tests](../loan-user-agentic-python-service/tests/test_application_extraction.py) with the service suite. Exercise cross-session rejection, stale assignments, skipped calls on scans, field conflicts, unsupported spans, unfamiliar layouts, partial numbers, model and parser failures, matching receipt recovery, reset and transfer isolation. The Chrome suite uses a two-page disputed amount and a simulated provider. It checks separate page-text consent, expandable citations on a narrow screen, consent reset after replacement and recovery without resubmission. The [live walkthrough](W3.2.2_DEMO.md) uses real Mistral calls with fictional files. A form, a letter and a table exercise the same schema.

For PR #68, check that the server rejects partial numbers and durations even inside shortened quotes. A response with an inconsistent supervisor decision or fields without a recorded call must leave no recoverable fields. Requests from nonlocal browser origins must stop before processing. Test both the parser text limit and the model input budget. Chrome validates a readable PDF with over 64 KiB of text, then asks for a shorter file instead of offering recovery.

For PR #67, check that the picker rejects nonlocal API addresses and excessive limits. The browser test drops a completed validation reply and recovers the receipt with one bodyless GET. Wrong IDs, byte counts or replay flags must never show success. A missing receipt requires fresh confirmation. The API suite checks session isolation, reset, preserving a later transfer and retaining an upload slot until a cancelled worker stops.

For the [narrated application demo](W3.2.1_DEMO.md), generate two fictional files outside the checkout. The [generator](../e2e/generate_application_pdfs.py) checks that only one second page contains selectable text. Automated tests run independently of these files. The browser suite uses a checked-in training policy PDF and the API suite builds PDFs in memory.

For W3.2.1, run the [application tests](../loan-user-agentic-python-service/tests/test_application.py) with the rest of the service suite. Check streamed and declared sizes, page limits, malformed and protected PDFs, mixed text and blank pages, request identity, reset and timeout. With reviews enabled, Chrome submits an existing training PDF over HTTP, checks keyboard use on a phone, rejects a renamed file and tests mismatched receipts. For a [manual check](../loan-user-agentic-python-service/README.md#application-pdf-check), compare an all-text training application with a copy whose second page is image-only. Confirm that only the latter requests a replacement for page 2.

For PR #66, check the collection, eligible count and source filters even for empty results. Repeat an extract under two IDs and verify the model receives neither. Keep two different extracts at one location. In Chrome, check duplicate citations, a manual stop with no search, and hidden retrieval details for rejected or inconsistent results. A valid abstention with matching details should still offer the ranking.

For W3.1.5, the [specialist tests](../loan-user-agentic-python-service/tests/test_review_contracts.py) run concurrent cases and check stale assignments, missing items, extra fields and invalid selections. Verify that rejected inputs never reach the worker and invalid outputs never produce a citation or draft. On a recovered review, expand **Validation checks** with the keyboard and verify that the original counts appear without another search. The browser must withhold a citation if the revision, order or counts contradict the result.

For a separate live check with paid calls enabled, follow the [public review examples](../loan-user-agentic-python-service/README.md#explicit-file-review). Compare an archived VA question about assignment after reinstatement with one about current staffing. Both can pass input and output checks. Only the first should cite the manual.

For PR #65, mix a valid passage with one from the wrong edition and verify that the evidence model receives neither passage. A sample worker returning an empty update must end in manual review. Reject a fresh citation with zero model calls, a replay reporting a new search, an unexpected second search or a citation from another edition. The public [API tests](../loan-user-agentic-python-service/tests/test_financial_chat.py) and [browser checks](../e2e/tests/chatbot.spec.ts) cover these cases.

The [supervisor tests](../loan-user-agentic-python-service/tests/test_review_supervisor.py) cover skipped steps, wrong workflows, stale attempts, closed deadlines, exhausted budgets and final states. The public API checks empty retrieval, invalid selections and receipt replay. The browser tests include keyboard access to **Supervisor decisions**, a short path without assessment, unsupported evidence, a manual stop and rejection of inconsistent steps and reasons. Opening the explanation must make no review request.

Run each provider once with the graph off and once with it on. Start with the normal [setup](#windows-setup) on Windows or the Mac checks above. The isolated servers inherit the graph switch. On macOS, run the following from the repository root, with `E2E_LIVE` unset.

```zsh
for enabled in false true; do
  for provider in mistral openai; do
    REVIEW_GRAPH_ENABLED="$enabled" E2E_PROVIDER="$provider" E2E_BROWSER=chrome npm --prefix e2e test || break 2
  done
done
```

In PowerShell, set `$env:REVIEW_GRAPH_ENABLED` to `'true'` or `'false'` for each run in the test terminal. Use the Windows runner below. Both modes check unavailable discovery, lost replies, retry identity and preservation of the unsent draft. Enabled runs also exercise all four graph paths over HTTP, keyboard controls, New Chat and transfer cancellation on a narrow screen. The [API suite](../loan-user-agentic-python-service/tests/test_review_routing.py) checks replay, session boundaries, errors and a simultaneous confirmation. For a manual walkthrough, see [Explicit file review](../loan-user-agentic-python-service/README.md#explicit-file-review).

The public review browser regression intercepts the network and checks lost responses, gateway errors, recovery after eviction, changing source availability and draft isolation. The [FastAPI tests](../loan-user-agentic-python-service/tests/test_financial_chat.py) exercise the real graph using local replacements for paid services. Verify that replay-only requests after reset or eviction return 410, preserve later proposals and make no model or tool calls. The [selection tests](../loan-user-agentic-python-service/tests/test_financial_selection.py) check both event orders and missing evidence.

For an authorized live check, follow the [review guide](../loan-user-agentic-python-service/README.md#explicit-file-review). Verify a new request, model usage and the cited passage. The VA recurrence example should cite the archived manual's page 17. Inspect the retrieved candidates to distinguish the specific event from the general assignment rule on page 16.

## Windows setup

Run from the repository root in PowerShell. Complete the [first-run setup](../README.md#first-run-on-windows) through dependency installation. The E2E runner uses the service's Python 3.11 virtual environment, Maven, JDK 21, Node, npm and installed Microsoft Edge. You can leave your regular app open.

```powershell
.\Run-E2E-Tests.cmd
```

The first run installs the separate [Playwright package](../e2e/package.json) using its lockfile. Reinstall with `npm.cmd --prefix e2e ci` after a lockfile change. The default exercises the Mistral client with scripted responses. No provider key or paid call is needed. Package installation, Maven dependencies and the first OpenAI tokenizer download may require network access.

## Useful commands

```powershell
# Watch the tests or run one matching scenario.
.\Run-E2E-Tests.cmd --headed
.\Run-E2E-Tests.cmd -g "confirmation moves"

# Run the same suite with the OpenAI client.
$env:E2E_PROVIDER = 'openai'
.\Run-E2E-Tests.cmd
$env:E2E_PROVIDER = 'mistral'

# View the latest HTML report.
npm.cmd --prefix e2e run report
```

If Edge is unavailable, set `$env:E2E_BROWSER = 'chrome'` for installed Chrome. Use one worker and one run at a time because scenarios share the disposable seed data. A new browser context isolates each conversation. Each run replaces the previous report.

## Financial document search

At phone width, check all three choices under **Chat source**. Verify the full agency name on each accessible option and below the selection, along with the read-only notice. Switch from a CFPB answer to the archived VA manual and reopen the earlier retrieval details. The original agency and edition should survive a tab reload without another search.

The browser suite intercepts financial source choices and responses. It checks source selection, isolation from Spring, saved history and source recovery, reset, retry identity and rejection of untrusted or inconsistent citations. A source that disappears after refresh must block submission until another source is selected. Long historical replies must open at the archive warning. The [API tests](../loan-user-agentic-python-service/tests/test_financial_chat.py) use the real chat endpoints and evidence checks with simulated retrieval and model responses. A separate live check uses two public questions in the real widget. Look for the correct editions, source locations and two new requests in AI Metrics.

## Chatbot search dropdown

The offline suite keeps policy search disabled on the test server. The selector scenarios simulate the list of choices and structured policy replies in the browser. They check the keyboard, separate tabs, New Chat, narrow screens, retry identity, unavailable choices and older services. The Python policy-chat tests exercise the actual FastAPI configuration and search dispatch using simulated dependencies.

For a manual comparison with a configured training library, follow the [dropdown setup](../loan-user-agentic-python-service/README.md#chatbot-search-dropdown). Only send synthetic questions. Changing the dropdown alone must never submit a message.

## Retrieval details

Run the full Python suite again with `RAG_RETRIEVAL_DETAILS_ENABLED=true` in the test process. This catches dependencies on optional ranking fields in copied policy and financial replies. Use the same scripted providers with the flag off. No provider credits are needed.

The browser suite covers keyboard and narrow-screen use, rank changes, request counts, saved dates, repeated locations, clipped Unicode text and incomplete evidence. To run just those checks on macOS, use `npm --prefix e2e test -- --grep "retrieval details|policy details must|financial ranking matches|financial results and abstentions"` from the repository root with `E2E_LIVE` unset.

## What runs

| Component | Loopback port | Behavior |
| --- | --- | --- |
| React | 13001 | Vite builds into a separate cache directory and serves a preview with the test API addresses. |
| FastAPI | 18000 | Runs the real LangChain executor, memory, approval handling and Python tools. |
| Spring Boot | 18080 | Uses a separate in-memory H2 database with four users and eight loans. |

[Playwright configuration](../e2e/playwright.config.ts) starts the three processes via [serve.py](../e2e/serve.py) and stops them at the end. It refuses to reuse a running service. Keep these ports free. Startup logs are in `e2e/backend.log` and `e2e/ui.log`. Failed mocked runs capture screenshots and traces under `e2e/test-results/`. Keep artifacts private since traces can include session IDs and request content.

The [model stub](../e2e/model_stub.py) intercepts the SDK's HTTP transport for streamed tool calls and field extraction. The AI Metrics scenario checks the SQLite-backed API and provider filter after a chat. A separate mobile scenario simulates a failed summary request and incomplete reports to test recovery. Spring business responses come from the running service. The lost-response scenario intentionally aborts a browser request. The [suite](../e2e/tests/chatbot.spec.ts) checks the rendered dashboard, empty input, user and loan lookups, follow-ups, refresh, session separation, reset, history limits, cancellations, status changes and single-use transfers. The history tests count prior user messages in the outgoing prompt. Transfer tests check loan IDs directly against Spring. The scripted model exercises application behavior without measuring a real model's reasoning quality.

### Testing policy citations

Run `.\Run-E2E-Tests.cmd -g "policy sources|policy quotes|malformed citations"` with `E2E_LIVE` unset. The browser receives synthetic structured responses. These checks cover keyboard access, narrow screens, inert quote text, reload, reset, incomplete citations and a single submission per turn. They require no index or paid calls. For a manual check with [policy chat enabled](../loan-user-agentic-python-service/README.md#read-only-policy-chat), expand a source and confirm that no second POST appears under **Network**.

### Testing a follow-up after history eviction

Run `.\Run-E2E-Tests.cmd -g "verified user"`. This scenario verifies ALEX through Spring, sends ten unrelated exchanges, and checks that the original question has left the model prompt. The stub reads the verified username from the prompt to request a fresh loan count. New Chat must remove that reference and cause the same question to request clarification.

### Testing agent skills

Run `.\Run-E2E-Tests.cmd -g "history supplies"` to exercise a short availability follow-up and a switch to loan analysis. Run `.\Run-E2E-Tests.cmd -g "selected loan"` to simulate a model broadening a single-loan request to all loans. The test checks the warning, rejects subsequent confirmation and compares the original owner's loan IDs before and after.

### Testing a lost update reply

From the repository root, run `.\Run-E2E-Tests.cmd --headed -g "retry recovers"`. Playwright lets the status update finish and drops the browser reply. It then changes the status through Spring and clicks **Retry last message**. The test verifies that the request ID stays the same and the newer status survives. Sending the same command as a fresh message must create a new ID and update the record. The test restores the original status.

## Optional live smoke check

The [live test](../e2e/tests/live.spec.ts) sends three read-only questions about synthetic data. It can incur charges. Supply only the chosen provider's key through a private process environment (`OPENAI_API_KEY` or `MISTRAL_API_KEY`). The E2E runner skips the service's `.env` file and disables live traces and screenshots.

```powershell
$env:E2E_PROVIDER = 'mistral'
$env:E2E_LIVE = '1'
try { .\Run-E2E-Tests.cmd } finally { Remove-Item Env:E2E_LIVE }
```

Keep the [Python, Java and frontend checks](../AGENTS.md#windows-verification) alongside these tests. They cover error paths and exact token boundaries that are easier to exercise below the browser layer.
