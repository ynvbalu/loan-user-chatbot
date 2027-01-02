# Implementation progress

## 2027-01-01 · W3.5.2 review of PR #82

**Findings and fixes.** A delayed confirmation could consume a new checkpoint for the same brief after a resume timed out. The API now issues a separate pause ID and checks it before consuming the checkpoint. The browser verifies the ID on confirmation, retry and reopen. A gateway error while pausing or a server error during confirmation could leave an old date visible. The widget now hides unverified findings on HTTP errors and retains critical warnings.

**Reproduction.** The delayed confirmation returned 200 before the fix. Both Chrome error scenarios also failed. All three regressions now pass. Additional checks exercised all 32 decision slots and raced four discarded confirmations against one current choice. Only the current choice succeeded. Six browser contract checks accepted 42 valid responses and rejected 468 altered responses. The [demo PDF](W3.5.2_INTERRUPTS_EVIDENCE.pdf) documents the original live run.

**Regression on macOS.** We restarted the interrupted suites from the beginning. All 814 Python tests passed in each of eight configurations and again with locked dependencies. All 21 focused reviewer tests, nine Java tests and 307 simulated Chrome scenarios (125, 66, 58 and 58) passed. ESLint, both TypeScript checks, the production build, Poetry lock and wheel checks, four offline financial previews, policy references, two indexes and all 60 stored evaluation rows passed. The existing bundle-size warning remains. Windows was not tested.

**Live Mistral smoke test.** Chrome checked the user count, out-of-office status and a follow-up about the same user's loan count against the seeded dashboard. All three requests returned HTTP 200. The service recorded eight model calls with reported usage, three tool calls and no replays.

## 2027-01-01 · W3.5.2 LangGraph review interrupts

**Workflow.** [Review decision](W3.5.2_REVIEW.md) pauses a local review graph on the verified brief. Closing the dialog leaves it waiting. On confirmation, the service checks the current evidence, resumes the same checkpoint and records one decision. Changing the intake, register or report requires a new pause. The checkpoint expires with the extraction. New Chat and process restart end access. Durable recovery and authenticated ownership remain open.

**Checks.** The API tests inspect the actual LangGraph snapshot before and after confirmation. Chrome covers closing and reopening, a dropped pause response, a mismatched version and all three choices. Additional local checks covered 32 isolated graph runs, disabled review, intake changes and expiry during resume. Twelve concurrent deliveries of one confirmation produced one resume and eleven replays. After loading the policy manifest normally supplied by Vite, an independent frontend check accepted 42 valid responses from six flows and rejected 402 altered ones.

**Live walkthrough.** The [four-page evidence report](W3.5.2_INTERRUPTS_EVIDENCE.pdf) shows the reviewer closing the brief without confirming, returning to the same checkpoint, requesting a correction and accepting the revised brief. Three live Mistral calls prepared fictional file BN-1207. The revised register moved the date from December 16 to December 15 and required a fresh decision. All nine brief, pause and decision responses reported zero additional model calls. The loan stayed unchanged.

**Regression on macOS.** All 812 Python tests passed in each of eight provider, review and retrieval detail configurations and again with locked dependencies. All nine Java tests and 306 Chrome scenarios passed (124, 66, 58 and 58). ESLint, both TypeScript projects, the production build, Poetry lock and wheel checks, four offline financial previews, policy references, two indexes and all 60 stored evaluation rows passed. The existing bundle-size warning remains. These checks used simulated providers. Windows was not tested.

## 2026-12-30 · W3.5.1 review of PR #81

**Findings and fixes.** Reordering the same evidence could satisfy a correction. A reviewer could ask for a flag report after the tenth report or use the last receipt slot for a correction. The service now checks the actual rows across pages, respects the report limit and reserves a final choice for closure. A reopened receipt must match the original outcome, reason, evidence and time. A failed confirmation check hides unverified findings and keeps the critical alert.

**Evidence.** Four API checks reproduced the correction and capacity issues before the fixes. The regression suite also covers competing choices, expiry, changed receipts and unavailable verification. An independent check exercised all 32 decision slots and all ten flag reports using simulated providers. The frontend accepted 45 complete API round trips and rejected 1,485 altered receipts. The [live demo evidence](W3.5.1_REVIEWER_EVIDENCE.pdf) records the original walkthrough.

**Regression on macOS.** All 806 Python tests passed in each of the eight configurations and in the locked environment. All nine Java tests passed. Chrome passed 304 simulated scenarios (122, 66, 58 and 58) and the separate live Mistral dashboard check. ESLint, both TypeScript projects, the production build, Poetry lock and wheel checks, four offline financial previews, policy references, both indexes and the 60 stored evaluation rows passed. The existing frontend bundle-size warning remains. Windows was not run.

## 2026-12-30 · W3.5.1 human reviewer decisions

**Workflow.** The reviewer confirms acceptance, correction or escalation in the existing brief. The service checks the session, document versions and current evidence before recording one choice. Only the requested evidence can change during a correction. Acceptance and escalation close the review. An exact retry recovers the receipt without applying another action. The decision remains in process memory and expires with the underlying review. New Chat clears it. Durable pause and resume remain future work.

**Live evidence.** The [walkthrough](W3.5.1_DEMO.md) and [four-page report](W3.5.1_REVIEWER_EVIDENCE.pdf) show two fictional versions of BN-1207. Six Mistral calls succeeded. Replacing the full-day register with the half-day version moved the review from December 16 to December 15. The revised brief could be accepted once. A missing cash-flow receipt and critical report blocked acceptance on the second file. Escalation kept the warning visible. All three receipts reported zero additional model calls. The loan stayed unchanged and no notification was sent.

**Recovery and checks.** The first Chrome run exposed lost keyboard focus after **Back to brief**. Moving focus to the dialog heading restored Escape and the test now checks focus explicitly. The original walkthrough closed before a model call. The new run finished all 17 narrated steps. The locally generated audio and captions matched the exported recording. The six generated fixture files matched the previous training set byte for byte.

**Additional verification.** Five focused checks covered the three actions, receipt expiry and concurrent conflicting decisions. Only one competing decision succeeded. The browser validator accepted six API receipts from simulated runs and rejected 84 altered versions. Four offline financial previews, five policy references, both cached indexes and all 60 saved evaluation rows passed. No new financial evaluation calls were needed.

**Regression on macOS.** All 801 Python tests passed in each of eight provider, review and retrieval detail configurations and again in the locked environment. All nine Java tests passed. Chrome passed 301 simulated scenarios (119, 66, 58 and 58) and the separate live Mistral dashboard check with three read-only questions. ESLint, both TypeScript projects, the production build, Poetry lock validation and the wheel content check passed. The existing bundle-size warning remains. Windows was not run.

## 2026-12-29 · W3.4.5 review of PR #80

**Findings and fixes.** A malformed risk section could block the whole brief. A missing rule could prompt a request for a new report even when the file owner had supplied a valid one. The brief now retains the validated rows, page references, critical warning and independently supported calendar. It withholds the tier and role and asks for a policy check. An unreadable checklist or timing rule invalidates the calendar. The browser also hides the old date during a service outage and preserves a known critical warning while the user retries.

**Evidence.** Three new API tests reproduced the defects before the fixes. Three new Chrome scenarios covered the fallback, report validation and recovery. The browser validator accepted 117 service responses across complete and partial applications, amounts, currencies, holds and policy gaps. It rejected 1,197 altered responses. All six inputs to the [live demonstration](W3.4.5_BRIEF_EVIDENCE.pdf) reproduced byte for byte. This review used simulated providers and made no new paid calls.

**Independent checks.** The five browser policy references matched the training sources. Four financial previews, the cached policy and financial indexes and 60 stored v8 evaluation rows passed offline. ESLint, TypeScript, the production build, Poetry lock and wheel checks passed. The existing bundle-size warning remains.

**Regression on macOS.** All 793 Python tests passed in each of eight configurations and in the locked environment. All nine Java tests and 297 Chrome scenarios passed (115, 66, 58 and 58). Windows and the separate paid dashboard smoke test were skipped.

## 2026-12-28 · W3.4.5 consolidated review brief

**Demo evidence.** The [five-page report](W3.4.5_BRIEF_EVIDENCE.pdf) shows the missing receipt, both review dates, source records, corrected calendar and critical alert in the chatbot.

**Change.** The existing Application PDF panel now offers **View review brief**. A single local read checks the selected application facts, current rules, receipts, holds and flag report together. The draft explains the next action and lets the reviewer inspect source pages and calculations. Stale evidence requires a recheck. The brief makes no assignment, notification or credit decision.

**Live Chrome walkthrough.** The [worked example](W3.4.5_DEMO.md) used two fictional BN-1207 PDFs. Six Mistral calls succeeded across extraction, policy selection and exception review. The partial file needed a cash-flow summary. The replacement file showed December 15, then December 16 with one full-day hold. A repeated open flag counted once and suggested a senior loan officer. Correcting the hold to a half day restored December 15. A critical event took priority and raised the suggested role to credit committee. Five brief reads and four register updates made no model calls. The narrated replay and six inputs remain outside Git.

**Regression.** Eight new Python tests and four new Chrome scenarios passed. All 790 Python tests passed in each of eight configurations and the locked environment. All nine Java tests and 294 Chrome scenarios passed (112, 66, 58 and 58).

**Build and data checks.** ESLint, both TypeScript projects, the production build, Poetry lock and wheel checks passed. The first type check caught an unsupported typography prop. Moving the style to `sx` fixed it. Vite still warns about bundle size. Four offline financial previews, the cached indexes, 60 saved evaluation rows and policy references passed.

**Scope.** Regression tests used simulated providers on macOS. Windows and the separate paid dashboard smoke test were skipped. A replacement application starts a fresh extraction. Saving the case across restarts and recording a human decision remain future work.

## 2026-12-28 · W3.4.4 review of PR #79

**Currency selection.** With CAD 48,000 on the first page and USD 48,000 on the second, selecting USD still returned `usd_required`. The service and browser now match the confirmed currency to its amount citation. A separate Chrome regression confirmed both page references for USD 49,000 on page 2. Selecting CAD still withholds the role. A single flag entry now has a singular label.

**Critical events.** A malformed AUTH-007 section caused the entire flag submission to fail. The service now withholds only the referral when it cannot read the matrix. Submission and recovery tests preserved the verified High tier, urgent warning and calendar.

**Independent checks.** The browser and service agreed on 108 currency selections across page orders, amounts and tiers. The client accepted 33 valid boundary cases and withheld 363 incomplete results. The eight generated PDFs matched the original demo inputs byte for byte. The four financial previews, cached policy and financial data, 60 saved v8 rows and policy quotes passed offline.

**Regression.** All 782 Python tests passed in each of eight configurations and the locked environment. Nine Java tests and 290 Chrome scenarios passed (108, 66, 58 and 58). ESLint, both TypeScript projects, production build, Poetry lock and wheel checks passed. Vite blocked the first browser launch during a concurrent build. The browser suites ran sequentially after the build finished. The existing bundle-size warning remains.

**Scope.** Checks used simulated providers on macOS. The [live evidence](W3.4.4_REFERRAL_EVIDENCE.pdf) records the original Mistral session. This review made no new paid calls. Windows and the separate paid dashboard smoke test were not run.

## 2026-12-28 · W3.4.4 referral role selection by amount and tier

**Demo evidence.** The [four-page report](W3.4.4_REFERRAL_EVIDENCE.pdf) includes seven cropped views of the fictional files, covering all five scenarios and recovery in Chrome.

**Change.** The [referral walkthrough](W3.4.4_DEMO.md) shows how the existing exception panel checks the selected application amount and currency against the latest tier. It cites AUTH-007 sections 1–3 on the report date, explains both minimum roles and withholds an unsupported recommendation without hiding the calendar or a critical alert. The result is advisory.

**Live Chrome walkthrough.** Three fictional business applications used nine successful Mistral calls for extraction, policy and exception review. Five reports exercised P01–P05. At USD 100,000, missing critical status withheld the role, Standard gave loan officer and Elevated gave senior loan officer. Same-session recovery restored the latter. USD 350,001 at Elevated gave credit manager. A critical report at USD 40,000 gave credit committee and immediate human attention. The provisional date stayed December 15. Reconciliation, referral and recovery added no model calls. The 17-step narrated replay and fictional files stayed outside the checkout.

**Automated checks.** On macOS with simulated providers, all 779 Python tests passed in each of eight configurations and the locked environment. Nine Java tests and all 289 Chrome scenarios passed (107, 66, 58 and 58). ESLint, both TypeScript projects, the production build, lock and wheel checks, policy quotes, cached data checks and offline financial previews passed. The existing Vite bundle-size warning remains. An independent comparison accepted 33 server results across all tiers and withheld 363 responses with a missing field. The earlier flag examples regenerated byte for byte.

**Limits.** Windows and the separate paid dashboard smoke test were not run. A revised authority matrix requires a new review. The consolidated review brief remains pending.

## 2026-12-28 · W3.4.3 review of PR #78

**Full regression.** All 771 Python tests passed in each of eight configurations and the locked environment. Nine Java tests and 286 Chrome scenarios passed across the browser matrix (104, 66, 58 and 58). ESLint, both TypeScript projects, the production build, Poetry lock check and wheel build passed. The existing Vite bundle-size warning remains.

**Calendar and alerts.** A concurrent hold correction left an obsolete date visible when a flag response contained a newer hold version. The chatbot now hides that date and offers verification. The Chrome regression recovered December 16 in place of December 15. Rejecting a replacement previously hid a known critical event. The warning now identifies the last confirmed report and survives recalculation until a verified correction resolves it.

**Report integrity.** The service and browser accepted a report missing its final page when the remaining entries supported the same count. Both now check the original page total. The API also validates saved reports against the current application, date range and draft during verification. Failed checks leave pending transfer confirmation intact.

**Independent checks.** Seven focused Chrome tests and twelve flag API tests passed. A separate check accepted 80 generated assessments and withheld 720 altered responses. Parallel retries, competing writes, the ten-report limit, file-reference changes, a 20-page report with 100 entries and critical status conflicts behaved as expected. All four financial previews, cached indexes, 60 saved experiment rows and the policy quote comparison passed offline.

**Scope.** Tests ran on macOS with simulated providers. The [live demo PDF](W3.4.3_FLAGS_EVIDENCE.pdf) documents the original live session. No new paid requests, Windows runs or separate paid dashboard smoke tests were performed for this review.

## 2026-12-28 · W3.4.3 exception flag reconciliation

**Demo evidence.** The [four-page report](W3.4.3_FLAGS_EVIDENCE.pdf) shows seven views from the live Chrome run. The screenshots are cropped to the fictional review panels. The report covers distinct IDs, disputed and missing evidence, critical attention and recovery.

**Change.** Added [Exception flags](W3.4.3_DEMO.md) to saved exception drafts. A local check groups IDs across pages, verifies earlier closures and compares the list with the declared count. It checks four RISK-008 sections. Missing or conflicting evidence blocks the tier. Any critical report calls for immediate human attention. The calendar remains independent of flag revisions.

**Live walkthrough.** In Chrome, three successful Mistral requests handled extraction, policy selection and exception review for fictional business file BN-1207. Four receipts supported December 15. The two-page report counted F-101 once and excluded F-102, giving Elevated. A dispute, missing critical status and missing count each withheld the tier. An urgent warning appeared before the final report confirmed High at zero open flags. Verification and recovery restored report v5, four previous assessments and December 15. No flag step called Mistral. Narration and recordings stayed outside the checkout.

**Checks and corrections.** A startup test caught an eager LangGraph import. Loading the policy library only within the enabled workflow restored disabled startup. The first walkthrough briefly collapsed the upload form during checks. The browser now keeps it visible and disabled through a delayed response. A rejected first report no longer offers recovery for a nonexistent record. The production build, lint, both TypeScript projects, Poetry lock check and wheel build passed with the existing bundle-size warning from Vite. All 769 Python tests passed in eight configurations and the locked environment. All nine Java tests passed.

**Browser regression.** All 283 Chrome scenarios passed across four simulated configurations. The first 100 review-enabled Mistral scenarios were rerun with a new delayed-response test after the display fix. All 101 passed. The other configurations passed 66, 58 and 58 scenarios.

**Additional checks.** Four concurrent identical uploads saved one version. Two competing replacements produced one success and one conflict. The ten-report cap allowed recovery and an identical retry. The browser accepted 80 generated assessments and rejected 560 altered responses. Seven regenerated application and flag examples and the four earlier hold examples matched byte for byte. The policy quotes, offline financial previews, cached indexes and 60 saved evaluation rows checked out.

**Limits.** Verification ran on macOS. Windows and the separate paid dashboard smoke test were skipped. A human confirms the exercise report. The software does not authenticate signatures. History expires with the active intake session. Role selection, referral and the consolidated brief remain open.

## 2026-12-28 · W3.4.2 review of PR #77

**Full regression.** All 759 Python tests passed in each of eight configurations and again in the locked environment. All nine Java tests, 279 simulated Chrome scenarios and 22 focused Chrome reruns passed. Lint, both TypeScript projects, the production build, Poetry lock validation and the wheel build passed. The existing Vite bundle-size warning remains. Policy quotes, four financial previews, 73 cached financial chunks and 60 saved experiment rows passed offline checks.

**Findings and fixes.** A rejected register could bring back a date without a fresh policy check. A stale verification could also lower the version after a correction. Both failures reproduced in Chrome. The browser now checks the saved review by GET after a rejection and hides the date if verification fails or the version goes backwards. Two simulated recovery cases also returned HTTP 200 for inconsistent saved evidence. Rechecking the file reference and page order now rejects those records with HTTP 412.

**Additional checks.** All ten hold tests passed. Four simultaneous identical submissions saved one version. Two competing updates produced one success and one conflict. A corrected file reference accepted only its matching register, and reopening the choice cleared the review. The browser accepted ten valid results and withheld 134 altered variants. An independent calendar check matched 1,200 generated registers and their baselines. The four regenerated example PDFs matched the live walkthrough inputs byte for byte.

**Scope.** These checks used fictional records and simulated providers on macOS. The [live evidence](W3.4.2_HOLDS_EVIDENCE.pdf) comes from the earlier walkthrough. This review made no new paid calls. Windows and the separate optional live dashboard smoke test were not run.

## 2026-12-28 · W3.4.2 documented holds and deadline recalculation

**Demo evidence.** The [three-page report](W3.4.2_HOLDS_EVIDENCE.pdf) follows one fictional business file through the live C01 and C02 checks. Five cropped screenshots show how to verify each date without exposing the rest of the desktop.

**Change.** Added a versioned training register to complete exception drafts. The service rechecks sources, matches the application reference and rebuilds the calendar from day zero. The widget independently checks dates and shows the original date, counted weekdays, exclusions and page evidence. The [walkthrough](W3.4.2_DEMO.md) covers the sample generator, consent steps, replacement and recovery.

**Live frontend.** Initial Mistral authentication failed with 401. After a private local key update and service restart, a dedicated Chrome session completed three successful Mistral requests for extraction, policy and exception review. The fictional business file had four receipts. December 9 remained day zero. Two entries for Friday and one weekend entry moved December 15 to 16. Recovery kept the 16th. Replacing the register with a half day restored the 15th. No model requests occurred during those changes. The narrated recording stays local.

**Mac checks.** All 758 Python tests passed in each of eight configurations and in the locked environment, including nine new hold cases. All 130 application tests, nine Java tests, 20 focused browser tests and the complete 277-case simulated Chrome matrix passed. Frontend lint, TypeScript, configuration checks, production build, Poetry validation and wheel build passed. Policy excerpts, four financial previews, the 73-chunk local financial index and 60 saved evaluation rows were checked offline.

**Troubleshooting and limits.** Fixed component styling type errors and separated the production build from browser runs that share its output. The Vite bundle-size warning remains. Windows and unrelated optional live-provider suites were not run. The training register requires a human source check. Durable case history, referral evidence and the consolidated brief remain open.

## 2026-12-23 · W3.4.1 review of PR #76

**Findings and fixes.** Changing the four-day rule during the simulated model call reproduced a stale date. The API now rechecks sources before saving a result and retains the one-call limit if that check fails. The browser now hides findings when the review expires or verification becomes unavailable, restores keyboard focus to **Retry verification** and offers read-only recovery after **Verify again**. An attempt without a saved response directs the reviewer to a manual check.

**Regression checks.** The new API tests and four browser cases exposed the original problems. Two existing policy conflict scenarios needed the unused review status in their simulated responses. All 16 exception tests, 121 application tests and 17 focused Chrome cases then passed. Three additional local checks covered concurrent duplicate requests and outages before and after dispatch. Across three products the frontend accepted 28 matching results and rejected 168 altered variants.

**Full regression on macOS.** All 749 Python tests passed in each of eight configurations and the locked environment. Nine Java tests and 274 simulated Chrome scenarios passed. Lint, TypeScript, production build, Poetry checks, policy quote comparison, four financial previews and offline checks of 330 chunks and 60 saved experiment rows passed. The existing Vite bundle-size warning remains.

**Scope.** The [live screenshots](W3.4.1_EXCEPTION_EVIDENCE.pdf) are from the original implementation. This review used simulated providers. The optional live specialist rerun was blocked before sending data. The paid dashboard smoke test, a new financial benchmark and Windows verification were outside this rerun.

## 2026-12-23 · W3.4.1 Exception and Review Specialist

**Live frontend evidence.** The [Chrome screenshots](W3.4.1_EXCEPTION_EVIDENCE.pdf) show the two fictional business files through extraction, policy selection, local verification and exception review. The partial file had ten cited fields and three receipts. The complete file had eleven cited fields and four receipts. Both completed runs used three live Mistral calls each. One earlier capture stopped after extraction, bringing the capture session total to seven calls. The isolated checks below were separate.

**Change.** The [third specialist](../loan-user-agentic-python-service/src/review/exceptions.py) follows verified policy findings in the existing Application PDF panel. Mistral compares the required and reported document names and selects a next action and its supporting rule. Local checks verify the selection, compute a weekday baseline and bind the draft to the original pages. [D84](DECISION_LOG.md#d84--verify-exception-recommendations-before-displaying-a-draft) explains the limits. Session reset, corrections and evidence changes prevent stale results.

**Live checks.** With simulated intake and policy fixtures, the specialist made two live Mistral calls. The partial business file requested only the cash-flow summary. The complete file reached a draft with four weekdays ending December 15. GET recovery and repeated POSTs made no further calls. The [two-file walkthrough](W3.4.1_DEMO.md) describes the full manual path. Regenerated examples matched both source PDFs. A separate local Chrome check uploaded and validated the complete PDF without sending its text to a provider.

**Focused tests.** Passed 14 specialist tests, 119 application tests and 13 simulated Chrome policy and exception scenarios. A separate check of 14 home, business and personal files varied receipt coverage. The frontend accepted 28 matching selection and recovery responses and withheld 168 altered responses.

**Build and data checks.** Corrected a layout property rejected by TypeScript. Lint, both TypeScript checks, the production build, Poetry lock validation and wheel packaging passed. The existing bundle-size warning remains. The six exported policy clauses matched. Four financial previews passed. Rechecked 330 indexed chunks and 60 saved protocol 8 results offline. The test runner occupied the Vite preview server, so the manual check used the compiled frontend on a separate loopback port.

**Full regression on macOS.** Passed all 747 Python tests in each of eight configurations and again in the locked environment. Nine Java tests, 270 simulated Chrome scenarios and the separate live Mistral dashboard smoke test with three read-only questions passed. Windows and a new paid financial benchmark were outside this run. The baseline assumes no holds. Documented holds, risk flags, referral authority and a consolidated review brief remain open.

## 2026-12-23 · W3.3.5 review of PR #75

**Findings.** Four new tests reproduced two defects. Spacing or indentation hid competing rows in the current and archived tables, allowing model selection. A repeated PDF heading lost its conflict classification on the original page and escaped verification on another page.

**Fixes.** [D83](DECISION_LOG.md#d83--preserve-source-rows-when-detecting-conflicts) records how product matching and citations work together. The parser now checks repeated headings across pages and rejects repeated tables. The browser distinguishes an ambiguous historical row from an absent product. Six new Python tests and an additional browser scenario cover these cases.

**Focused checks.** Passed 48 policy tests, 14 ingestion tests, 105 application tests and nine simulated Chrome policy scenarios. A separate check sent selection, verification and recovery results for complete and partial files across three products through the browser validator. It accepted all 18 valid responses and rejected 18 ambiguous variants. Twelve checks with temporary library copies exercised repeated headings, duplicate targets and overlapping dates during selection and verification. The original training PDFs and [live evidence](W3.3.5_POLICY_EVIDENCE.pdf) are unchanged.

**Full rerun on macOS.** All 733 Python tests passed in each of eight configurations and in the locked environment. Passed nine Java tests, 266 simulated Chrome scenarios and a separate live Mistral smoke test with three read-only dashboard questions. Lint, both TypeScript checks, the production build, lock validation and wheel packaging passed. All six exported policy clauses matched. Four financial previews passed. Rechecked 330 indexed chunks and 60 saved protocol 8 results offline. Vite still warns about bundle size. Windows verification and a new paid financial benchmark were outside this run.

## 2026-12-23 · W3.3.5 handling conflicting policy evidence

**Result.** The policy specialist explains a superseded target, skips matching historical targets and stops for a reviewer when editions overlap or rows compete. [D82](DECISION_LOG.md#d82--compare-targets-after-checking-coverage) describes the selection boundary. The browser checks the earlier citation against its own reviewed sources. **Verify policy** checks both editions again. Recovery retains the original selection.

**Live in Chrome.** The [walkthrough](W3.3.5_DEMO.md) and [three screenshots](W3.3.5_POLICY_EVIDENCE.pdf) show five days replacing seven for the home loan and four days unchanged for the business loan. Both files became complete on December 9. Two extractions and two selections succeeded with Mistral. Each local verification matched four clauses and checked ten rules without a new call. Regenerated PDF text matched both inputs. The temporary dashboard initially blocked reads from the demo port. Restarting the demo Java process with its matching local origin restored the dashboard before recording.

**Regression on macOS.** Passed 42 focused policy tests, 99 application tests, nine Java tests, eight focused Chrome scenarios and all 265 simulated Chrome tests across both providers and review settings. All 727 Python tests passed in each of eight configurations and again in the locked environment. A separate live Mistral dashboard test passed with three read-only questions. Overlaps and competing rules were simulated.

**Other checks and limits.** Lint, both TypeScript checks, production build, Poetry lock and wheel, six source comparisons and four financial previews passed. Rechecked 330 policy chunks and all 60 saved protocol 8 rows offline. Vite still warns about bundle size. Windows, a new paid financial benchmark and the future Week 3 scorecard were outside this run. The historical comparison assumes the reviewed complete-file trigger and table layout. W3.4 still needs to carry unresolved policy issues into a review brief.

## 2026-12-23 · W3.3.4 review of PR #74

**Findings and fixes.** A request with two review identifiers or two revisions could succeed depending on their order. The new API test reproduced a 200 response where 422 was expected. [D81](DECISION_LOG.md#d81--require-an-unambiguous-policy-request) records the input checks. Two Chrome assertions exposed lost keyboard focus when the progress indicator replaced the button. Verification now returns focus to the next action if the user has stayed in place.

**Focused rerun.** Passed 92 application tests and six simulated Chrome policy scenarios. In a separate local check, partial and complete home, personal and business files each went through selection, two fresh source checks and recovery. Each used one simulated policy call. Rechecking the training PDFs preserved the saved answers and pending transfers in all six cases.

**Build and data checks.** Passed nine Java tests, lint, both TypeScript checks, the production build, Poetry lock validation and wheel packaging. Retried packaging with the local Poetry 2.5 tool and cache after the default tool could not reach PyPI. All six exported clauses matched. Four financial previews passed. Rebuilt 330 policy chunks in memory and compared them with the saved index. Verified all 60 saved protocol 8 rows offline. No completed protocol 9 run was available. Vite still warns about bundle size.

**Full regression on macOS.** All 720 Python tests passed in each of eight provider, review and retrieval-detail configurations and again in the locked environment. Chrome passed 263 simulated tests across both providers with review on and off, plus a separate live Mistral test with three read-only dashboard questions. Windows, the paid financial benchmark and the future Week 3 scorecard were outside this run.

## 2026-12-23 · W3.3.4 policy verification

**Implemented.** [Verify policy](W3.3.4_DEMO.md) checks the saved result against the current intake evidence and rereads the training library without a model call. The browser checks full clause text against reviewed references. Failed checks hide the answer, including after an intake refresh. The original selection remains available for recovery. [D80](DECISION_LOG.md#d80--verify-saved-findings-against-fresh-sources) records the tradeoff.

**Live frontend.** Two fictional files used two successful Mistral extractions and two successful policy selections. The [evidence PDF](W3.3.4_POLICY_EVIDENCE.pdf) shows three receipts, two clauses and three rules for the missing cash-flow summary. Adding its December 9 receipt supported four clauses, ten rules and a four-business-day target. Both local checks succeeded. The 14-step narration and private recap stay outside Git.

**Regression checks on macOS.** Passed 91 focused application tests and six simulated policy scenarios, including a changed quote and target that agreed with each other. Passed all 719 Python tests in each of eight configurations and the locked environment, 263 simulated Chrome tests, a separate live Mistral dashboard test and nine Java tests. Lint, both TypeScript checks, production build, Poetry lock check and wheel build passed. Offline checks covered four financial previews, 330 policy chunks and 60 saved comparison rows.

**Corrections and limits.** Moved layout properties into the supported style prop after a TypeScript error. Opened the private guide directly in Chrome after a cross-site request was rejected. Following an app update, restarted all three services and checked availability. A restart clears temporary reviews. Vite still warns about bundle size. Windows, a fresh live financial comparison and the final Week 3 scorecard remain unverified. Policy conflicts are next. Attachment quality still requires human review.

## 2026-12-23 · W3.3.3 policy rule selection and conditions

**Implemented.** Mistral selects complete product rows and the sentences governing required items, missing evidence and conditional timing in one policy call. The service verifies each reference. The chatbot checks the response and shows the matching conditions and pages under **View rules**. [D79](DECISION_LOG.md#d79--require-evidence-for-each-policy-condition) records why revised wording requires review.

**Live frontend.** The [walkthrough](W3.3.3_DEMO.md) and [evidence PDF](W3.3.3_POLICY_EVIDENCE.pdf) compare two fictional business applications. The first cited 10 fields and three receipts. It requested only the cash-flow summary and withheld timing. The second cited 11 fields and four receipts. December 9 was day zero for the Enterprise desk’s four-business-day target. Two extractions and two policy selections returned successfully. The initial file picker stalled before extraction. Using the Mac picker completed both runs. The locally narrated guide and logs stay outside Git.

**Regression checks on macOS.** All 85 focused application tests and five simulated policy scenarios passed. The browser rejected 17 altered responses and recovered through GET alone. The full run passed 713 Python tests in each of eight configurations and the locked environment, 262 simulated Chrome tests, a separate live three-question Mistral dashboard test and nine Java tests. Lint, both TypeScript checks, the production build, Poetry lock verification and wheel build passed. Four financial previews, 330 policy chunks and 60 saved comparison rows were checked offline.

**Corrections and limits.** Fixed a misplaced test assertion, a typography type error and a missing wait in a mobile assertion. Serialized overlapping builds. Vite still warns about bundle size. Windows, a new live financial benchmark and the final Week 3 scorecard remain unverified. A receipt does not establish attachment quality. Deadline calculations, exception review and sign-off remain separate.

## 2026-12-23 · W3.3.2 review of PR #72

**Findings and fixes.** A shortened quote could hide an expected application date. Internally consistent dates and pages could disagree with the intake. The browser accepted changed edition windows that still covered the date. [D78](DECISION_LOG.md#d78--verify-policy-dates-against-independent-sources) checks the source line, binds the checklist to the selected evidence and original training snapshot, and compares browser citations with the public manifest. The [original demo PDF](W3.3.2_POLICY_EVIDENCE.pdf) is unchanged.

**Regression evidence.** The original code failed seven Python assertions and one simulated Chrome scenario. After the fixes all 79 focused application tests and five policy browser scenarios passed. The browser rejected twelve altered responses before a GET recovered the verified result. There was one policy POST.

**Full rerun on macOS.** All 707 Python tests passed in each of eight configurations and the locked environment. All 262 simulated Chrome checks, the separate three-question live Mistral dashboard test and nine Java tests passed. Lint, application and Vite configuration type checks, production build, Poetry lock and wheel verification passed. Vite still warns about bundle size. Four financial previews, 330 policy chunks and 60 saved comparison rows verified offline. Windows, the live policy walkthrough and a fresh paid financial comparison were outside this rerun.

## 2026-12-23 · W3.3.2 dated policy retrieval

The [live demo evidence (PDF)](W3.3.2_POLICY_EVIDENCE.pdf) shows how a one-day change in the application date affected the same home-loan checklist.

**Change.** [D77](DECISION_LOG.md#d77--select-editions-using-the-dates-they-govern) selects reviewed editions for the product, application date and last required receipt. The existing widget shows the source dates, pages and effective windows. See [Week 3 coverage](WEEK3_COVERAGE.md) for remaining work.

**Live verification.** The [home loan comparison](W3.3.2_DEMO.md) used three successful Mistral requests in Chrome. Each extraction returned eleven cited fields. December 1 matched the five-day rule. November 30 required manual review without a policy call. The verified result survived an unchanged recheck. The native picker worked when extension upload was unavailable. The local narration and logs remain outside Git.

**Regression checks on macOS.** All 42 focused backend tests and 702 Python tests in each of eight configurations plus locked dependencies passed. All 262 simulated Chrome tests, a separate live Mistral dashboard smoke test and nine Java tests passed. Lint, TypeScript and production build passed after replacing an unsupported array method. Vite warned about bundle size. Poetry lock and wheel verification, four financial previews, 330 policy chunks and 60 saved evaluation rows passed. No Windows run, new paid benchmark or full Week 3 scorecard was performed.

## 2026-12-23 · W3.3.1 review of PR #71

**Findings and fixes.** [D76](DECISION_LOG.md#d76--keep-policy-results-tied-to-their-evidence-and-workflow) addresses three failures. A shortened quote could hide a pending or rejected receipt. The supervisor could accept a finding from the other policy workflow. A checklist could disagree with the cited row. The service checks the original receipt line, separates live and sample transitions and verifies the final checklist before saving it. The browser checks the rows again, preserves an unchanged result across rechecks or canceled edits and drops it after a saved change.

**Regression evidence.** Before the fix, nine Python assertions and two Chrome scenarios failed. An initial fix also flagged identical repeated quotes. Checking each occurrence for conflicting status restored that case. All 37 focused Python tests, 69 application tests and four focused Chrome scenarios passed. Three additional local API checks used simulated model responses. The [two demo files](W3.3.1_DEMO.md) produced three of four and four of four receipts respectively. Only the complete file showed four business days. An expected receipt with a shortened quote blocked the policy call. The [original live evidence](W3.3.1_POLICY_EVIDENCE.pdf) is unchanged.

**Full rerun on macOS.** All 697 Python tests passed in each of eight configurations and the locked environment. All 261 scripted Chrome checks, the separate live Mistral dashboard smoke test and nine Java tests passed. Lint, TypeScript, production build, Poetry lock and wheel verification passed. Vite warned about bundle size. Four financial previews passed, 330 policy chunks matched and all 60 saved evaluation rows verified offline. This review did not rerun Windows, the live policy walkthrough or the paid financial benchmark.

## 2026-12-23 · W3.3.1 Policy Specialist Agent

The [live demo evidence (PDF)](W3.3.1_POLICY_EVIDENCE.pdf) includes six Chrome captures of the partial application, the updated file and the cited policy clauses.

**What changed.** [D75](DECISION_LOG.md#d75--verify-the-policy-selection-before-comparing-receipts) adds a consented policy step to a ready Application PDF revision. The [specialist](../loan-user-agentic-python-service/src/review/policy.py) verifies Mistral's selection against the training tables and compares the cited receipt dates locally. The [widget](../loan-user-frontend/src/components/ApplicationPolicy.tsx) shows missing receipts, the review desk and the conditional timing rule. It supports read-only recovery. Changing an answer invalidates the result.

**Live checks.** The [two-file walkthrough](W3.3.1_DEMO.md) reproduced a missing cash-flow summary and a complete business file in Chrome. The complete run cited 11 of 11 fields and all four receipts. The four-business-day target, day-zero condition and hold rule matched the original pages. Two earlier windows closed during the partial example. Five live Mistral calls succeeded across both files, including one repeated extraction. The captioned replay and locally generated narration were checked separately. No deadline, attachment authentication, credit decision or durable case was produced.

**Regression checks on macOS.** All 66 focused application tests, three focused browser scenarios, 693 Python tests in each of eight configurations and the locked environment, 260 scripted Chrome tests, the separate live Mistral smoke test and nine Java tests passed. A TypeScript styling error was fixed and the browser launcher was retried with the installed Maven path. Lint, TypeScript, production build, Poetry lock and wheel checks, four financial previews, 330 reproduced policy chunks and 60 saved evaluation rows passed. Vite warned about bundle size. Windows, the future 30-case evaluation and a new paid financial benchmark were outside this run.

## 2026-12-22 · W3.2.4 review of PR #70

**Findings and fixes.** A numeric-only model value could pair CAD 49,000 with USD from another page or hide a difference between fixed and variable rates. Using the first match in a quote could also select the wrong occurrence of a repeated number. Five new Python tests and one Chrome scenario reproduced these problems. [D74](DECISION_LOG.md#d74--preserve-units-in-intake-evidence) keeps adjacent qualifiers only when the quote supports them. Incomplete or ambiguous citations now flag the affected page and prevent a ready result.

**Live recheck.** Each of the [three fictional applications](W3.2.4_DEMO.md#follow-up-verification-for-pr-70) used one fresh Mistral call through the API. The disputed application still needed its file reference. The letter still needed evidence for the typed rate. The fully cited term sheet retained CAD 64,000 and 7.25% fixed. All rechecks and edits ran locally. The [original walkthrough PDF](W3.2.4_INTAKE_EVIDENCE.pdf) remains unchanged.

**Verification on macOS.** All 55 focused application tests and nine focused Chrome scenarios passed. The 682 Python tests passed in each of eight configurations and again with locked dependencies. Chrome passed 257 scripted checks (75 and 66 with review enabled, 58 per provider disabled) plus the separate live Mistral smoke test. All nine Spring tests, frontend lint, TypeScript, production build, Poetry lock and wheel checks passed. Four financial previews passed, 330 policy chunks matched and all 60 saved financial rows verified offline. Vite still warns about bundle size. Windows and a fresh paid benchmark were outside this run.

## 2026-12-22 · W3.2.4 complete intake validation

The [live demo evidence (PDF)](W3.2.4_INTAKE_EVIDENCE.pdf) shows the missing rate, the selected amount and the fully cited term sheet.

**What changed.** [D73](DECISION_LOG.md#d73--check-evidence-on-every-intake-revision) adds an [intake check](../loan-user-frontend/src/components/ApplicationIntake.tsx) to the Application PDF panel. It covers the seven core fields and any additional fields returned by the specialist. The service checks the current revision on a read or save. A cited choice can resolve a conflict. Typed answers and unresolved page checks still need evidence. The browser rejects inconsistent statuses and field lists, and shows which values came from which pages. Policy requirements, deadlines and durable cases remain open.

**Live results.** The [narrated walkthrough](W3.2.4_DEMO.md) used three fictional files in Chrome. The letter remained at 8 of 9 fields cited after entry of an example rate. Selecting page 2 moved the disputed file from 10 to 11 of 12 cited. The model missed its reference. The term sheet had 9 of 9 and remained ready on recheck. The recorder lost the first letter response after Mistral returned successfully. The resumed recording used visible browser results. Four live extractions including that repeat succeeded. Edits and rechecks added zero provider calls. The demo used a separate local API port to preserve older sessions. The private replay and narration stay outside the repository.

**Verification on macOS.** Four new API tests failed before implementation. All 50 focused application tests then passed. All 677 Python tests passed in each of eight configurations and again with locked dependencies. Chrome passed eight focused scenarios and 256 scripted checks (74 and 66 with review enabled, 58 per provider disabled), plus a separate live Mistral smoke test. Nine Spring tests, frontend lint, TypeScript, the production build, Poetry lock and wheel checks passed. Four financial previews passed, both strategies reproduced 330 policy chunks in total and all 60 saved evaluation rows verified offline. Vite still warns about bundle size. Windows and a new paid benchmark were outside this run.

## 2026-12-22 · W3.2.3 review of PR #69

**Findings and fixes.** Two API tests and two browser scenarios initially failed. The service accepted CAD 49,000 paired with USD. The widget could also accept a save that replaced an earlier selection with a different page or reload older answers. [D72](DECISION_LOG.md#d72--validate-related-answers-together) keeps each cited amount's explicit currency with its evidence and checks either order of entry. The widget now validates the revision and unchanged answers before displaying a save. Recovery reads the same receipt again.

**Live checks.** The [two fictional applications](W3.2.3_DEMO.md#follow-up-verification-for-pr-69) each used one fresh Mistral call through the API. Saving, replaying, rejecting a stale edit, reopening and checking the original extraction used no additional calls. A reviewer still needs to check the PDF. Answers expire with the in-memory receipt.

**Verification on macOS.** All 46 focused tests passed. All 673 Python tests passed in each of eight configurations and again with locked dependencies. Chrome passed 253 scripted checks (71 and 66 with review enabled, 58 per provider disabled) plus a separate read-only live Mistral smoke test. Nine Spring tests, lint, TypeScript, production build, Poetry lock and wheel inspection passed. Four financial previews passed, 330 policy chunks matched and 60 saved evaluation rows verified offline. Vite still warns about bundle size. Windows and a new paid financial comparison were outside this run.

## 2026-12-22 · W3.2.3 application clarification

The [live demo evidence (PDF)](W3.2.3_CLARIFICATION_EVIDENCE.pdf) documents both fictional applications and includes the final Chrome view of the letter.

**What changed.** [D71](DECISION_LOG.md#d71--keep-clarification-separate-from-extracted-evidence) keeps reviewer answers on the in-memory extraction receipt. The [chatbot panel](../loan-user-frontend/src/components/ApplicationClarifications.tsx) asks about conflicts, uncertain fields and missing information. Reviewers can defer, answer, edit or reopen a question. The API checks the session, validation, extraction, revision and source evidence. The original extraction stays intact. A lost reply can be checked with a read-only request.

**Live results.** The [narrated Chrome walkthrough](W3.2.3_DEMO.md) used two fictional files and two live Mistral calls. Selecting and reopening the disputed amount preserved both page quotes. Deferring the missing rate, rejecting an invalid rate and entering an example with a percent sign used no additional model calls. The optional purpose was absent from the letter on this run. Typed answers remain reviewer statements. This step covers field clarification only. Policy checklists, durable resume and the end-to-end scorecard remain open.

**Verification on macOS.** All 43 focused tests passed. The full suite passed 670 Python tests in each of eight configurations and in the locked environment. The two new Chrome tests initially expected four questions. The simulated provider also flagged currency, yielding five. Both corrected tests passed, followed by 252 scripted Chrome checks (70 and 66 with review on, 58 per provider off) and a separate live read-only Mistral smoke test. Nine Spring tests, lint, TypeScript, production build, Poetry lock and wheel inspection passed. Four financial previews passed, both policy strategies reproduced 330 chunks in total and 60 saved evaluation rows verified offline. The browser suite held the Vite preview lock, so the live demo used the production build on a separate loopback server. Windows and a new paid financial comparison were outside this run.

## 2026-12-22 · W3.2.2 review of PR #68

**Findings and fixes.** Seven new Python tests initially reported 15 failures, including subtests. A short quote could turn `USD 50 000` into 50, `.75%` into 75% or `twenty-five years` into five years. The checker now inspects the surrounding page text before accepting a value. A run with fields must record one model call and a consistent supervisor decision before the service saves a receipt. The application routes reject nonlocal browser origins. Oversized page text and prompts stop before model contact. Chrome now asks for a shorter file without offering recovery. See [D70](DECISION_LOG.md#d70--check-complete-values-before-saving-extraction-results).

**Live extraction.** Regenerated all five fictional demo PDFs. The PDF renderer reported font cache warnings and the generator's checks passed. One Mistral call through the application API extracted USD 50,000 requested, USD 75,000 purchase price and a 60-month term from the request letter. The rate stayed missing. Receipt recovery returned the same fields with zero new calls. The [original Chrome evidence](W3.2.2_EXTRACTION_EVIDENCE.pdf) remains available.

**Verification on macOS.** All 38 focused application tests passed. All 665 Python tests passed in each of eight configurations and again in the locked environment. Chrome passed 250 scripted checks across four configurations (68 and 66 with review enabled, 58 per provider disabled) plus the separate read-only live Mistral smoke test. Nine Spring tests, frontend lint, TypeScript, production build, Poetry lock and wheel inspection passed. Four financial previews passed, 330 policy chunks matched and all 60 saved evaluation rows verified offline. Vite still warns about large bundles. Windows and a fresh paid 60-run evaluation were outside this run.

## 2026-12-22 · W3.2.2 model-driven extraction

The [three-page demo evidence (PDF)](W3.2.2_EXTRACTION_EVIDENCE.pdf) shows the final Chrome results and the fields a reviewer still needs to check.

**What changed.** [D69](DECISION_LOG.md#d69--extract-cited-facts-from-fictional-page-text) replaces the initial heading classifier. [The specialist](../loan-user-agentic-python-service/src/review/extraction.py) gives Mistral numbered fictional page text after separate consent. It returns literal field candidates, uncertainty and citations for a fixed business schema, including purchase price and purpose. No heading or product lookup selects values. Local checks validate spans and normalize typed evidence, including terms written in words. The [walkthrough](W3.2.2_DEMO.md) explains how to reproduce the examples.

**Live Chrome results.** Each of the three final extractions made one successful Mistral request. The letter returned eight supported fields including USD 50,000 requested, USD 75,000 purchase price, 60 months and the purpose. It correctly left the rate missing. The table returned eight supported fields including CAD 64,000 requested, CAD 92,000 invoice and a 7.25% fixed rate. It left the intake date missing on the final run. The two-page case showed 11 supported fields plus a conflict, retaining both USD 48,000 on page 1 and USD 49,000 on page 2. Expanding evidence and supervisor details added no submissions. Chrome evicted some diagnostic response bodies, so verification used rendered values, HTTP status, provider request counts and independent API tests.

**Findings.** An early letter omitted purpose. A second amount marked uncertain was hidden. Another run combined noncontiguous text into a citation. The prompt now requests use of proceeds and separates named document receipts. A value on the correct page with a mismatched quote is withheld and flagged for review. A nonexistent value or wrong page stops the extraction. Alternative cited values survive a disagreement even if one is uncertain. Tests cover those cases, partial numbers, duplicate keys and reset of sharing consent when a file changes.

**Verification on macOS.** All 658 Python tests passed in each of eight provider, review and retrieval-detail configurations and again in the locked environment. Chrome passed 67 scripted Mistral and 66 scripted OpenAI checks with review enabled and 58 per provider with it disabled. A separate read-only live Mistral smoke test passed. Nine Spring tests, frontend lint, TypeScript, production build, Poetry lock and wheel inspection passed. The first wheel build could not fetch a build dependency. Reusing the project cache succeeded. Vite still reports large chunks. Four offline financial previews, 330 policy chunks and all 60 recorded version 8 evaluations passed. Windows and a new paid financial benchmark were not run.

**Limits.** Only fictional, text-based applications are in scope. A valid citation does not prove semantic accuracy. The table's intake date varied between live runs. Output may omit information, especially on complex layouts. The app makes no lending decision, saves no durable case and has no OCR.

## 2026-12-22 · W3.2.2 initial heading classifier, superseded by D69

**What changed.** The [code walkthrough](W3.2.2_DEMO.md#how-the-code-creates-the-specialist) follows the explicit React action through FastAPI, the LangGraph supervisor, the specialist and the local evidence checks. A matching successful validation is required. Only approved headings reach Mistral. Short supported rows, physical pages and field statuses remain in the local session receipt. Recovery uses no new upload or model request. [D68](DECISION_LOG.md#d68--classify-labels-and-bind-values-locally) records the privacy and layout trade-off.

**Live narrated Chrome demo.** Two separate fictional applications each used one fresh Mistral classification. The first displayed 13 supported fields. The requested amount was USD 48,000 on page 1 and net operating cash flow was 5,150 on page 2. The disputed copy showed 12 supported fields plus a conflict between USD 48,000 and USD 49,000. Both quotes remained visible without choosing a value. Expanding references and supervisor details made no additional submissions. The two runs used four local POSTs in total, including validation. Chrome evicted the diagnostic copies of response bodies. The rendered results and automated API checks provided verification.

**Findings.** An initial live check classified the cash-flow summary as a numeric figure. The specialist withheld the result. Clarifying the difference between document titles and cash amounts fixed the rerun. A browser assertion initially matched the same quote under both amount and currency. It now checks the expanded row only.

**Verification on macOS.** All 654 Python tests passed in each of eight configurations and the locked environment. Chrome passed 67 scripted checks with Mistral and 66 with OpenAI when review was enabled, plus 58 per provider disabled. The separate live Mistral smoke test passed. Nine Spring tests, lint, TypeScript, production build, Poetry lock and wheel inspection passed. Four offline financial previews passed, 330 policy chunks matched and all 60 saved rows reproduced. Vite still warns about chunks over 500 kB. Windows and a fresh paid 60-run comparison were outside this step.

**Limits.** Extraction supports short labeled training rows, up to 48 recognized rows and 64 KiB of extracted text. There is no OCR or free-form document understanding. Missing labels stay unknown. Clarification, policy checks and persistent cases remain future steps.

## 2026-12-22 · PR #67 review

**Findings.** The widget offered a local upload even for a remote chat API. A lost response let the user repeat the entire upload with a new ID, potentially cancelling a newer pending transfer. Cancelling a request released the upload slot while its parser was still running. New regression tests failed before the changes. [D67](DECISION_LOG.md#d67--recover-a-completed-pdf-check-without-resubmitting-the-file) records the recovery decision.

**Fixes and demonstration.** At `39c68ea`, the picker requires a loopback API, refuses redirects and enforces the training caps. A cancelled worker keeps its slot until it exits. In an isolated Chrome run the scan failed on page 2. The text copy passed, but we deliberately dropped its response. **Recover result** used a single read-only GET with no upload body. Recovery preserved the newer proposal in the API test. Missing or expired receipts require a new confirmation. See [screenshots on pages 1 and 2 and test results on page 3](W3.2.1_UPLOAD_EVIDENCE.pdf).

**Verification on macOS.** All 640 Python tests passed in each of eight configurations and the locked environment. Each simulated provider passed 65 Chrome tests with review enabled and 58 disabled, for 246 executions. Both enabled suites ran again after the cancellation fix. A separate read-only live Mistral browser smoke test passed. No application data went to Mistral. Nine Spring tests, lint, TypeScript, production build and the Poetry lock check passed. All 63 Python sources in the wheel matched the checkout. Four offline previews passed, 330 policy chunks matched and all 60 saved financial rows reproduced. Vite warned about chunks over 500 kB. Windows and a fresh paid 60-run comparison were outside this review.

## 2026-12-22 · W3.2.1 application document upload and validation

The [original validation report](https://github.com/ynvbalu/loan-user-chatbot/blob/f79e1b353089ea78edc9c9d498df6d8ada100389/docs/W3.2.1_UPLOAD_EVIDENCE.pdf) shows the two Chrome results side by side on page 1 and summarizes checks and limitations for `47d8431` on page 2.

**Goal.** Catch unreadable application pages before a specialist tries to extract fields. The [application guide](../loan-user-agentic-python-service/README.md#application-pdf-check) covers the new **Review file → Application PDF** panel, training data confirmation, limits, replacement and reset. The server discards the PDF and page text after checking them. It keeps a digest and a short result in the session for retries.

**Live frontend.** In Chrome, a fictional two-page application with an image on page 2 prompted a replacement and identified that page. The text-based copy passed both pages. Selection alone sent nothing. Each confirmed upload made one local validation request, with no chat, model, indexing or loan operations. The separate read-only Mistral browser smoke test passed.

**Reproduction.** The [narrated walkthrough](W3.2.1_DEMO.md) pairs each action with a spoken cue and covers the optional macOS voice. The [generator](../e2e/generate_application_pdfs.py) recreates the fictional application and its image-only second page outside the checkout. Verified all four rendered pages, checked that an existing directory is refused and repeated the replacement in Chrome with fresh outputs. Both requests returned HTTP 200 with the expected outcomes. The focused rerun passed 10 API and three browser tests.

**Verification on macOS.** All 637 Python tests passed in each of eight scripted configurations and in the locked environment. Chrome passed 63 tests with review enabled and 58 disabled for each of two providers, covering 242 executions. Chrome intermittently discarded request or response bodies in DevTools. The final tests check HTTP status, rendered results and mismatched receipts in the browser and verify uploaded bytes on the server. Nine Spring tests, frontend lint, TypeScript, the production build, the Poetry lock check, wheel inspection and four offline financial previews passed. Reproduced 330 policy chunks and matched the saved 60-row comparison. Vite still reported chunks over 500 kB. Windows and a fresh paid comparison were outside this run.

**Limits and next step.** Users confirm that the document is fictional. The checker cannot verify that declaration. It checks for at least three letters per page without OCR, so a page with only numbers may fail and a scan with a text header may pass. W3.2.2 will extract fields with page references. No case is saved at this stage.

## 2026-12-22 · PR #66 review

**Findings and fixes.** New tests reproduced contradictory retrieval metadata, repeated extracts under different IDs, duplicate citations in the widget, rejected rankings still visible and a retry prompt when a worker stopped before searching. The [public contracts](../loan-user-agentic-python-service/src/review/public_contracts.py) check the collection, eligible count and source filters even on empty results. The [widget](../loan-user-frontend/src/services/review.ts) hides inconsistent details and shows the manual stop. Two different extracts from the same location can still be cited together.

**Live checks.** At `6b0a67a`, three fresh Mistral API checks reproduced the two citations and one clarification from the earlier frontend run. Each replay returned matching evidence, decisions and validation with zero search or model calls. Session reset cleared all three receipts. The separate live browser smoke test passed. See page 3 of the [validation report](W3.1.5_VALIDATION_EVIDENCE.pdf).

**Verification on macOS.** All 627 Python tests passed in each of eight scripted configurations and the locked environment. Each scripted provider passed 60 Chrome tests with review enabled and 58 disabled. Nine Spring tests, lint, TypeScript, the production build, four offline financial previews, the Poetry lock check and wheel inspection passed. The wheel build succeeded after restoring access to the package index. Checked all 73 indexed passages, reproduced 330 policy chunks and matched the saved 60-row CSV. Vite flagged chunks over 500 kB and LangChain warned about the existing chat history class. Windows and a new paid 60-run comparison were outside this review.

## 2026-12-22 · W3.1.5 shared state and specialist validation

The [validation report (PDF)](W3.1.5_VALIDATION_EVIDENCE.pdf) records the three live frontend results and the test matrix for `43f01ea`. A pre-commit rerun of all 624 Python tests with both flags enabled and scripted Mistral passed, along with lint and TypeScript.

Each review starts with isolated [working state](WEEK3_IMPLEMENTATION_PLAN.md#w315--shared-state-and-specialist-validation). Intake, policy, retrieval and assessment now validate inputs and outputs. The server holds the original evidence and rejects stale or inconsistent updates. In **Loan assistant → Review file**, expand **Validation checks** under a result to see the checks and counts. See the [walkthrough](../loan-user-agentic-python-service/README.md#explicit-file-review).

**Live Mistral on macOS.** Three fresh Chrome reviews each made one search and one model assessment. Each retrieved five passages. Regulation X cited § 1024.40(a)(1) in 1.48 s. The archived VA manual supplied no evidence of current staffing in 1.06 s and cited § 2.05 on page 17 for default after reinstatement in 1.23 s. Each supported answer selected one passage. The separate read-only Mistral browser smoke test passed.

**Regression checks.** All 624 Python tests passed in each of eight scripted configurations and again with locked dependencies. Each scripted provider passed 55 Chrome tests with reviews disabled and 57 enabled. Nine Spring tests, lint, TypeScript, production build, lockfile validation, wheel inspection and four offline financial previews passed. Reproduced 330 policy chunks and the saved 60-row evaluation CSV byte for byte.

**Findings and limits.** The first contract rejected the index's citation title. Added the field and checked all 73 indexed passages before the demo. One Chrome suite failed during Vite startup while a build ran. Both enabled suites passed when rerun separately. Vite still warns about chunks over 500 kB. Windows checks and a new paid 60-run comparison were outside this run. PDF intake and saved case recovery remain planned.

## 2026-12-21 · PR #65 review

**Findings and fixes.** Regression tests reproduced a crash on an empty sample update, acceptance of inconsistent supervisor history, assessment of mixed or stale passages and display of citations with contradictory usage. The [supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) checks the starting reason and prior call budget. The [review graph](../loan-user-agentic-python-service/src/review/evidence.py) stops before sending an invalid shortlist to Mistral. The [widget](../loan-user-frontend/src/services/review.ts) checks the recorded calls and the pinned edition. All 73 passages in the current index passed validation.

**Live checks.** At `ba1488f`, three Mistral API checks reproduced the original frontend outcomes. Each replay returned the same supervisor decisions with zero model and tool calls. Reset made all three receipts unavailable. The separate live browser smoke test passed. Page 4 of the [evidence report](W3.1.4_SUPERVISOR_EVIDENCE.pdf) records the rerun.

**Verification on macOS.** All 614 Python tests passed in each of eight scripted configurations and the locked environment. Each provider passed 55 Chrome tests with reviews enabled and 53 disabled. Nine Spring tests, lint, TypeScript, build, Poetry lock validation, wheel inspection and four offline financial previews passed. The 330 policy chunks and 60 stored evaluation rows matched. Vite still warns about bundles over 500 kB. Windows and a fresh paid 60-run comparison were outside this review.

## 2026-12-21 · W3.1.4 supervisor transitions

[Review evidence (PDF)](W3.1.4_SUPERVISOR_EVIDENCE.pdf) includes the transition diagram, live frontend results, citation links and test matrix for commit `312ba6d`.

Both review graphs now return to a [supervisor](../loan-user-agentic-python-service/src/review/supervisor.py) before each step. Empty searches skip model assessment, unsupported questions prompt clarification and an unverified selection stops for manual inspection. The [public panel](../loan-user-frontend/src/components/EvidenceReview.tsx) displays the actual route and **Supervisor decisions**, including on replay. Only a sample policy lookup can retry automatically. See the [widget guide](../loan-user-agentic-python-service/README.md#explicit-file-review).

**Live Mistral on macOS.** Three new frontend reviews each recorded one search and one model call. The CFPB review cited § 1024.40(a)(1) in 1.29 s. The archived VA manual could not establish current staffing and the supervisor requested clarification in 0.98 s. A question about default after reinstatement cited § 2.05 on page 17 in 1.19 s. Both supported reviews selected one of five passages. The separate read-only Mistral browser smoke test also passed.

**Regression checks.** All 609 Python tests passed in eight scripted configurations and again with locked dependencies. Chrome passed 54 tests with reviews enabled and 52 disabled for each of Mistral and OpenAI. Nine Java tests, lint, TypeScript, the production build, lockfile validation, wheel inspection and four offline financial previews passed. The 330 policy chunks and 60 saved evaluation rows matched. Vite still warns about bundles over 500 kB. Windows and a new paid 60-run comparison were not run. Shared case contracts, uploads and persisted human review remain future work.

## 2026-12-21 · PR #64 review

**Findings and fixes.** A question about reinstatement after default could select a passage about the reverse sequence. The [assignment check](../loan-user-agentic-python-service/src/rag/financial_clauses.py) now distinguishes both sequences, and the [evidence guard](../loan-user-agentic-python-service/src/rag/financial_guards.py) requires the requested order. A lost reply could trigger another paid lookup after receipt eviction. [Recovery](../loan-user-agentic-python-service/src/api/review.py) now checks for the original receipt before consuming a turn. Reopening the panel after a source disappeared could switch to offline samples and lose the question. The [widget](../loan-user-frontend/src/components/ChatbotWidget.tsx) keeps the chosen mode and disables submission until the source is available. Regression tests reproduced all three problems before the fixes.

**Verification on macOS.** All 600 Python tests passed in each of eight scripted configurations and again with the locked dependencies. Each provider passed 52 Chrome tests with the graph on and 50 with it off. All nine Spring tests, lint, TypeScript, production build, Poetry lock validation and the wheel contents check passed. The isolated wheel build needed a retry with access to PyPI. Vite warned about bundles above 500 kB. Four offline financial previews, 330 policy chunks and the 60-row replay matched the baseline.

**Live Mistral checks.** The read-only browser smoke test passed against the isolated loan database. Separately, the public review API cited CFPB § 1024.40(a)(1) and the archived VA manual § 2.05 on page 17. Recovering each saved reply made zero new model or tool calls. After reset both recovery requests returned 410. Windows and a new 60-run paid evaluation were outside this check.

## 2026-12-21 · W3.1.3 live public document review

**Implemented locally.** [Review file](../loan-user-agentic-python-service/README.md#explicit-file-review) now offers the reviewed CFPB and archived VA collections when configured. The [live graph](../loan-user-agentic-python-service/src/review/evidence.py) retrieves passages, assesses support and returns verified quotations or stops for insufficient evidence. The [panel](../loan-user-frontend/src/components/EvidenceReview.tsx) shows the observed path, model calls, duration, edition and optional retrieval details. No automatic fallback to examples, loan tools or another paid search.

**Live verification.** The first VA request retrieved the specific rule at rank one but cited the general passage on page 16. A regression reproduced the issue with the noun “reinstatement” and the phrase “assigned the case.” The check now recognizes the event and requires the correct order. The identical question then cited § 2.05 on page 17 of the 2017 archive in 1.16 seconds. CFPB Regulation X returned § 1024.40(a)(1) from the 2023 edition in 1.03 seconds. Each successful example used a fresh embedding and a Mistral model call, selecting one of five passages. These results demonstrate public evidence review only. No borrower files, underwriting decisions or loan changes were involved.

**Regression on macOS.** All 598 Python tests passed in each of eight configurations. Both scripted providers passed 50 Chrome tests apiece with the graph on and 48 apiece with it off. The live checks above ran separately in the frontend. All nine Spring tests, lint, TypeScript and build passed after fixing component styling props. Vite warned about bundle size. The four financial previews, 330 chunks and 60-row offline replay matched. Windows and a fresh 60-run paid evaluation were outside this check.

## 2026-12-21 · W3.1.3 initial offline routing

**Implemented locally.** The [chatbot panel](../loan-user-frontend/src/components/FileReview.tsx) starts a named example through a [dedicated API](../loan-user-agentic-python-service/src/api/review.py). Selecting a sample preserves the draft. Starting a review consumes any pending transfer confirmation under the chat lock. Retries use a separate receipt so they cannot evict business replies. [D62](DECISION_LOG.md#d62--require-an-explicit-review-action) explains the choice.

**Checks and fixes.** Initial tests reproduced the missing route and a direct review request reaching the agent. The two chat endpoints now give directions for requests such as “Review this loan application” when enabled. Fixed TypeScript component errors and compacted the controls after checking the layout on a phone-sized screen. Try [Missing item, One timeout and Policy outage](../loan-user-agentic-python-service/README.md#explicit-file-review) and use **Back to chat** to return to the composer.

**Verification on macOS.** All 594 Python tests passed in each of eight configurations covering both scripted providers, retrieval details and the graph on and off. All 594 also passed with locked dependencies. For each provider Chrome passed 49 scenarios with the graph on and 47 with it off. All nine Spring tests, lint, TypeScript and production build passed. Vite warned about bundles over 500 kB. Four offline financial previews passed, all 330 policy chunks matched and replay reproduced the 60-row financial CSV.

**Limits.** No Windows or paid provider run. The [scripted graph](WEEK3_IMPLEMENTATION_PLAN.md#w313--explicit-workflow-routing) runs locally with sample documents and policy responses. Real file intake, verified policy lookup within the workflow, saved cases and human decisions remain planned. W3.1.4 covers supervisor transitions.

## 2026-12-21 · PR #63 review

**Isolation and command behavior.** A parent LangChain callback received the scripted graph's intermediate steps despite disabled tracing. Each run now starts in its own Python context. A 100-run concurrent check preserved all four outputs and kept node events with the graph. The command now shows help without importing LangGraph and returns exit status 2 for disabled runs or unknown scenarios. Three new [regression tests](../loan-user-agentic-python-service/tests/test_review_graph.py) reproduced both issues before the fixes.

**Verification on macOS.** All 587 tests passed in each of the eight scripted Python configurations and in the separate environment matching the lockfile. All 45 Chrome scenarios passed for both providers with the graph off and on. Poetry verified the lock and built a wheel containing the review modules. Spring, frontend lint, TypeScript, production build and the offline regression checks below passed again. The existing Vite bundle warning remains. Windows and live provider checks remain unverified.

## 2026-12-21 · W3.1.2 LangGraph foundation

**Implemented locally.** The [FastAPI factory](../loan-user-agentic-python-service/src/main.py) and [scripted demonstration](../loan-user-agentic-python-service/README.md#scripted-file-review) share a default-off LangGraph 1.3.5 graph. The initial limit allowed four updates but missed the final completion check, producing a second outcome after a retry. The graph now allows that check and discards provisional terminal output if the limit is reached. [Eight tests](../loan-user-agentic-python-service/tests/test_review_graph.py) cover the four scenarios, concurrent runs, the execution limit, disabled startup without LangGraph, unchanged API routes and offline execution.

**Verification on macOS.** Poetry validated the lock. Existing locked versions were preserved. All 584 Python tests passed in each of eight configurations combining scripted OpenAI and Mistral, retrieval details off and on, and the review graph off and on. A separate clean environment using locked dependencies passed 584 tests. All 45 Chrome scenarios passed for each provider with the graph disabled and enabled. Nine Spring tests, frontend lint, TypeScript and the production build passed. Vite warned about bundles above 500 kB.

**Offline checks and limits.** Reproduced all 330 policy chunks, the expected citations for five prompt versions, four financial previews and the exact 60-row financial CSV. Windows and live providers were not exercised. The four examples use scripted inputs and responses. The 30 end-to-end cases, PDF processing, durable resume and human decisions remain planned. W3.1.3 proposes explicit review routing.

## 2026-12-21 · W3.1.1 loan file review plan

**Documentation only.** Confirmed that [v2.0.0](https://github.com/ynvbalu/loan-user-chatbot/tree/v2.0.0) and the starting `main` both point to `859b34e`. Added the [business and implementation plan](WEEK3_IMPLEMENTATION_PLAN.md) and [evaluation plan](WEEK3_EVALUATION_PLAN.md). Updated the project guide, vision, roadmap, open questions and decision log. W3.1.2 is the next proposed code change.

**PR #62 review.** Clarified which policy edition governs the review clock, how holds affect it and when missing flag evidence prevents a referral. The plan now covers revoking saved access after a restart, clearing pending transfers before file processing and rejecting conflicting retries. Require one full passing run of the 30 proposed cases on the same commit.

**Checks on macOS.** Verified the Markdown links, anchors, tables, 30 unique case IDs, four review dates and capacity calculation. Checked the examples against the training PDFs. Initial runs missed the tokenizer and Maven caches. With the project caches, all 576 Python tests passed in each of four configurations using scripted Mistral and OpenAI with retrieval details off and on. Each provider passed 45 Chrome scenarios. All nine Spring tests, frontend lint, TypeScript and the production build passed. Vite warned about bundles above 500 kB.

**Offline regression.** Reproduced 330 saved chunks, checked the two LOAD-010 citations across five answer prompts and ran four financial previews. Replay matched the published 60-row CSV byte for byte. These results cover the existing application. The Week 3 scenarios remain specifications. No live provider calls, Windows checks, pilot, release or deployment were performed. Retention limits and independent pilot labels remain open.

## 2026-12-20 · PR #61 review and financial agency names

**Chat source.** The [financial picker](../loan-user-agentic-python-service/README.md#financial-document-chat) now spells out Consumer Financial Protection Bureau (CFPB) and U.S. Department of Veterans Affairs (VA). Chrome exposed the options without their groups in the collapsed picker. Each choice now has a full accessible name. The full agency also appears below the selection and in each verified reply and retrieval panel. Reloading rebuilds the heading from the original source and edition.

**Table review.** Regression tests reproduced qualified roles supplying a general limit, example numbers being accepted as a selected maximum, reordered columns losing the role key, and surrounding cells and notes supplying unrelated rules. A split footnote could lose its final condition. The server now checks the role and selected field, isolates rows and withholds a marked limit if the complete note cannot fit. The browser rejects shifted PDF cells even when the words still match, while preserving valid wrapped text.

**Verification on macOS.** All 576 Python tests passed in each of four configurations using scripted Mistral and OpenAI with retrieval details on and off. Both providers passed all 45 Chrome scenarios including the [mobile source checks](TESTING.md#financial-document-search). All nine Spring tests, frontend lint, TypeScript and the production build passed. Vite warned about bundles above 500 kB. Both strategies reproduced all 330 saved chunks. All five answer prompts returned the two expected LOAD-010 citations with one scripted call each. Four financial previews passed and offline replay matched the saved 60-row CSV exactly.

**Limits.** Windows verification remains open. The [live walkthrough](WEEK2_EVALUATION_PLAN.md#2026-12-19-policy-tables) predates the review. No new paid calls were made. The chatbot still avoids joining rows across pages.

## 2026-12-19 · W2.10.5.4 Preserve policy tables

**Implementation.** The [Loan assistant](../loan-user-agentic-python-service/README.md#preserve-policy-tables) highlights the cited workload maximum with its headings, role, unit and source location. The original text remains available. The service verifies the cells against PDF layout or Markdown structure, checks the attached conditions and withholds unsupported limits. Invalid saved tables fall back to the quote.

**Failures and fixes.** A repeated header lost its PDF layout match. A split row could leave an apparently valid number, and a reused marker could borrow another table's exception. Regression tests now cover unique alignment, complete rows, same-table notes, inconsistent units, conflicting roles and the difference between an asterisk footnote and a Markdown list item. Extraction already kept the correct order. At the default budget all 165 fixed and 165 section-aware chunks matched the saved build exactly. No reindex was needed.

**Scripted verification on macOS.** All 569 Python tests passed in each of four runs with Mistral and OpenAI and retrieval details on and off. All 43 Chrome tests passed with each scripted provider, including both table formats at 360 px. All nine Spring tests, frontend lint, TypeScript and the production build passed. Vite warned about bundles above 500 kB. All four financial previews passed. Offline comparison reproduced the saved 60-row CSV exactly. A separate check of LOAD-010 with a higher-ranked example and a later condition returned both citations for every prompt from v2 through v6.

**Live verification and limits.** [Six examples and two retests](WEEK2_EVALUATION_PLAN.md#2026-12-19-policy-tables) used Chrome and Mistral. Each used one model call. All eight panels survived reload with no resubmission or business write. The chatbot supports the reviewed layouts and avoids joining fragments across pages. Qualifying footnotes were tested offline. Windows verification remains pending.

## 2026-12-19 · PR #60 evidence review

**Findings and fixes.** Offline regressions reproduced a current count treated as a ceiling, a neighboring role's exception applied after a comma, and down payments and APRs accepted as interest rates. The validator now binds the value to the explicit rule and checks the actual cited text. It also rejects clipped conditions, reversed participants, changed signs and altered time units. In the training PDF a second space between “senior” and “loan” selected the 20-loan row. Normalizing role spacing restored the correct 30-loan row. A request for a current count by role now asks for a username.

**Verification on macOS.** All 557 Python tests passed in each of four configurations with scripted Mistral and OpenAI and retrieval details enabled and disabled. All 41 Chrome scenarios passed with each provider. All nine Spring tests, frontend lint, TypeScript and production build passed. Vite warned about bundles above 500 kB. All four financial previews passed. Offline replay reproduced the saved 60-row CSV exactly. A separate scripted check used the original LOAD-010 PDF with a higher-ranked worked example and a later condition. All five answer prompts (v2–v6) returned both required citations in one model call each.

**Limits.** No Windows run or new paid calls during review. The [earlier live walkthrough](WEEK2_EVALUATION_PLAN.md#2026-12-19-evidence-and-clarification) predates these fixes. Use the [manual checks](../loan-user-agentic-python-service/README.md#validate-evidence-and-clarify-ambiguity) to exercise the updated behavior. Unrecognized rule wording can still cause a refusal.

## 2026-12-19 · W2.10.5.3 Validate evidence and clarify ambiguity

The [policy tool](../loan-user-agentic-python-service/README.md#validate-evidence-and-clarify-ambiguity) asks for a missing role, date or transfer scope. An immediate role-only reply can complete a simple workload question in the same session. Direct limits require a governing rule and applicable conditions within the prompt budget. Conflicts and undocumented rates produce an explanation. Draft checks cover malformed responses, unsupported quantities, common reversals and claims of completed actions.

**Development findings.** Keyword retrieval ranked the right rule first but the initial answer was withheld. Sending only the governing passages after checking the full selection resolved this example. Separate tests reproduced exact fragments dropping a negation or part of a number. The validator now rejects those drafts, including a condition clipped at a line break.

**Scripted checks on macOS.** All 552 Python tests passed in each combination of simulated Mistral or OpenAI and retrieval details on or off. All 41 Chrome scenarios passed with each simulated provider. All nine Spring tests, lint, TypeScript and the production build passed. Vite still warns about bundles over 500 kB. All four financial previews passed and the saved run 8 scores reproduced the 60-row CSV byte for byte.

**Live and remaining checks.** The [ten-message walkthrough](WEEK2_EVALUATION_PLAN.md#2026-12-19-evidence-and-clarification) used the existing frontend and live Mistral calls. The final hybrid example cited the second and third passages. Policy advice created no write. Scripted tests covered conflicting evidence and approval handling. Windows was unavailable. Other phrasings and qualifiers outside the retrieved passages remain risks. The larger strategy comparison and table ingestion work remain separate.

## 2026-12-19 · PR #59 retrieval details review

Enabling the panel across the full suite exposed nine failures in simulated lookups without complete ranking data. An additional regression reproduced a partial ranking that suppressed a valid answer. The service now discards incomplete details and preserves the answer on first delivery and replay. Direct quotes still show as cited without a model send. Two new Chrome cases exposed incorrect policy dates and citation reuse. The widget checks the policy date after reload and matches each financial excerpt to a distinct citation, even when the location repeats.

**macOS checks.** All 540 Python tests passed in each of four configurations, with the flag on and off for both scripted providers. All 41 Chrome scenarios passed with each provider. All nine Spring tests, lint, TypeScript and production build passed. The Vite bundle warning above 500 kB remains.

**Offline verification.** All four financial previews passed. The verifier reproduced the run 8 CSV exactly. A separate check passed 73 reviewed passages and all 60 saved decisions through the server formatter and frontend parser, retaining all 92 citations. No new paid calls or Windows checks. The earlier keyword miss remains a retrieval evaluation finding.

## 2026-12-19 · W2.10.5.2 View retrieval details

The [opt-in panel](../loan-user-agentic-python-service/README.md#view-retrieval-details) keeps each reply's strategy, source, revision, timings and up to five ranked excerpts. It distinguishes passages sent to the model from cited passages and shows both ranks when MiniLM runs. The structured API omits details by default. Plain text and business operations are unchanged. Enable the flag, restart FastAPI and ask a new document question to try it.

**Scripted checks on macOS.** All 539 Python tests and 39 Chrome scenarios passed with each simulated provider, OpenAI and Mistral. All nine Spring tests, frontend lint, TypeScript and Vite build passed. Vite warned about bundles over 500 kB. Coverage includes a fourth-to-first move, omitted context, refusals, retries, malformed details, older replies, narrow screens and tab restoration. Windows was unavailable.

**Live demo on macOS.** [Seven frontend submissions](WEEK2_EVALUATION_PLAN.md#2026-12-19-live-chatbot-demonstration) used the training PDFs, CFPB and archived VA sources. Three policy methods answered the workload question. Keyword search withheld a supported answer. The two supported public questions cited three and two passages respectively. The unsupported email question was declined. Expanding and restoring all seven panels required no additional chat submissions. No business writes. Keep uncited excerpts local and review the keyword miss separately.

## 2026-12-19 · PR #58 financial comparison review

Five new regression tests reproduced twelve failing cases. An implicit present-shift question could receive a historical answer. Filtering could remove evidence for one requested fact or discard an explicitly requested third item. A heading could qualify an unfinished instruction. The report could accept a different answer, prompt, label set or passage order. The revised checks preserve each evidence group, distinguish follow-up requests, check complete text and rebuild the exact shortlist and reply. See the [verification guide](../loan-user-agentic-python-service/README.md#financial-comparison).

**Verification on macOS.** All 535 Python tests and 36 Chrome scenarios passed with each scripted provider. All nine Spring tests, frontend lint, TypeScript and Vite build passed. Vite warned about bundles above 500 kB. All four financial previews passed. The stricter offline verifier reproduced the [run 8 CSV](WEEK2_FINANCIAL_RESULTS.csv) exactly and checked all 92 citations. A separate replay using the pinned CPU model matched all 60 rankings and shortlists, including all 30 MiniLM rerankings. Windows and new live calls were outside this review. The saved selections cannot reconstruct the provider's original groups. The 60/60 measurement remains the pre-review result. Future paid measurements use a separate run 9 checkpoint.

## 2026-12-19 · W2.10.5.1C financial evidence retest

The [final comparison](WEEK2_FINANCIAL_EVALUATION_REPORT.md) passed **60/60**, up from [53/60](WEEK2_FINANCIAL_PREVIOUS.md). All seven previous failures cleared with unchanged ranked shortlists and scoring. The shared selector now limits response labels, checks requested alternatives and named references, distinguishes historical procedures from current staffing, and narrows citations for uniquely matched VA events. The model can still decline any missing fact. Invalid responses remain failures.

**Live on macOS.** Three independent runs with Mistral on the same CFPB and historical VA material scored 55, 58 and 60 out of 60. The first retest still included unrelated references and unsupported staffing answers. The next declined two supported VA questions. The final 60 live decisions and 15 fresh shared question embeddings produced 40 exact positives and 20 correct abstentions. All 92 citations and all formatted answers passed offline verification. The [CSV](WEEK2_FINANCIAL_RESULTS.csv) records each allowed label and selected location. No remote index changes or business writes.

**Scripted on macOS.** All 530 Python tests and 36 Chrome scenarios passed for each simulated provider, Mistral and OpenAI. Windows and live OpenAI were untested. Restart the Python service when ready to use the new selector in an existing local chat installation. No reindex is needed. Keep existing ranking defaults and verify unseen questions before drawing broader conclusions. See the [run guide](../loan-user-agentic-python-service/README.md#financial-comparison).

## 2026-12-19 · Live financial comparison

[Four configurations](WEEK2_FINANCIAL_EVALUATION_BASELINE.md) ran against 15 frozen questions on macOS. Fixed and semantic windowing passed 13/15 without reranking and 12/15 with MiniLM. H02 lost required clauses after reranking, H05 added an unrelated citation and H06 missed the fallback procedure. All 20 unsupported requests were declined. No index or default strategy changes. The evaluator shares the financial chat formatter.

**Verification.** The offline check verified both window sets against all 67 source passages, all 23 reference spans, all 60 scored rows and 84 quoted citations. The full Python suite passed 512 tests per simulated provider and the Chrome suite passed 36 scenarios per simulated provider. The live run used Mistral and the public document snapshot, with local CPU reranking. Windows, the separate 30-question policy comparison and live loan operations were outside this run.

## 2026-12-19 · PR #57 review fixes

Before the fixes, three API regressions and three focused Chrome scenarios failed. An expired document lookup could run twice or consume a newer approval. Reloading restored the conversation in loan mode. The widget accepted a different CFPB authority, and numeric paragraphs could display out of order. The service now records interrupted searches under the session lock and sorts numbered clauses numerically. Chat restores the saved source, blocks submission if unavailable, separates unsent drafts and checks citation metadata against the submitted source.

**Verification on macOS.** All 502 Python tests and 36 Chrome scenarios passed under each simulated provider. All nine Spring tests, frontend lint, TypeScript and Vite build passed. Vite reported a bundle size warning. All 14 contact probes and the three offline financial previews passed. All 73 reviewed passages passed a local round trip through the API citation formatter, frontend validator and saved-message reader. No new paid calls or live loan tests during review. The earlier two live searches are recorded below. Windows remains unverified.

## 2026-12-19 · W2.10.5.1C financial search in the existing chatbot

The [source selector](../loan-user-agentic-python-service/README.md#financial-document-chat) uses the existing FastAPI chat formats and React widget. The standalone evaluation and chat share the same v4 classifier, lead-in recovery and contact checks. Source changes with the same request ID are rejected. Document turns consume pending approvals and bypass business tools and history. The UI validates source links and labels archived VA material.

**Offline on macOS.** All 499 Python tests and 34 Chrome scenarios passed under each simulated provider, including a mobile check for long archived replies. Python used the resolved temporary directory. The first run with a symlinked temp path failed an existing skill path test under both providers. All nine Spring tests, frontend lint, TypeScript and Vite build passed. Vite reported its bundle size warning. Local previews verified 23 holdout and 16 independent locations. Windows verification remains open.

**Live on macOS.** Two public questions in Chrome used the project frontend and FastAPI with Mistral and read-only Qdrant search. Three of five retrieved CFPB passages supported the records question. Two of five archived VA passages supported the backup-center question. The service recorded two successful requests, zero replays and 2,889 chat tokens, excluding embeddings. No Spring service or loan records in this live run. The CFPB interpretation option was checked offline only. This verifies two examples and does not establish broader answer accuracy.

## 2026-12-19 · MacBook restore and browser verification

Updated the [Mac guide](../MACBOOK_SETUP.md) for the merged checks. All 14 zsh blocks parsed. A synthetic archive restored with restricted permissions and refused an existing destination, a symbolic link and missing ignore rules. The restore test simulated the Git command. Separately verified that this checkout ignores all three paths. The policy preview found 157 eligible passages. The independent and holdout financial previews verified 16 and 23 locations.

The original Windows keyboard sequence had failed one Mac scenario. The checked-in [browser suite](TESTING.md) now passes 31/31 in Chrome under each simulated provider on macOS without a temporary test copy. All 492 Python tests passed per provider, including the platform command check and 62 financial tests. Nine Spring tests, frontend lint and build passed during integration. Vite reported a bundle size warning. No fresh machine installation, real credential restore, Windows run, optional MiniLM download or live provider call. Verify the Windows path on its native platform.

## 2026-12-19 · Policy benchmark archive review

The [December 15 archive](../loan-user-agentic-python-service/archive/policy-benchmark-20261215/README.md) preserves four scripts. Verified their original logic against `e70c9d1` and checked exclusion of nine example input and output names. All eight import and execution checks stopped at the guard. The 491 Python tests passed on macOS under each simulated provider. The financial previews and 14 guard examples passed. No historical experiment, provider request, Windows or UI run for this archive-only change. Private inputs and generated reports remain outside the repository.

## 2026-12-19 · Independent financial evaluation integration

Reconciled [I01–I15](WEEK2_EVALUATION_PLAN.md#independent-financial-validation) with PR #53. Preserved the frozen questions and the two passing contact regressions. The default preview verified 15 cases and 23 locations. The independent preview verified 15 cases and 16 locations. A simulated run checked the case order and output for both choices.

All 490 Python tests passed on macOS under each simulated provider, including 62 financial tests. The 14 additional contact examples, nine Spring tests, frontend lint and build passed. Vite reported a bundle size warning. No fresh live comparison, Windows run or browser run for this standalone change. The historical live scores describe evidence selection only. Financial chat remains disabled.

## 2026-12-19 · PR #53 review of W2.10.5.1C

Eight of 14 additional examples failed at `1cb992c`. All 14 now pass with forced selections before and after simulated pruning. The [guard tests](../loan-user-agentic-python-service/tests/test_financial_guards.py) cover reach phrasing, multiple recipients, separate clauses and numeric email, fax and account labels. The guard can still abstain on unfamiliar wording and aliases. Financial chat stays disabled.

**Offline checks on macOS.** All 488 Python tests passed under each simulated provider, including 60 financial tests. Both financial previews passed. All 9 Spring tests passed. Frontend lint and build passed with a bundle size warning. No live model calls or index changes. [Windows checks](../AGENTS.md#windows-verification) remain unverified.

**Browser checks.** The existing Windows keyboard sequence left the native dropdown unchanged on macOS in Chrome, Firefox and WebKit (30/31 passed). The same failure predates this PR. All 31 scenarios passed in Chrome under each simulated provider using a temporary Mac keyboard variant with identical assertions. The first OpenAI rerun reused test metrics. Restoring the normal Playwright output directory isolated both runs. To reproduce on Mac, use `k` to select Keyword, let type-ahead reset, then type `h` twice to select Hybrid + Reranking.

## 2026-12-19 · W2.10.5.1C contact evidence fixes

Both probes from `bf997a0` failed on the previous guard and now pass as regular regressions. The [guard](../loan-user-agentic-python-service/evaluation/financial_guards.py) rejects missing plural values and contacts attributed only to another recipient. Tests cover I11–I14 with forced selections, valid contact pairs, mixed recipients and loss of evidence after review. Retrieval, prompts and scoring keys are unchanged. Financial chat stays disabled.

**Offline verification on macOS.** All 483 Python tests passed under each simulated provider, including 55 financial tests and 13 guard tests. The previews validated 9 cases with 10 required locations and 15 cases with 23 required locations. No live calls or index writes. Spring, frontend and browser checks were outside this standalone change. Windows verification remains open. Run the [guard tests](../loan-user-agentic-python-service/README.md) and [Python suite](../AGENTS.md#windows-verification) there. The [label check](WEEK2_EVALUATION_PLAN.md#contact-regression-checks) can miss paraphrases and cannot verify list completeness.

## 2026-12-17 · Independent financial validation

Added the [independent comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-validation) and [offline preview](../loan-user-agentic-python-service/README.md). Both arms passed 15/15 with all 16 locations retrieved. One approved run used 15 embeddings, 15 read-only searches and 15 evidence checks. No retries, answer generation or writes. The original dataset, ranking, prompt and guards remain unchanged.

Windows Python tests under each simulated provider ran 478 cases with 476 passing and two expected failures. Both review probes independently reproduced false support for missing plural contacts and a wrong recipient. PR #53 subsequently fixed both offline failures. Frontend, Spring and browser tests were skipped for this standalone evaluation.

## 2026-12-17 · Financial evidence safeguards

The standalone [paired regression](WEEK2_EVALUATION_PLAN.md#financial-evidence-safeguards) now checks dependent regulation items and explicit contact values before and after MiniLM review. H03 and H11 passed. Both arms abstained on all five unsupported cases. The guarded baseline passed 13/15 and local review passed 15/15, preserving all required citations.

Windows verification passed 475 Python tests under each simulated provider and the offline preview confirmed 15 cases with 23 locations. Run the [service guard tests](../loan-user-agentic-python-service/README.md) to reproduce missing-parent and missing-value failures offline. The separately approved live run used 15 query embeddings, 15 read-only searches and 15 evidence checks without retries, generated answers or writes. Spring, frontend and browser checks were skipped because the evaluation runs independently. Keep financial chat disabled pending fresh wording and source-format checks.

## 2026-12-17 · Financial regression verification

The [live paired comparison](WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) on `aeffd24` passed 11/15 before MiniLM and 13/15 after review. All 23 labels appeared in the top five. H03 omitted a governing definition and H11 accepted an unsupported telephone lookup. Keep financial chat disabled. No evaluation logic or scoring labels changed during verification.

Windows checks passed all 42 targeted tests and all 470 Python tests under each simulated provider. The approved run used 15 query embeddings, 15 read-only Qdrant searches and 15 Mistral evidence checks. No retries, generated answers or database writes. Spring, browser and frontend checks were skipped for this standalone evaluation.

## 2026-12-17 · W2.10.5.1C clause recovery and precision

[Financial search](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) now keeps three leading dense hits and uses the remaining space for verified list context. The v4 evidence prompt receives explicit lead-in links. The comparison key and questions are unchanged.

**Provider checks.** The separate approval covered 15 embeddings, 15 read-only Qdrant searches and 15 evidence classifications. First retrieved up to 64 scoped candidates per question. Reused verified rankings locally, then sent at most five passages per case to Mistral. Coverage rose from 19/23 to 23/23. All five negatives abstained. The live classification passed 13/15. H05 and H09 selected an extra citation each. No repeats, generated answers, new vectors or database writes.

**Local checks.** The revised standalone MiniLM check removed both extra selections in replay and preserved all required evidence (15/15). Four earlier positive selections also passed replay. The final filter has not had an independent live test. All 470 Python tests passed on Windows with each simulated provider, including 39 financial tests. Spring, frontend and browser checks were skipped for this standalone change. Keep financial chat disabled pending independent verification.

## 2026-12-17 · W2.10.5.1C independent financial comparison

Froze 15 synthetic questions and 23 evidence locations before the [paired evaluation](WEEK2_EVALUATION_PLAN.md#independent-financial-comparison). One approved run shared 15 Mistral embeddings, 15 read-only Qdrant searches and 15 Mistral evidence checks. Both approaches scored 10/15. All five negative cases abstained. Seven of ten positives retrieved every required location and five selected the exact set. The MiniLM scorer ran once and changed nothing. Local review added 5.20 ms on average plus 1.04 seconds of startup. Shared provider cost was estimated at $0.002645.

**Verification.** Offline preview validated the key. The question file hash was unchanged after the run. All 466 Python tests passed under each simulated provider on Windows, including three comparison regressions. No repeat calls, answer generation, database writes, browser, Spring or frontend tests. Added selected ID reporting after the run because the first report could not distinguish extra versus omitted selections for H05 and H09. Prioritize missing governing clauses and related list items, then check positive selections. Financial chat remains disabled.

## 2026-12-17 · W2.10.5.1C evidence selection follow-up

Grouped citations by request, added a same-edition title directory for numeric references and separated malformed output from abstention. [V2 verification](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) used nine approved embeddings, read-only searches and classifications each. M1 and C3 passed along with all six previous passes. M3 included two unrelated clauses. The exact-set check rejected it.

V3 clarifies selection of list items and adds a single-case option. The offline M3 preview selected one question and three required locations. All 34 financial tests and both 462-test simulated Python suites passed on Windows. No changes to the nine questions, key, ranking, chat or write paths. Spring, browser and UI checks were skipped for this evaluation-only change.

**Final checks.** The approved v3 M3 retest used one embedding, one read-only search and one classifier request. It repeated both extra citations. Added local MiniLM review of selected siblings and retained raw results. The service environment lacked ONNX Runtime and the first offline uv resolution missed a cached dependency. Pinning filelock to the cached version worked. Replaying the recorded citation selections and simulated abstentions with mocked providers and real local MiniLM passed 9/9. The prior full v2 run scored 8/9. Final Windows tests passed 35 financial cases and 463 tests per simulated provider. Verify the combined method on independent cases before chat integration.

**Combined live verification · 2026-12-17.** The approved nine-case v3 run used nine Mistral embeddings, nine read-only Qdrant searches and nine Mistral classifications with local MiniLM review enabled. All nine passed before and after review. No answer generation, writes or retries. [Results and limitations](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) distinguish this run from the earlier offline replay.

## 2026-12-17 · W2.10.5.1C financial validation

Added a [standalone nine-case evaluation](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation), versioned evidence prompt and regression tests. Preview validated ten citation locations against the local financial checkpoint. The test key stays outside model inputs.

**Windows verification.** All 458 Python tests passed under each simulated provider, including 30 financial tests. The approved live run used nine Mistral query embeddings, nine read-only Qdrant searches and nine Mistral evidence checks. No retries, generated answers, loan operations or database writes. Spring, browser and frontend tests were skipped for this evaluation-only change.

**Live outcome.** Six of nine passed. All five unsupported or incompatible requests were declined. All four positive questions retrieved their required locations, but only M2 selected every required citation. M1 returned an invalid classification. M3 and C3 abstained. No raw model responses were retained. Investigate those results before financial chat integration. Do not infer answer quality from retrieval coverage.

## 2026-12-17 · W2.10.5.1C standalone financial retrieval

[Windows search](WEEK2_KNOWLEDGE_BASE_PLAN.md#search-financial-references-on-windows) previews eligible counts offline and requires an explicit issuer. Live mode uses the dedicated financial index, shared cosine checks and local citation text. Training search retains its existing passage format.

**Verification.** All 24 financial tests and both 452-test Python suites passed on Windows with simulated providers. Offline preview found 16 regulation chunks in CFPB § 1024.40. The [approved pilot](WEEK2_EVALUATION_PLAN.md#financial-source-checks) used three Mistral embeddings (68 reported tokens) and three read-only Qdrant searches. Both CFPB targets ranked first. The VA target page ranked third and fourth. No retries, writes, chat calls or live training searches. Spring, UI and browser tests were skipped because this is a standalone Python command.

Next, measure unsupported questions and evidence completeness. The pilot supplied issuer and authority and did not exercise automatic routing or generation.

## 2026-12-16 · W2.10.5.1C separate financial index

The [financial indexer](WEEK2_KNOWLEDGE_BASE_PLAN.md#index-financial-references-on-windows) verifies reviewed inputs and the saved snapshot, checkpoints a pinned model and checks insert-only writes. Training search and chatbot behavior remain unchanged.

**Approved live run.** Six Mistral embedding calls reported 9,283 prompt tokens for 73 inputs (7,325 local reference tokens). Inserted 12 historical VA and 61 CFPB points into `loan_financial_references`. A separate read-only scan verified all IDs, citation payloads and vector directions. Both collections were healthy. Training stayed at 165 points. Repeat preview required zero requests.

**Windows verification.** All 446 Python tests passed with simulated Mistral and on the simulated OpenAI rerun. The initial OpenAI run had one metrics error in `test_cached_chat_and_metrics_reads` (missing `total_requests`). It did not recur on an unchanged rerun. Cause unresolved. No live chat, frontend, Spring or browser tests. Next, verify scoped financial search and citation resolution independently of chat.

## 2026-12-16 · W2.10.5.1C financial chunking

Removed the unfinished parser dependency files and kept the existing four-source importer. The new [offline command](WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows) checks the saved review against local sources before writing isolated review-only chunks. It shares the cached tokenizer with incremental refresh. The 320-token trial split a VA condition, so the financial budget is 384 with a maximum overlap of 24. Training defaults are unchanged.

**Windows verification.** The [local checks](WEEK2_EVALUATION_PLAN.md#financial-source-checks) verified all 67 passages across 73 chunks with a maximum of 381 tokens including reserve. All 13 focused tests passed. All 441 Python tests passed separately for simulated OpenAI and Mistral. No live model calls, database changes, application restarts, browser, frontend or Java tests. Review cross-page context and processing permissions before indexing.

## 2026-12-16 · W2.10.5.1C local financial reference intake

Added the [source register](../loan-user-agentic-python-service/knowledge_base/SOURCES.md), [offline extraction and Windows steps](WEEK2_KNOWLEDGE_BASE_PLAN.md#review-financial-sources-on-windows). The VA link redirected to KnowVA. Used a dated capture of the VA PDF and visually checked pages 16–20 against the section boundaries. Poppler reported two font warnings. The selected text was readable and had no replacement characters. Extracted six historical excerpts and verified all 61 labeled paragraphs across the three Bureau pages. Kept the four originals and review JSON outside Git.

**Verification.** All 435 Python tests passed separately under simulated OpenAI and Mistral, including seven new offline tests and the original training evidence checks. Live activity was limited to public source research and download. No live models, Qdrant, browser, Java or frontend checks. No application restart. Next, validate chunking, context and citation boundaries. Financial sources remain unavailable for chat or external processing.

## 2026-12-16 · W2.10.5.1B model pinning

New builds request `mistral-embed-2312`. Query and refresh requests follow the recorded revision. Unversioned inputs retain the [rebuild safeguard](WEEK2_KNOWLEDGE_BASE_PLAN.md#embedding-version-safeguards). The [live comparison](WEEK2_EVALUATION_PLAN.md#incremental-refresh-checks) covered five synthetic passages in one embedding request. No historical version was established. The bundle fingerprint was unchanged and the local preview scheduled zero work for 165 unchanged passages.

All 428 Python tests passed on Windows for each simulated provider. No Qdrant, live chat, browser, Java or frontend tests ran. A future addition to the alias bundle still needs historical proof and a reviewed migration or a separately approved pinned rebuild. No local override was enabled.

## 2026-12-16 · W2.10.5.1B incremental embedding and indexing

Added [Windows preview and recovery](WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-an-existing-index-on-windows), exact-input reuse and deduplication, resumable batches, isolated Qdrant staging and a pinned search revision. The existing installation remains selected until explicit publication. No additional financial documents were imported.

**Windows checks.** The first refresh tests exposed a long temporary checkpoint path. A shorter filename with the plan identity checked inside the checkpoint resolved it. All 426 Python tests passed separately with simulated OpenAI and Mistral. The read-only local preview found 14 unchanged documents, 165 reusable passages and zero planned embeddings, batches or point writes.

**Limits.** Live provider calls, Qdrant operations, browser, Java and frontend checks were skipped. Before a live rollout, review the full-rebuild warning for the existing model alias, confirm storage and quota, and obtain separate approval. Verify fresh citations and cleared replay state after restarting Python. The running apps and current index were left alone.

## 2026-12-16 · Knowledge base expansion planned

Added W2.10.5.1B and W2.10.5.1C to the [roadmap](COHORT_ROADMAP.md#where-to-resume) before retrieval visualization. Documented the [refresh checks](WEEK2_EVALUATION_PLAN.md#incremental-refresh-checks) and [financial source checks](WEEK2_EVALUATION_PLAN.md#financial-source-checks). Source permissions, edition review and staging capacity remain open. This planning update changed documentation only. No downloads, ingestion, embeddings, index writes or application tests were performed for these steps.

## 2026-12-16 · W2.10.5.1A preserve the original ranking input

In `src/rag/search.py`, keep expanded text separate for the embedding request. BM25 and MiniLM use the submitted question. The existing answer and clarification paths, scope, deadline and defaults are unchanged.

**Windows verification.** Before the fix, six subtests failed in `tests/test_search.py`. The [offline probe](WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input) now returns zero matches with rewriting on or off in all three affected modes. A populated fixture checks each ranking input and provider call count. `tests/test_query_rewrite.py` covers clarification across all four modes. Initial suite imports failed when the sandbox could not load the tokenizer. With the normal Windows cache, all 410 Python tests passed under simulated OpenAI and all 410 under simulated Mistral.

**Limits.** No live AI, Qdrant, browser or Java checks. Expansion can still change vector candidates. To check locally, repeat the linked probe. Keep rewriting disabled for baseline comparisons.

## 2026-12-16 · W2.10.5.5 added to the plan

Documented [coverage recommendations](WEEK2_REASSIGNMENT_PLAN.md) and [separate evaluation cases](WEEK2_EVALUATION_PLAN.md#reassignment-recommendation-checks). Spring exposes availability and loan status but lacks officer roles and workload enforcement. Resolve these boundaries before implementation. The graph, tool and UI remain planned. No dependencies, application code or data changed. Application tests and live calls were skipped for this documentation update.

## 2026-12-16 · Week 2 planning update

**Documentation only.** [PR #42](https://github.com/ynvbalu/loan-user-chatbot/pull/42) merged the dropdown at `2d5be9e`. The [remaining plan](COHORT_ROADMAP.md#where-to-resume) starts with the open rewrite issue, then covers per-reply ranking details, evidence checks and table preservation. The [final comparison](WEEK2_EVALUATION_PLAN.md#w2106-search-strategy-comparison) uses the 30 labeled cases. No new application tests or live provider runs were needed for planning. The fix and new features remain unimplemented.

## 2026-12-15 · PR #41 merged with a deferred search bug

[PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41) merged at `18e9f0e`. The [offline reproduction and open checks](WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input) show how adding a heading changed an unmatched query from zero to five hits in each affected strategy. Keep rewriting off for comparisons. The fix remains open.

## 2026-12-15 · W2.10.5.1 chatbot search dropdown

**Change.** [PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41) contains the backend strategies and optional v6 answers. The dependent branch `feature/week2-chat-search-selector` adds a [default-off dropdown](../loan-user-agentic-python-service/README.md#chatbot-search-dropdown). FastAPI returns the enabled names and default. The widget captures the choice with the submission, keeps it on retry and resets on New Chat. It omits the field when discovery is unusable. No search, approval or prompt defaults changed.

**Windows checks.** All 408 Python tests passed with each simulated provider. An isolated FastAPI check loaded the four choices from environment settings and handled an ambiguous question in each mode without calling a model, search or Spring. Frontend lint and build passed with a Vite bundle-size warning. All 31 offline Chrome tests passed. The four new scenarios simulated configuration and chat responses for keyboard selection, separate tabs, retries on a narrow screen, inactive or invalid configuration and a disabled choice. Whitespace checks passed.

**Limits and manual check.** No paid calls, live retrieval or standalone Java tests for this UI change. Follow the [setup steps](../loan-user-agentic-python-service/README.md#chatbot-search-dropdown) to enable two or more choices. Send the same synthetic question twice and compare the submitted strategies. Displaying the actual ranked passages and timings remains W2.10.5.2.

## 2026-12-15 · Optional field and paragraph selection

**Change.** [v6](../loan-user-agentic-python-service/README.md#field-and-paragraph-selection) assigns a temporary ID to each selectable field or paragraph within a turn. The model returns an ID with each claim. Python checks the selected support and resolves the public citation locally. No new model call, question-specific matching or search change. Policy chat still defaults to v2.

**Windows checks.** All 75 focused tests passed. The first simulated Mistral suite suppressed log events in the test harness and failed nine assertions. After restoring log capture, all 407 tests passed separately with simulated Mistral and OpenAI and external connections blocked. Tests cover PDF and Markdown fields, numeric isolation, unknown and omitted IDs, reference rejection, required policies, deadlines, token budgets and cross-format replay. Java, React and Playwright were outside this Python-only check.

**Live checks.** With the same saved passages, [12 approved Mistral calls](WEEK2_EVALUATION_PLAN.md#fixed-passages-for-v6) improved complete answers from 7/12 to 9/12. No embeddings, Qdrant queries, business requests or retries. The confirmation explanation was misleading, the checklist was still withheld and one two-document response regressed. Keep v6 optional. The local comparison is saved in the service at `var/policy-benchmark-20261215/answers-v6.html`. The documented offline preview found 157 eligible passages and made no provider calls.

## 2026-12-15 · W2.10.5 live search comparison

**Pilot.** The [four-strategy comparison](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) used 15 new synthetic questions and 20 fixed evidence labels. All 60 FastAPI requests completed. Hybrid with reranking led retrieval at 86.7% mean Recall@5, below the 90% target. Keyword and reranked hybrid each produced seven complete answers. Across strategies, 18 requests found every label but still withheld an answer. Keep semantic search as the default.

**Verification.** Reviewed 29 returned answers and 65 citations. Verified the local HTML and CSV cover all 60 requests. The live run used Mistral and Qdrant without retries or business calls. Offline ambiguity and missing-evidence controls passed, as did two simulated history and routing checks. The initial offline check blocked the Windows event loop. Allowing loopback fixed the harness while external access stayed blocked for those checks. No application change or full suite rerun for this comparison. The dropdown, retrieval details and final evaluation remain open.

## 2026-12-15 · W2.10.5 policy search strategies

Started from [merged PR #40](https://github.com/ynvbalu/loan-user-chatbot/pull/40) at `2623099`. Both chat formats now accept an optional per-request `search_strategy`. The server enables semantic search by default for policy chat. Operators can enable local keyword matching, hybrid retrieval or hybrid with local MiniLM reranking. Both policy questions and copied headings honor the choice. Spring operations remain independent of document search.

**Windows verification.** Passed all 401 Python tests with each simulated provider and external connections blocked. All 27 offline Playwright scenarios passed for the default chatbot. The [backend checks](WEEK2_EVALUATION_PLAN.md#w2105-backend-verification) include two copied labels from the verified training library and a FastAPI check using real local CPU reranking with simulated external services. The base environment lacked the optional MiniLM packages. The sandbox blocked the uv cache lock on the first attempt. The isolated offline runtime succeeded with the existing cache. No live Mistral, OpenAI or Qdrant calls. Skipped standalone Java and frontend checks for this Python change.

**Manual check and limits.** Follow the [Windows API example](../loan-user-agentic-python-service/README.md#policy-search-strategies) and try a new request ID for each strategy. Missing CPU packages or model files make reranking unavailable. The subsequent pilot above measured live performance separately. The dropdown and evidence panel follow in W2.10.5.1 and W2.10.5.2.

## 2026-12-14 · W2.10.5 search strategy planning

[PR #39](https://github.com/ynvbalu/loan-user-chatbot/pull/39) merged at `9ffbc09`. The [next three increments](WEEK2_IMPLEMENTATION_PLAN.md#w2105-search-strategies-for-policy-questions) cover backend search choices, a chatbot dropdown and per-answer retrieval details. The [evaluation plan](WEEK2_EVALUATION_PLAN.md#w2106-search-strategy-comparison) compares four strategies on the same questions. This entry records planning only. No runtime behavior or defaults changed.

## 2026-12-14 · W2.10.4 standalone counts after a follow-up

The two new [FastAPI regressions](../loan-user-agentic-python-service/tests/test_read_router.py) failed on `462ec74`. The follow-up matcher skipped selection for “How many users?” after an availability lookup or another count. Dynamic routing now receives the full count question. “What about Linda?” still reuses the previous user lookup, and the default planner still understands “How many?” after a loan question.

**Windows verification.** All 385 Python tests passed with each simulated provider and external connections blocked. Across both [count sequences](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks), each fresh count reached the router once, fetched the Spring total once and skipped username extraction. The repeated count returned four then five as the simulated records changed. All 27 offline Playwright scenarios passed with the default workflow. Skipped standalone Java and frontend checks and live provider calls. Actual tool selection still depends on the configured model.

**Manual check.** Follow the [Brian and Linda example](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection), then send “How many users?” twice as separate messages. Check both structured responses for `get_user_count` and `data.user_count`.

## 2026-12-14 · W2.10.4 PR #39 review fixes

Reproduced both findings on `3b16d91` with simulated FastAPI requests. Each reversed, indirect or conflicting handoff caused one policy search and three Spring reads. The R04 follow-up offered only a staff count. After the fix all three invalid handoffs returned `NEEDS_INPUT` with zero lookups. The Brian and Linda turns each used `check_user_ooo` and fetched distinct records.

The policy tool now compares the selected participants with the roles in the full question. Unrecognized handoff wording can require clarification. The session keeps the successful user lookup type for the next turn. A named follow-up checks the enabled menu and validates the new target. A replay leaves this state untouched. An intervening policy lookup, failed request, write or reset clears it.

**Windows checks.** Passed 383 Python tests per simulated provider with external connections blocked, including seven new router tests. The first OpenAI run had one error in `test_cached_chat_and_metrics_reads`. The metrics module, ten isolated repetitions and the full rerun passed. The cause remains unconfirmed. All 27 offline Playwright cases passed with the default workflow. Dynamic routing was exercised through the [scripted API tests](../loan-user-agentic-python-service/tests/test_read_router.py). Skipped separate Java and frontend checks and all live calls. The [live routing score](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) is unchanged.

**Manual check.** With [dynamic routing enabled](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection), ask about Brian's availability, then ask “What about Linda?” in the same chat. Check the username and current status in each structured response. An eligibility request with competing recipients should ask for one explicit destination.

## 2026-12-14 · W2.10.4 dynamic tool selection

Started from [merged PR #38](https://github.com/ynvbalu/loan-user-chatbot/pull/38) at `2219ea0`. The [optional router](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection) lets the configured model select a read, a named handoff assessment or clarification. A validated choice becomes a LangChain action on the existing tools. Malformed, multiple or forbidden calls do not dispatch. Existing transfer commands, status changes, approvals and idempotency stay on their original paths. The feature and query rewriting are independently off by default.

**Windows verification.** Passed 376 Python tests under each simulated provider with external connections blocked, including 14 new router tests. Corrected the mock streaming signature and a test that passed the mock method instead of its model. All 27 offline Playwright scenarios passed on isolated services. That suite exercises the default workflow with policy chat disabled. The FastAPI tests cover dynamic dispatch, hostile choices, session references, replay, expiry and pending approvals with simulated services. Skipped Java unit tests, frontend lint and production build for this Python-only change.

**Live selection only.** [Mistral matched 9 of 12 expected decisions](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) with 7,609 reported tokens and no retries. Two questions received unnecessary clarification and an ambiguous limit went to search. No tools, embedding requests, vector searches or Spring calls ran in this trial. Full live answers remain unverified. No changes to running apps, credentials or the index.

**Manual check.** Follow the [Windows setup and synthetic examples](../loan-user-agentic-python-service/README.md#optional-dynamic-tool-selection). Inspect the structured response and verify that an eligibility question leaves the records and pending transfer state unchanged when starting from a new chat. Keep the flag off by default while reviewing clarification errors and test new wording before wider use.

## 2026-12-14 · W2.10.3 rewrite decisions

[Rewrite v2](../loan-user-agentic-python-service/src/prompts/rag/v2/rewrite.txt) puts the question last and distinguishes an unspecified subject from unavailable evidence. Added regression checks for message ordering, untrusted input and example IDs outside the catalog. The [live comparison](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) used three drafts, then replayed the final choices for ranking. Only F04 needed and received clarification. Both workload probes selected a less relevant section. Keep rewriting off by default.

**Windows verification.** All 362 Python tests passed with each simulated provider and external connections blocked. Initial verification blocked local sockets and suppressed logs required by tests. Reran with loopback and normal logging restored. Skipped Java, frontend and browser checks for this Python-only change. No service restarts or settings changes. Both [offline previews](WEEK2_KNOWLEDGE_BASE_PLAN.md#preview-query-rewriting-on-windows) reported zero requests. Independent wording, live answers and routing remain unverified.

## 2026-12-14 · W2.10.3 live retrieval comparison

[PR #37](https://github.com/ynvbalu/loan-user-chatbot/pull/37) merged with the tested tree unchanged. [Windows results](WEEK2_EVALUATION_PLAN.md#live-query-rewriting-results) show 14 clarification decisions on 14 live inputs. Only one was warranted. Baseline section Recall@5 averaged 80% on the ten answerable regression questions. No rewritten ranking reached Qdrant. Keep the option disabled by default.

Separately checked all 14 prompt inputs offline with a model double. No settings, service restarts, index writes or application changes. Skipped full regression suites for this documentation-only update. Investigate the repeated clarification choice before paying for a repeat. Routing and answer quality remain separate checks.

## 2026-12-14 · W2.10.3 deadline regression

**[PR #37](https://github.com/ynvbalu/loan-user-chatbot/pull/37) review.** Reproduced on `d0f277d`. An expired turn with an oversized heading catalog still reached one simulated embedding and one vector query. Closing a turn during collection inspection produced the same calls. Four new tests failed before the fix.

Moved the existing shared deadline into [a module independent of chat settings](../loan-user-agentic-python-service/src/core/turn_deadline.py). Check it when the rewrite prompt overflows, before retrieval, immediately before embedding and before each vector query. A live turn can still search the original question once when the catalog is too large. An embedding already sent may still incur a charge. See [timeout behavior](WEEK2_KNOWLEDGE_BASE_PLAN.md#preview-query-rewriting-on-windows).

**Windows verification.** All 360 Python tests passed under each simulated provider with external connections blocked. The [five new checks](WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks) cover both reproductions, active fallback, cancellation after rewriting and cancellation during embedding. A separate FastAPI check expired the turn after loading the local catalog with a one-unit prompt budget. It returned `TIMEOUT` with zero ranking, embedding or model calls. Verified standalone search with chat settings unavailable. No live provider or database requests, app restarts or changes to credentials.

All 27 Playwright tests passed on the isolated stack with scripted Mistral responses. The browser harness disables live policy retrieval. The Python and FastAPI tests exercise the timeout itself. Skipped separate Java unit tests, frontend lint and production build for this Python-only change.

## 2026-12-14 · W2.10.3 query rewriting

Started from local W2.10.2 commit `53f6bc3`. [Optional query rewriting](../loan-user-agentic-python-service/README.md#optional-policy-query-rewriting) lets the chat model select up to two headings after date and metadata filters. Only the embedding input gains those terms. The original question goes to answer generation. An ambiguous request can return for clarification before an embedding or Qdrant search. [D28](DECISION_LOG.md#d28--expand-the-search-from-scoped-headings) keeps this independent of tool routing, approval handling and the default v2 answer prompt. No changes to the local credentials, running applications or index.

**Windows verification.** All 355 Python tests passed under each simulated provider with external connections blocked. Both command previews passed. The first browser run hit a Windows permission error starting isolated Spring Boot. Rerunning with the necessary local permission passed all 27 Playwright tests with scripted Mistral responses. That suite disables policy retrieval. Separate Java unit tests, frontend lint and production build were skipped for this Python change.

**Offline evidence.** The [scripted checks](WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks) covered both policy dates, the 12 regression questions and two short workload variants. Both workload variants and “What is the policy limit?” reached the rewrite step through FastAPI with the actual local catalog. A scripted clarification skipped the embedding, search and business tools. These results establish request handling only. Topic selection can still be wrong and the extra request adds latency and cost.

**Manual check.** Run the [two offline previews](WEEK2_KNOWLEDGE_BASE_PLAN.md#preview-query-rewriting-on-windows). For chat, enable both `RAG_ENABLED` and `RAG_QUERY_REWRITE` in the ignored service environment and restart Python after saving pending work. A restart loses sessions and pending approvals. Paid comparisons require separate approval. Live W2.10.3 quality and retrieval gains remain unverified.

## 2026-12-14 · W2.10.2 structured evidence

**Live follow-up.** Ran [all 12 regression questions](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions) once with `mistral-small-latest`, the same ordered passages and no retries. All 20 quotes matched their sources. Manual review found 19/20 fully supported claims, 6/10 complete answers and 1/2 successful controls. The missing headings were restored. F02 still declined, F04 failed to clarify, and three answers lacked required qualifications. Used 19,105 reported chat tokens. No new embeddings, searches, writes to application data or app restarts. Kept v5 opt-in. This follow-up used the existing implementation and changed documentation only.

Starting from merged PR #36 at `91022f5`, added [optional v5 evidence preparation](../loan-user-agentic-python-service/README.md#structured-policy-evidence). It associates table values with headings from the retrieved text and keeps qualifications together within a paragraph or list item. Citations display original text from the header through the selected row. Numeric checks use only the selected lines. [D27](DECISION_LOG.md#d27--prepare-structured-evidence-after-retrieval) preserves the index, routing, business actions and v2 default.

**Offline results.** The [v4 and v5 comparison](WEEK2_EVALUATION_PLAN.md#w2102-structured-evidence-checks) covered 165 current and historical passages. The first pass missed wrapped PDF cells. Supporting complete, aligned final-cell wraps increased recognized PDF rows from 158 to 210. Markdown contributed 43 rows. Both saved workload examples now display the column heading with the same scripted row choice. All five passages fit in each of 15 development cases. All 12 scripted response checks passed. The model can still misinterpret a row or omit an exception. Missing headers and uncertain layouts remain plain text.

**Offline Windows verification.** All 342 Python tests passed under each simulated provider with external connections blocked. Both v5 command previews passed. All 27 offline Playwright tests passed on isolated services with scripted Mistral responses. The browser suite disables live retrieval and supplies synthetic citations. Skipped standalone Java tests, frontend lint and production build for this Python change. Only the separate live follow-up above used Mistral credits.

**Manual check.** The local chat service was left on v4. To try v5 after saving any pending work, enable `RAG_ENABLED=true` and `RAG_ANSWER_VERSION=v5` and restart Python. Restarting clears sessions and pending approvals. Ask “Workload for a senior loan officer?” and expand **Policy sources** to check that “Maximum active” accompanies “30 loans”. The fixed-passage follow-up above bypassed the frontend and router.

## 2026-12-14 · W2.10.1 evidence-grounded answers

**Live answer evaluation.** [All 12 fresh questions](WEEK2_EVALUATION_PLAN.md#live-v4-results-on-fresh-questions) ran against the saved passages with Mistral. Six of ten answerable questions had complete facts, five met all case-specific expectations and one of two controls passed. All 24 excerpts matched their source, but only 19 provided full support on their own. The main risk was confusing a manual preflight instruction with how the API handles an empty array. Used 18,830 reported tokens across 12 chat calls without retries or new searches. Keep v4 opt-in. No application logic changed during this run.

**Fresh offline checks.** Added [12 synthetic questions and scoring references](../loan-user-agentic-python-service/evaluation/answer_holdout.json) after freezing v4. All 12 scripted responses passed on fixed passages. A separate [FastAPI routing check](WEEK2_EVALUATION_PLAN.md#fresh-questions-for-v4) reached policy search for only five of ten answerable questions. Both controls reached the business agent. This test used simulated clients and made no external calls. The routing code and default version are unchanged.

Starting from merged PR #35 at `4625b1f`, added [optional v4 answers](../loan-user-agentic-python-service/README.md#read-only-policy-chat) for the chatbot and both standalone commands. The model selects a continuous line range per claim. The service resolves quotes from the passages actually sent, checks numbers within each excerpt and withholds the full draft if any citation fails. Ambiguous questions prompt clarification. [D26](DECISION_LOG.md#d26--resolve-cited-lines-from-supplied-evidence) keeps v2 as the default. Routing, indexing and the business agent are unchanged.

**Windows verification.** The Python suite passed 318 tests before the change and 330 afterward under each simulated provider with external connections blocked. Verified v4 previews for `src.rag.retriever` and `evaluation.answer_validation`, the default and opt-in settings, and rejection of unsupported versions for enabled chat. All 27 offline Playwright tests passed with scripted Mistral responses. The browser harness disables live retrieval and supplies synthetic citations. Separate Java unit, frontend lint and production build checks were skipped for this Python change.

**Scripted evidence.** All 15 [fixed cases](WEEK2_EVALUATION_PLAN.md#w2101-comparison-protocol) retained five passages per prompt version. The two original workload rankings both returned LOAD-010 section 1, page 2 and the expected table excerpt through the structured API with scripted selections. This phase used no live provider calls.

**Approved live follow-up.** [Two Mistral answers](WEEK2_EVALUATION_PLAN.md#live-check-of-the-two-short-workload-questions) on the saved rankings correctly reported 30 active loans. Both cited the senior row and omitted the maximum column heading. Two chat calls used 3,450 reported tokens. No new retrieval calls, app restarts or changes to local credentials. Keep v4 opt-in pending further citation review and independent questions.

## 2026-12-13 · Copied policy phrases

Both reported phrases bypassed retrieval. Added a [fallback for unique fragments](DECISION_LOG.md#d25--recognize-copied-policy-fragments) when no other skill matches. It rechecks the active source and returns a cited excerpt from the verified search results. Ambiguous, stale or weak evidence cannot produce a direct quote.

**Verification.** Both approved FastAPI checks reached Qdrant. “Calculate project work load” found LOAD-010 section 5, page 4, including the instruction to add incoming active files to current workload. “Half day correction?” found SLA-009 section 6, page 5, including the instruction to count the day. Two Mistral embeddings and two read-only searches, zero model generation calls, Spring calls or database writes. The Windows suite passed all 318 Python tests under each simulated provider, including stale evidence, duplicate matches, continuation chunks and false approvals. No frontend changes for this routing fix.

## 2026-12-13 · W2.9 policy sources in chat

Started from [merged PR #34](https://github.com/ynvbalu/loan-user-chatbot/pull/34) at `30a05e7`. The [widget](../loan-user-frontend/src/components/ChatbotWidget.tsx) now uses one structured POST per submission. [Policy sources](../loan-user-frontend/src/components/PolicySources.tsx) expand locally to show the quote for each reference. Tab history preserves the displayed sources. New Chat clears them. The plain-text endpoint remains available.

**Windows verification.** Frontend lint and production build passed after correcting a Material UI prop. Vite reported a large bundle warning. The initial browser launch overlapped the build and hit Vite's project lock. Running the [offline browser suite](TESTING.md#testing-policy-citations) separately passed all 27 tests including three new citation cases. Inspected an expanded source in the production build with a synthetic reply and confirmed one POST. No paid calls, live RAG checks or standalone backend unit runs for this UI change. The earlier live API results are recorded below.

## 2026-12-13 · W2.8 read-only policy chat

From `main` at `06252b2`, added [opt-in policy chat](../loan-user-agentic-python-service/README.md#read-only-policy-chat). [D23](DECISION_LOG.md#d23--allow-opt-in-policy-chat-for-learning) permits local learning before the accuracy goals are reached. The [W2.7.4 comparison](https://github.com/ynvbalu/loan-user-chatbot/pull/33) is a separate PR. The chatbot uses v2 with dense retrieval. Plain replies include source locations. Structured responses include validated quotes. Policy turns clear pending approvals and bypass business generation.

**Windows verification.** All 308 Python tests passed under each simulated provider with outbound connections blocked. The 13 new tests cover routing, disabled access, fresh Spring reads, missing evidence, rejected quotes, failures, session isolation, retries, approvals and deadlines. All 24 existing offline Playwright cases passed with the scripted Mistral client. The browser harness disables retrieval independently of shell settings. No dedicated frontend evidence view yet.

**Approved live verification.** Sent two synthetic questions through the structured FastAPI endpoint with storage off and Spring calls blocked. Eligibility returned LOAN-POL-001 v2.0 section 1, page 2 in 1,461 ms. Coverage returned Desk B with section 3, page 3 in 1,935 ms. Two embeddings, two read-only Qdrant searches, one Mistral chat call with 1,240 reported chat tokens. No writes. Mixed questions used simulated Spring records in tests. These two checks do not establish general accuracy or production readiness.

## 2026-12-13 · W2.7.4 answer quality

Added an optional standalone v3 prompt, specific rejection codes and a [fixed-passage evaluation command](WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-answer-prompts-on-windows). Kept the dense similarity threshold and all citation checks. [D22](DECISION_LOG.md#d22--keep-the-v3-answer-prompt-experimental) retains v2 as the default.

**Live.** [The 15-case retest](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) used 15 Mistral chat requests and 23,432 tokens on identical saved passages. Six complete, four partial, one incorrect and four withheld. Two rejected quotes and two unsupported numbers. No new embeddings, searches or business writes.

**Offline.** All 302 Python tests passed under each simulated provider on Windows with external connections blocked. Checked both prompt previews on all 15 cases and verified all 30 released quotes. Skipped Spring, React and browser suites because this standalone experiment leaves chat unchanged. No independent wording or missing-evidence controls in this run.

## 2026-12-13 · W2.7.3 answer validation

Reviewed [15 answers with fixed passages](WEEK2_EVALUATION_PLAN.md#answer-quality-with-fixed-passages) from the retrieval experiment at `798570c`. The approved live run used 15 Mistral chat requests and 19,020 reported tokens. Five answers were complete, two were partial, five lacked support and three failed citation checks. Seven of the eight unanswered cases had complete retrieval recall.

Checked all 75 selections against dated training sources and all 16 released quotes against the cited text. Manual review found 13 fully supported claim–citation pairs. Keep W2.8 on hold under [D21](DECISION_LOG.md#d21--retain-the-baseline-pending-independent-improvement). No changes to application code or retrieval. No new embedding, Qdrant, Spring or browser calls. This evaluation does not test the integrated chatbot.

## 2026-12-13 · W2.7.3 retrieval accuracy

Started from merged [PR #31](https://github.com/ynvbalu/loan-user-chatbot/pull/31) at `7d326f5`. Added an optional comparison of reviewed links, workload context and ranking agreement. [Replay instructions](WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-retrieval-accuracy-on-windows) cover the separate wording cache and paired metrics.

**Evidence.** Recovered all six previous passage-validation misses. On 15 fresh phrasings, both versions reached [88.7% mean Recall@5](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording). Three questions still lack required evidence. [D21](DECISION_LOG.md#d21--retain-the-baseline-pending-independent-improvement) keeps the chatbot unchanged.

**Verification.** The approved capture used 15 Mistral embeddings, 344 reported tokens and 15 read-only searches. Replayed all 75 cases with external connections blocked. Verified identical initial shortlists and baseline rankings and reproduced the new selection on the fresh set. No matched reference was lost. All 295 Python tests passed under each simulated provider on Windows. Eight additional tests cover scope, links, counts, manual preference and offline validation. Skipped frontend, Spring, browser and live chat checks for the evaluation-only change.

## 2026-12-13 · W2.7.2 passage selection

Extended the W2.7.1 evaluation on `feature/week2-document-retrieval`. [Compare selectors on Windows](WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-passage-selection-on-windows) with identical candidate passages. The added step uses recovery headings, matching quantities, agreement between rankings and the opening of split examples. It adds no model calls or dependencies.

**Results.** Recovered all seven earlier misses available within the shortlisted manuals. On 15 fresh phrasings [mean Recall@5](WEEK2_EVALUATION_PLAN.md#passage-selection-within-the-same-manuals) rose from 86.4% to 87.8%. No matched reference was lost across the four sets. Two fresh misses came from excluded manuals and four from passage selection. [D20](DECISION_LOG.md#d20--compare-passage-selection-with-a-fixed-shortlist) keeps chat integration on hold below 90%.

**Verification.** The approved fresh capture used 15 Mistral embeddings, 358 reported tokens and 15 read-only searches. Replayed all 60 cases with external connections blocked. Verified identical shortlists and baseline IDs against saved JSON, plus identical fresh top-five IDs on replay. The first comparison script compared tuples to JSON arrays. Serializing both reports consistently resolved that assertion. All 287 Python tests passed under each simulated provider, including eight new passage tests. Skipped Spring, frontend, browser and live answer checks for this isolated experiment.

## 2026-12-13 · W2.7.1 document retrieval

Built on W2.7 commit `0644b8e` in [PR #30](https://github.com/ynvbalu/loan-user-chatbot/pull/30). [Compare manual selection on Windows](WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-document-retrieval-on-windows) with the same reviewed index. Rule ranking keeps its original behavior unless the optional document experiment supplies a corroborated FAQ pointer.

**Results.** [Mean Recall@5](WEEK2_EVALUATION_PLAN.md#document-retrieval-and-fresh-wording) reached 98.3% and 93.3% on the two cached development sets. The newly approved 15 questions used 15 Mistral embeddings, 341 tokens and 15 read-only searches. Their 84.8% result matched the depth-80 baseline replayed offline. The 90% goal remains unmet. [D19](DECISION_LOG.md#d19--evaluate-a-manual-shortlist-separately) keeps chat integration on hold.

**Windows verification.** All 279 Python tests passed under each simulated provider with external connections blocked. Nine new tests cover profiles, edition scope, duplicate votes, FAQ safeguards, restricted ranking, cache separation and metrics. Skipped Java, frontend, browser and live chat tests for this evaluation-only change. No new dependencies, chatbot changes or index writes.

## 2026-12-13 · W2.7 rule selection and wording validation

[Rule selection](WEEK2_EVALUATION_PLAN.md#rule-selection-and-wording-validation) uses reviewed section roles and cross-references to prioritize rules and retain examples. At depth 40 the original 15 questions improved from 75.1% to 93.3% mean Recall@5. The initial selector reached only 73.7% on 15 new phrasings. After reviewing split sections and example selection, local replay reached 85.0% on that second set. At depth 80 the final scores were 98.3% and 86.7%. Both sets now inform development. [D18](DECISION_LOG.md#d18--require-fresh-wording-checks-before-integration) keeps chatbot integration on hold.

**Live and local checks.** The approved paraphrases used 15 Mistral embeddings, 315 reported tokens and 15 read-only Qdrant searches. [Offline replays](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-rule-selection-and-fresh-wording) reused those results and the original rankings. At depths 40 and 80 every required anchor in the MiniLM top five survived final rule selection. No answer generation or index writes. Ambiguous coverage wording still promotes an unrelated rule.

**Windows tests.** All 270 Python tests passed under each simulated provider with external connections blocked. Nine additional tests cover selection, examples, cross-references, cache separation and scope. Skipped frontend, Java, browser and live chat checks for this isolated benchmark.

## 2026-12-13 · W2.7 candidate depth and local reranking

Added a [replayable Windows evaluation](WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-reranking-on-windows) of MiniLM against rank fusion. The original search depth stays at 20. The optional CPU packages, model files and cached rankings stay outside the application. The chatbot and cited answers are unchanged.

**Live capture.** The approved 15 synthetic questions used 15 Mistral embeddings, 241 reported tokens and 15 read-only Qdrant searches. All six previously missing evidence references were present at dense ranks 21–73. No chat calls or database writes.

**Local checks.** Two replays produced identical top-five IDs and ranks. [Mean Recall@5](WEEK2_EVALUATION_PLAN.md#candidate-depth-and-reranking) rose from 62.9% to 75.1% at depths 40 and 80 with MiniLM. Case 04 still missed both rules. [D17](DECISION_LOG.md#d17--keep-reranking-experimental) defers integration while selection falls short of 90%.

All 261 Python tests passed on Windows with each simulated provider and external connections blocked. Seven new tests cover ranking, invalid scores, coverage, macro averaging and safe cache replay. Skipped Spring, frontend, browser and live answer tests for the standalone evaluation. The remaining 15 questions and generalization to new wording are unverified.

## 2026-12-13 · W2.7 hybrid retrieval comparison

Started from the [W2.6 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/29) at `8e5c239`. Added [standalone BM25 and LangChain rank fusion](WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-hybrid-search-on-windows). Reused the verified date, visibility and metadata scope for both methods. Updated Python requirements and Poetry lock. No chatbot, cited-answer, database or index changes.

**Windows checks.** All 254 Python tests passed under each simulated provider with external connections blocked. Twelve additional tests cover identifiers, numbers, ties, scoped ranking, empty matches, ID deduplication, failed retrieval and scoring. Poetry lock and virtual environment dependency checks passed. The offline comparison found 19 of 37 anchors in the top five. Skipped Java, browser, frontend, chat and live OpenAI checks for this standalone command.

**Live checks.** [Fifteen synthetic questions](WEEK2_EVALUATION_PLAN.md#hybrid-retrieval-comparison) used 15 Mistral embeddings and 15 read-only Qdrant searches. Mean Recall@5 was 59.0% for dense search, 52.9% for BM25 and 62.9% for fusion. Case 25 recovered the operations example. Case 04 regressed. [D16](DECISION_LOG.md#d16--compare-rank-fusion-independently-of-answer-generation) keeps the existing dense answer path and defers a separate reranker.

## 2026-12-13 · W2.6 optional metadata filtering

Started from the [W2.5 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/28) at `3be269b`. [Filter policy search or cited answers on Windows](WEEK2_KNOWLEDGE_BASE_PLAN.md#filter-policy-search-on-windows) by document ID, version and department. Optional LangChain extraction applies only within permitted dates, visibility and manual constraints. Existing unfiltered commands, chatbot behavior, dependencies and stored points are unchanged.

**Offline verification.** All 242 Python tests passed under each simulated provider with external connections blocked. Sixteen new tests cover metadata validation, scoped proposals, ambiguity, invalid or incomplete replies, dated retrieval, Qdrant result checks, usage and scoring. Local previews narrowed 157 passages to 15 for the current reassignment policy and eight to four historically. Skipped Java, frontend, browser, live OpenAI and answer generation checks.

**Live verification.** The [three-case comparison](WEEK2_EVALUATION_PLAN.md#metadata-filter-comparison) measured identical mean Recall@5 of 77.8% across modes. An ungrounded suggestion for case 08 was rejected. Skipping extraction when no eligible constraint is named fixed the interrupted comparison. Case 25 still misses two references. [D15](DECISION_LOG.md#d15--keep-metadata-filters-optional) records why the additional filters remain opt-in.

## 2026-12-13 · W2.5 historical answer correction

The [v2 answer path](WEEK2_KNOWLEDGE_BASE_PLAN.md#ask-a-policy-question-on-windows) supplies effective intervals, checks the requested revision against the selected date and clarifies direct contact questions using the matched heading. If the model returns an empty claims array, a narrowly matched routing instruction can be quoted directly. No extra model request, change to the similarity floor or expansion of document access.

**Windows verification.** All 226 Python tests passed under each simulated provider with external connections blocked. Five additional tests cover date mismatches, a different topic at a leap-year boundary, conflicting or conditional instructions, invalid replies and the empty-draft path. Skipped Java, UI, browser and live OpenAI checks. No chatbot integration changes.

**Live verification.** The [historical answer recheck](WEEK2_EVALUATION_PLAN.md#historical-answer-recheck) returned Desk A through a direct quote, Desk B through generation and no unsupported rate. The clearer question also produced Desk A through Mistral on fixed historical evidence. Verified the final prompt equivalence offline. Unrecognized wording can still lead to abstention. See [D14](DECISION_LOG.md#d14--clarify-dated-contact-questions).

## 2026-12-13 · W2.5 standalone cited answers

Started from the [W2.4.4 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/27) at `3bcbabc`. The [Windows command](WEEK2_KNOWLEDGE_BASE_PLAN.md#ask-a-policy-question-on-windows) previews locally and supports a single read-only search followed by at most one generation call. Added a separate v1 prompt, source titles, whole-passage budgeting and claim-level citation checks. Agent startup, browser chat, dependencies and business actions are unchanged.

**Offline verification.** All 221 Python tests passed under each simulated provider, including 18 new tests. The first provider contract test mocked the wrong HTTP library. Switched to the same HTTPX2 transport as the existing chat tests. Final runs blocked external connections and recorded no attempts. The Windows preview showed 157 eligible passages and zero provider calls. Skipped Java, frontend, browser, live OpenAI and agent chat tests for this standalone feature.

**Initial live results.** [Four synthetic cases](WEEK2_EVALUATION_PLAN.md#cited-answer-checks) exercised Mistral and read-only Qdrant. The corrected lookup found the exact heading, and the missing-policy and undocumented-rate cases withheld answers. Historical case 08 initially declined a supported fact. The provisional similarity floor and dependency checks can over-reject. See [D13](DECISION_LOG.md#d13--verify-each-claim-before-displaying-an-answer).

## 2026-12-13 · W2.4.4 standalone semantic search

Started from the [W2.4.3 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/26) at `f5889c5`. [Preview or search policies on Windows](WEEK2_KNOWLEDGE_BASE_PLAN.md#search-policy-passages-on-windows). Trusted local metadata limits the search before ranking. Results include similarity scores, reviewed text and source references. No chatbot, dependency or index changes.

**Windows verification.** The preview found 157 eligible current passages and eight for November 30. All 203 Python tests passed under each simulated chat provider with external connections blocked. Nine new tests cover scope, dates, preview, query validation, timeouts, incomplete collections, result order and tampering. Skipped Java, frontend, browser and live chat suites for this standalone command.

**Pre-PR rerun.** The simulated Mistral suite reported one error in the existing SQLite lock recovery test. That test passed five isolated runs and all 203 tests passed on the full Mistral rerun. The cause remains unconfirmed.

**Live retrieval.** [Three synthetic questions](WEEK2_EVALUATION_PLAN.md#three-live-searches) used 49 Mistral prompt tokens and three read-only Qdrant searches. Both the current eligibility rule and the historical desk rule ranked first. The paraphrase found only one of two required anchors. W2.5 needs to handle insufficient evidence before presenting a cited answer.

## 2026-12-13 · W2.4.3 policy vector indexing

Started from the [W2.4.2 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/25) at `12a1341`. Added a [read-only preview and explicit indexing command](WEEK2_KNOWLEDGE_BASE_PLAN.md#index-policy-vectors-on-windows). The command rejects incomplete or incompatible bundles, compares all existing points before insertion, and verifies the result. No chat or dependency changes.

**Live Windows checks.** The initial preview correctly rejected the one-passage checkpoint. Reused that vector and generated 164 more from reviewed synthetic passages in 11 Mistral requests. Validated 165 distinct vectors of 1,024 dimensions. Inserted all 165 into the empty `loan_policies` collection, including 157 active and eight archived records. Verified the stored vectors and metadata. A repeat run with writes blocked required zero submissions. Exact counts confirmed 165 policy points and three unchanged test points. The final read-only preview showed zero missing.

**Offline verification.** All 194 Python tests passed under each simulated chat provider with external connections blocked. Ten new tests cover stale bundles, incompatible models, repeat runs, pagination, interrupted batches, lost responses and conflicts. Java, frontend, browser and live chat suites were skipped for this standalone change.

**Limitations.** Inspect point metadata in the dashboard and match `chunk_id` with the local section-aware chunks. The indexer stops on conflicts and cannot migrate a changed corpus automatically. A verified index does not measure retrieval quality. W2.4.4 will test semantic search separately.

## 2026-12-13 · W2.4.2 Qdrant Cloud collection

Started from the [W2.4.1 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/24) at `b6df6af`. Implemented a provider-independent collection interface and [Qdrant Cloud setup and checks](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-qdrant-cloud-on-windows). Reused HTTPX and exposed the existing chunking version as a constant. No dependency or chat startup changes.

**Live verification.** The initial read confirmed that `loan_policies` was absent. Created the collection and checked it again from a separate Windows Python process. Verified green status, 1,024 dimensions, cosine distance and matching Mistral and chunking metadata. Exact counts were zero policy points and three existing synthetic test points. No document uploads, embedding requests or cluster restarts.

**Offline verification.** All 184 Python tests passed for each simulated provider with external connections blocked. Twelve new tests cover the interface, read-only defaults, repeated setup, concurrent creation, incompatible schemas, timeouts, unsafe endpoints and sanitized failures. Java, frontend, browser and live chat suites were skipped for this standalone Python increment.

**Next review.** Inspect both collections in the dashboard. W2.4.3 must validate a complete, compatible embedding bundle before indexing. The single-passage checkpoint remains local.

## 2026-12-13 · W2.4.1 Mistral embeddings

Started from the [W2.3 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/23) at `9c6facf`. Added an independent [embedding preview and opt-in commands](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-mistral-embeddings-on-windows). The preview verified 157 current and eight archived passages against the reviewed corpus. No dependency or chatbot startup changes.

**Live verification.** Exactly one synthetic passage from AUTH-007 v1.0 section 01 on page 2 produced one validated 1,024-dimensional vector. The local reference count was 147 and the provider reported 188 prompt tokens. Verified the saved checkpoint against its chunk ID. No other policy passages were sent. The partial result stays outside Git.

**Offline Windows verification.** All 172 Python tests passed for each simulated chat provider with external connections blocked. Twelve new tests cover input limits, malformed responses, timeouts, ordering, checkpoint reuse and model changes. A separate mocked run in a temporary directory processed all 165 passages in 12 batches and repeated with zero requests. Java, frontend, browser and live chat runs were skipped for this standalone increment.

**Limits.** The local byte guard is conservative. Exact Mistral usage across the corpus and provider-side truncation behavior remain unverified. Keep the partial file out of future indexes. Next review the local vector database plan independently of a full paid run.

## 2026-12-13 · W2.3 local chunking comparison

Started from [PR #22](https://github.com/ynvbalu/loan-user-chatbot/pull/22) at `3f8361c`. The [chunking command](WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-chunks-on-windows) revalidates source documents and writes two sets of passages to the ignored `var/knowledge/chunks.json`. Each includes source locations, character offsets, a stable ID, heading, measured token count, overlap and boundary type. The separate evaluation command keeps answer labels outside the chunking path.

**Windows verification.** Both strategies reconstructed all 128 sections without gaps and retained all 67 anchors. Each produced 157 active and eight archived chunks. The initial section-aware method cut the HTTP 409 table row between sentences. Prioritizing row ends kept all 62 Markdown rows intact, compared with 60 for fixed windows. Repeated the [comparison](WEEK2_EVALUATION_PLAN.md#passage-preservation) with the cached reference tokenizer and checked 520 randomized Unicode and overlap examples. All 160 Python tests passed per simulated provider, including ten new regression tests. External connections were blocked for the suites. Skipped Java, frontend, browser and live model tests for this local Python change.

**Next review.** Compare the HTTP 409 row in LOAN-API-002 section 06. The 160-token budget is provisional. Rebuild with the actual embedding tokenizer and test truncation before indexing in W2.4. No embedding calls, vector database or chatbot retrieval are active.

## 2026-12-13 · W2.2 local document ingestion

Started from the [W2.1 merge](https://github.com/ynvbalu/loan-user-chatbot/pull/21) at `8e4c485`. The [offline importer](../loan-user-agentic-python-service/src/rag/ingestion.py) validates the manifest and source hashes, extracts numbered sections and replaces an ignored local snapshot. See [D07](DECISION_LOG.md#d07--rebuild-a-local-snapshot-for-w22). The PDF reader is now pinned in both dependency lists and the Poetry lockfile. Chat startup and tool behavior are unchanged.

**Windows verification.** Imported 12 active and two archived revisions with 128 sections. Repeating the import reported zero additions, changes and removals. All 67 evidence references survived in their expected sections and all 54 PDF references matched their pages. Verified the [PowerShell example](WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-the-library-on-windows) against the approval matrix on page 2. Git ignores the generated file.

All 13 ingestion tests and six dataset tests passed within the 150 Python tests run per simulated provider. External connections were blocked. Temporary fixtures covered additions, edits, deletions, supersession, malformed input, missing sources, invalidation and a failed file replacement. Poetry lock and installed dependency checks passed. Skipped Java, frontend, browser and live model tests for this offline Python increment.

**Limits and next step.** Use selectable-text PDFs with complete sections on their declared pages. If replacement fails, treat any old file as stale. The chatbot has no search access yet. W2.3 will compare chunking strategies against these section references.

## 2026-12-13 · W2.1.1 Riverglass operating manuals

Expanded [nine current manuals and three guides](WEEK2_KNOWLEDGE_BASE_PLAN.md) with document controls, procedures, exception tables, filled case records and revision histories. All 12 use the same fictional organization. Each points to four related sections. The two archived PDFs remain byte-for-byte unchanged. The 30 evaluation cases now include 67 evidence references, 54 of them tied to specific PDF pages. No application or dependency changes.

**Windows verification.** All six dataset checks passed with the isolated PDF reader. The suite checks hashes, revision dates, section links, source pages and exact passages. Checked all 72 active PDF pages for text outside the page or overlapping words and inspected the reassignment manual visually. All 137 Python tests passed for each simulated provider with external connections blocked. Skipped Java, frontend, browser and live provider runs for this dataset change.

**Manual review.** Follow cases 14 and 25 in the [reading guide](WEEK2_KNOWLEDGE_BASE_PLAN.md#how-to-read-a-riverglass-manual). Review the simulated workload rules separately from the behavior enforced in the application. Page and passage checks do not measure retrieval quality. W2.2 will start with extraction and refresh.

## 2026-12-13 · W2.1 sample documents and reference answers

The [Riverglass library](WEEK2_KNOWLEDGE_BASE_PLAN.md) expands the original six-guide plan to nine active PDFs, three Markdown guides and two archived PDFs. The manifest separates fictional guidance from demo behavior. The 30 questions and reference answers include 57 source references. Case 11 now asks for missing role information. Cases 29 and 30 test unsupported questions.

**Windows verification.** All five dataset tests passed with an isolated PDF reader. Checks covered inventory, file hashes, dates, scenarios, negative fixtures and passage extraction. The initial layout check caught a heading capitalization mismatch in the manifest, which was corrected. Inspected the approval matrix visually and checked text bounds across all 11 PDFs. All 136 Python tests passed per simulated provider with external connections blocked. No app dependencies changed. Java, frontend, browser and live provider tests were skipped for this dataset-only change.

**Next review.** Compare current and historical passages with the [three manual examples](WEEK2_KNOWLEDGE_BASE_PLAN.md#try-three-questions-by-hand). Review the answer key before W2.2. No indexing, model calls or retrieval scores are part of W2.1.

## 2026-12-13 · W2.1 planning (superseded)

[Drafted a source inventory and evidence map](WEEK2_KNOWLEDGE_BASE_PLAN.md) for six operating guides and 15 evaluation cases. Checked the chat rules against the Python tool and route logic and the selected-loan rules against the Spring transaction. The manual API makes the absence check conditional. Chat requires it. Cases 03 and 09 are the proposed first review.

The subsequent W2.1 implementation expanded this proposal to include PDFs, archived revisions and 30 questions.

## 2026-12-13 · Project documentation and Week 2 planning

**Week 1 release.** Published [v1.0.0 — Agentic AI Foundation](https://github.com/ynvbalu/loan-user-chatbot/releases/tag/v1.0.0) on 2026-12-13. The annotated tag at [20104c8](https://github.com/ynvbalu/loan-user-chatbot/commit/20104c8349e00c9bedb04fb5ef5956e79e65dce5) includes [PR #19](https://github.com/ynvbalu/loan-user-chatbot/pull/19). Its tree matched the tested feature branch at `a8d401e`. [WEEK1_IMPLEMENTATION.md](WEEK1_IMPLEMENTATION.md) remains the original snapshot at `057e584`.

| Week 1 increment | Merged changes | Where to verify |
| --- | --- | --- |
| Conversational agent | Budgeted history, provider choice, browser tests, context isolation, external prompts and three skills | [Phase 4 tracker](#phase-4-tracker), PRs #1–6 |
| Reliable writes | Time and iteration limits, bounded retries for reads, keyed replay and transactional receipts | [Duplicate write checks](#phase-46-duplicate-write-verification), PRs #7–8 |
| API and measurements | Structured replies, tokens, latency, estimates, SQLite, summary API and dashboard | [Structured response checks](#phase-21-structured-response-verification) through [dashboard checks](#phase-27-dashboard-verification), PRs #9–14 and #17 |
| Recent fixes | Partial usage totals, cached pricing, conversational commands, money clarification and provider authentication guidance | [PR #18](https://github.com/ynvbalu/loan-user-chatbot/pull/18) and [PR #19](https://github.com/ynvbalu/loan-user-chatbot/pull/19) |

**Release verification on Windows.** All 131 Python tests and 24 Edge browser scenarios passed for each simulated provider (OpenAI and Mistral). All nine Spring tests, frontend lint and the TypeScript/Vite build passed. Vite warned about a JavaScript bundle above 500 kB. A metrics timeout occurred in an earlier development run. Separate live `get_user_count` checks succeeded for both providers. The release tests used no live model calls.

**Documentation only.** Added a [navigation guide](../README.md#project-guide), branch and maintenance instructions, project decisions, open questions, technology options, deployment checks and Week 2 plans. Week 2 has no implemented retrieval component or measured scores. Application tests and live calls were skipped for this documentation change.

**Documentation verification on Windows.** Checked all 11 Markdown files in this change. All 165 local links resolved, including 51 heading references. Checked table widths, fenced blocks, evaluation IDs 01–15, original line preservation and common private-link or credential patterns. `git diff --check` passed. Verified the GitHub release and tag target separately. Other external links and rendered diagrams were not tested.

**Next review.** Review the [proposed Week 2 decisions](DECISION_LOG.md) and approve the [first corpus and evaluation labels](WEEK2_IMPLEMENTATION_PLAN.md#proposed-corpus-and-indexing-rules). Keep credentials, cohort materials and private links outside the repository.

## Earlier Week 1 records

The entries below describe the state at each increment. Later entries above may supersede old pending work.

**2026-12-12 · Phase 2.7** — React AI Metrics dashboard implemented on the local Phase 2.6 API commit `8ebfaea`. Week 1 baseline `057e584` on `main`.

## 2026-12-12 Conversational loan and availability commands

- In Python `src/core/tools.py`, accept a leading "then" and a matching owner's OOO explanation. Ignore extra whitespace and one accidental trailing backslash during validation. The original direct transfer syntax remains unchanged. A conversational transfer needs a next-turn confirmation and a fresh eligibility check.
- In `src/prompts/v1/system.txt` and `src/api/routes.py`, distinguish money requests from loan ownership. "Move funds" clears any pending approval and asks for an explicit loan request. Provider authentication errors identify the setting to check without displaying credentials. A possible write still returns an uncertain outcome.
- Windows verification with external calls blocked passed all 131 Python tests per provider using `python -m unittest discover -s tests`. The new cases in `tests/test_transfer.py` and `tests/test_token_usage.py` exercise wording, mismatched intent and simulated 401 responses at both model calls.
- `e2e/model_stub.py` and `e2e/tests/chatbot.spec.ts` exercise the reported phrases through the browser with simulated model output. Windows `.\Run-E2E-Tests.cmd` passed 24 scenarios each for simulated Mistral and OpenAI. One OpenAI run logged a metrics storage timeout. Browser checks covered the wording changes. The subsequent authentication handling was verified in Python with simulated failures. Live provider behavior and credentials remain unverified.

## Metrics coverage and cached Mistral input

The dashboard distinguishes complete totals from reported tokens and estimated subtotals. The API preserves null full totals for incomplete coverage. Rows with no estimate remain unchanged because request totals do not capture the original cache breakdown. New Mistral Small 4 estimates use the published cached-input rate.

- Regression tests cover cached reads, malformed reports, mixed coverage and a missing estimate followed by a priced request. All 127 Python tests passed per simulated provider. Frontend lint and production build passed with the existing bundle-size warning.
- A live read-only Mistral lookup returned complete usage and an estimate. The browser displayed the same subtotals as the local API after restart.

## Phase 2.7 dashboard verification

The [AI Metrics page](../loan-user-frontend/src/pages/Metrics/index.tsx) shows stored totals, provider filters and manual refresh. Chat submissions refresh the active summary. The Python process needs the Phase 2.6 endpoint.

- Frontend lint, TypeScript and Vite production build passed on Windows. Vite reported a JavaScript chunk above 500 kB.
- All 22 Edge scenarios passed per simulated provider. The dashboard check compared totals against the isolated SQLite-backed API before and after chat, then selected a provider without data. A mobile test simulated a failed read and verified recovery, missing totals and page width. Live models were skipped.

## Phase 2.6 metrics API verification

The [summary API](../loan-user-agentic-python-service/README.md#metrics-summary-api) reports aggregate metrics for all stored requests or one provider. The React dashboard remains separate work.

- [API tests](../loan-user-agentic-python-service/tests/test_metrics_api.py) cover empty storage, provider selection, read-only access, missing totals, replay handling and redacted errors.
- On Windows, 125 Python tests passed per simulated provider with external connections blocked. A separate Uvicorn process returned HTTP 200 with 79 requests and two replays from the existing isolated browser test database. Browser scenarios and live model calls were not rerun for this API change.

## Phase 2.5 SQLite verification

[Local SQLite metrics](../loan-user-agentic-python-service/README.md#local-sqlite-metrics) preserve request measurements across service restarts. Access is currently through SQLite. The reporting API and dashboard remain separate work.

- [Persistence tests](../loan-user-agentic-python-service/tests/test_metrics_store.py) cover both response formats, replays, conflicts, private data exclusion, session reset, missing usage, concurrent inserts and recovery from lock contention. The lock test holds the lock until the background write ends, including when the request returns first.
- On Windows, 120 Python tests passed with external connections blocked and 20 Playwright scenarios passed per simulated provider. Each isolated browser run recorded 79 requests including two replays. No live provider calls were required.
- Two independent Python processes used one temporary database. The first left one record and the second increased the total to two.

## Phase 2.4 cost verification

[Cost estimates](../loan-user-agentic-python-service/README.md#estimated-cost-per-request) use the configured provider and model. Every reported call is priced independently. Incomplete reports and unsupported pricing produce an unavailable estimate. Replays cost zero when no model runs.

- [Pricing tests](../loan-user-agentic-python-service/tests/test_cost.py) cover small amounts, cache reads and writes, long prompts, duplicate events, missing usage, unknown models and response headers.
- On Windows, 114 Python tests and 20 Playwright scenarios passed per simulated provider. The scripted 47-input, 13-output lookup produced $0.00001485 for Mistral and $0.00025 for OpenAI. Live charges were not tested.
- The price table is a local snapshot. Persistent storage, conversation totals and dashboard reporting remain separate work.

## Phase 2.3 latency verification

[Request timing](../loan-user-agentic-python-service/README.md#request-timing) includes elapsed chat service time, aggregate model and tool durations and tool call count. Nested model work can appear in both component durations. Cached responses have their own request time and zero model and tool work.

- [Timing tests](../loan-user-agentic-python-service/tests/test_latency.py) use a controlled monotonic clock to check nested extraction, error paths, repeated callbacks, work in progress at timeout, thread isolation and direct approval followed by replay.
- On Windows, 106 Python tests passed per provider with external connections blocked. Both simulated providers passed all 20 Playwright scenarios on the isolated local stack. The loan lookup scenario verifies timing metadata and plain-text replay headers.
- Live provider performance was not measured. The regular services were left running on their previous configuration.

## Phase 2.2 token usage verification

[Token usage](../loan-user-agentic-python-service/README.md#token-usage) is measured per HTTP request and stays separate from cached business results. Structured replies include usage metadata. Plain replies retain their text body and add usage headers. Missing provider reports are flagged and no token estimates are substituted.

- [Token tests](../loan-user-agentic-python-service/tests/test_token_usage.py) cover extraction, streaming, duplicate notifications, concurrent workers, missing or invalid reports, errors, privacy and cache replay.
- On Windows, all 101 Python tests passed per provider with external connections blocked. All 20 Playwright scenarios passed for each simulated provider. One scripted lookup reported 47 input and 13 output tokens across three calls. Replaying it reported zero calls.
- Live provider reporting was not tested. Latency, cost and persistence remain separate steps.

## Phase 2.1 structured response verification

The [JSON endpoint](../loan-user-agentic-python-service/README.md#structured-chat-responses) shares the existing chat execution and replay cache. The widget still uses plain text. The new endpoint exposes the last validated tool outcome. Transfer proposals and uncertain operations have distinct statuses.

- [Structured response tests](../loan-user-agentic-python-service/tests/test_structured_responses.py) cover all five tools, model disagreement with Spring, invalid payloads, approvals, cancellation, uncertain updates and replay across formats.
- On Windows, 93 Python tests passed in each provider configuration with external connections blocked. All 20 Playwright scenarios passed per simulated provider against isolated local services. The new API scenario compares the structured count with Spring and replays the response as plain text.
- No live model calls were made. Token usage, cost and latency tracking and React result cards remain separate enhancements.

## Phase 4 tracker

Use the [roadmap](COHORT_ROADMAP.md) for target files and acceptance criteria. Each row describes the starting point and the next evidence needed.

| Step | Existing capability | Pending work | Status |
| --- | --- | --- | --- |
| 4.1 | Token budget within the ten-exchange limit | Optional live follow-up smoke check | Automated checks passed |
| 4.1.1 | Select OpenAI or Mistral at startup | None reported | Offline checks passed, local testing confirmed by owner |
| 4.1.2 | Playwright browser suite and isolated services | Optional live provider smoke check | 16 scenarios passed for each mocked provider |
| 4.2 | Verified username, isolated execution state and single-use approvals | None reported | Automated checks passed and owner confirmed manual testing |
| 4.3 | Five external prompts and a shared versioned loader | Optional live model comparison | Automated checks passed |
| 4.4 | Three local skills with per-message tool selection | Optional live provider smoke check | Automated checks passed |
| 4.5 | Turn deadlines, bounded reads, single-attempt writes and controlled failures | Optional live provider smoke check | Automated checks passed |
| 4.6 | Per-turn write guard, chat replay and transactional Spring receipts | Optional live provider smoke check | Automated checks passed |

## Existing automated coverage

| Suite | Cases identified by inspection |
| --- | --- |
| [test_chat.py](../loan-user-agentic-python-service/tests/test_chat.py) | Streamed tool responses and empty answer handling without replay |
| [test_idempotency.py](../loan-user-agentic-python-service/tests/test_idempotency.py) | Concurrent submissions, conflict checks, approval identity, timeouts, cache limits and legacy tools |
| [test_reliability.py](../loan-user-agentic-python-service/tests/test_reliability.py) | Retry limits, deadlines, malformed data, uncertain writes, model failures, log and response redaction |
| [test_skills.py](../loan-user-agentic-python-service/tests/test_skills.py) | Discovery, metadata validation, tool restrictions, follow-ups, token budget and write safeguards |
| [test_memory.py](../loan-user-agentic-python-service/tests/test_memory.py) | History window, session isolation, reset, sessionless calls, resolved follow-ups and next-turn confirmation |
| [test_transfer.py](../loan-user-agentic-python-service/tests/test_transfer.py) | Explicit true OOO requirement, failed lookup protection and backend recheck flag |
| [test_prompts.py](../loan-user-agentic-python-service/tests/test_prompts.py) | Startup validation, rendering, caching, version selection and rollback |
| [LoanApiTest.java](../loan-user-backend-service/src/test/java/com/loan/LoanApiTest.java) | Dates, existence and counts, ownership validation and OOO recheck |
| [Frontend scripts](../loan-user-frontend/package.json) | Lint and TypeScript/Vite build |
| [Playwright](../e2e/tests/chatbot.spec.ts) | Dashboard, chat, context, approvals, OOO, ownership and failed requests |

## Phase 4.6 duplicate write verification

[Retry last message](TESTING.md#testing-a-lost-update-reply) reuses the original submission ID. A fresh Send gets a different one. Python checks the ID before consuming an approval and prevents a second write tool from running in the same turn. [Spring receipts](../loan-user-backend-service/README.md#duplicate-write-protection) protect successful keyed updates and transfers for one hour in the local H2 process. An H2 restart loses receipts. Python reply storage is limited to 128 replies per conversation and can be cleared earlier by session eviction, restart or reset.

- All 83 Python tests passed in each provider configuration with external connections blocked.
- All nine Spring tests passed, including independent concurrent transactions, rollback, replay after reassignment, selected loan IDs, conflicts and cleanup.
- Frontend lint and TypeScript/Vite production build passed. Vite reported a large bundle warning.
- The first Mistral test build stopped before the browser launched. Both final Playwright runs passed all 19 scenarios per simulated provider, including losing the reply after a real local update. No live model calls were made.

## Phase 4.5 reliability verification

The [Python service](../loan-user-agentic-python-service/README.md#timeouts-and-retries) applies one deadline to the entire chat turn, including direct confirmation. Only transient Spring reads retry. Both write tools return directly and advise checking the dashboard when the outcome is uncertain. Duplicate submissions across separate requests remain in Phase 4.6.

- All 74 Python tests passed on Windows for each provider with external connections blocked. The 18 new tests include a fake clock, delayed extraction, an in-flight confirmation timeout and repeated parser errors.
- The first Mistral browser run lost its H2 tables after a system clock jump and connection pool recycling. The isolated test database now lasts until its JVM exits. The regular application database configuration is unchanged.
- After the test database fix, all 18 Playwright scenarios passed for each provider with simulated model responses and real local services. Live providers were not called.

## Phase 4.4 skill verification

The Python service discovers local `SKILL.md` files at startup. Trigger phrases select loan analysis, out-of-office management or reassignment instructions for each message. Short follow-ups can reuse a previous topic for a lookup. Changes require explicit instructions in the current message. A request for selected loan IDs cannot become an all-loan approval.

- On Windows, 56 Python tests passed in each provider configuration with external calls blocked.
- All 18 Playwright scenarios passed for each simulated provider using the local React, Spring Boot and Python services. No live model calls were made.
- The Poetry lock check passed with PyYAML pinned directly. The wheel includes all three skill files.

## Phase 4.3 prompt verification

The [versioned templates](../loan-user-agentic-python-service/README.md#prompt-versions) replace inline agent instructions and four extraction prompts. History and scratchpad placeholders remain in Python. Prompt logging no longer prints full templates, user inputs or extraction replies.

On Windows, `python -m unittest discover -s tests` passed 42 cases per provider with external connections blocked. The tests include an invalid-version startup failure and a temporary second version for rollback. `.\Run-E2E-Tests.cmd` passed all 17 cases per mocked provider. The Poetry wheel contained all five v1 files. A source comparison confirmed the original instructions were retained after whitespace normalization and moving reference guidance to the system template. No live provider requests were made. React and Java application code were unchanged.

## Phase 4.2 context verification

[Conversation state](../loan-user-agentic-python-service/src/core/memory.py) now retains one validated username independently of history and approval. The route passes only the reference to the agent alongside the existing input and transcript. Prompt accounting includes the reference. The tools distinguish a valid user with zero loans from an unknown username. Transfers and multiple resolved users clear the single-user reference. Requests waiting for a lock keep their session registered during reset or eviction.

On Windows, `python -m unittest discover -s tests` passed all 35 cases for each provider with external connections blocked. Tests cover cross-session interleaving, same-session serialization, queued reset, idle and capacity eviction, failed turns, ambiguous targets, exact expiry and concurrent confirmations. `.\Run-E2E-Tests.cmd` passed 17 scenarios in each mocked provider mode. The new [browser scenario](TESTING.md#testing-a-follow-up-after-history-eviction) verifies that the reference survives transcript eviction and clears on reset. No live model requests were made. Java and React application code did not change.

## Phase 4.1.2 browser verification

Ran `.\Run-E2E-Tests.cmd` in headless Edge on Windows with `E2E_PROVIDER` set to `mistral` and then `openai`. All 16 cases passed in each mode with the model transport stubbed. The initial run exposed a Vite dev-server conflict and a test message larger than the available budget. The runner now serves a separate preview build. The history test uses eight individually valid messages to trigger trimming. A failed run produced a screenshot and trace, and the successful run produced the HTML report.

Verified that the test ports closed and the original services passed `.\Start-Chatbot.cmd --check` afterward. The Python suite passed 23 tests per provider, all four Java tests passed, and frontend lint and build passed. The optional [live smoke test](TESTING.md#optional-live-smoke-check) was discovered but no paid model calls were run. LangChain emitted a deprecation warning for the existing `InMemoryChatMessageHistory` class.

## Phase 4.1.1 provider selection

The Windows launcher and Python settings now share provider selection. [The model factory](../loan-user-agentic-python-service/src/core/llm_factory.py) configures the agent and extraction calls. Mistral uses JSON extraction and conservative byte counting. Missing or non-boolean OOO status cannot trigger a write. No frontend, Java or dependency changes.

The Python suite passed all 23 tests in each provider mode with external connections blocked. [Provider tests](../loan-user-agentic-python-service/tests/test_llm_provider.py) include an HTTP simulation of a streamed Mistral tool call, extraction and final answer. The owner reported successful local testing after switching providers. See [Windows instructions](../loan-user-agentic-python-service/README.md#choose-a-provider).

## Phase 4.1 verification

- Added [context.py](../loan-user-agentic-python-service/src/core/context.py), budget settings, per-iteration prompt selection in `agent.py`, extraction checks in `tools.py` and a plain-text overflow response in `routes.py`. Existing `memory.py` already caps storage and separates pending transfers. Selection reads the locked snapshot without modifying storage.
- Declared the existing `tiktoken` 0.14.0 dependency directly in both manifests and synchronized the Poetry lockfile. See [budget settings and first-run cache setup](../loan-user-agentic-python-service/README.md#token-aware-history).
- Before changes, the [Windows commands](../AGENTS.md#windows-verification) passed 8 Python tests, 4 Java tests, frontend lint and build. Maven used the local installation under `C:\Tools` and required access to the local dependency cache. Java and frontend code stayed unchanged.
- After changes, `python -m unittest discover -s tests -v` passed 17 tests. [test_context.py](../loan-user-agentic-python-service/tests/test_context.py) and `test_memory.py` cover boundary cases, multilingual input, tool arguments, oversized scratchpads, extraction limits, history selection and approval preservation. A second run with external socket connections blocked and Windows loopback allowed also passed all 17. `poetry check --lock` and `git diff --check` passed.
- No live OpenAI requests or integrated browser checks were run. Token estimates include a configurable margin for provider formatting. A cold cache requires a vocabulary download for known models.

## Initial documentation review

- Inspected the tracked repository layout, startup scripts, dependency files, existing documentation and requirements notes, request paths, session lifecycle, tool execution, backend transactions and tests. Recorded the [baseline](WEEK1_IMPLEMENTATION.md) and [working instructions](../AGENTS.md).
- The review was documentation-only. Application tests, builds, service startup and live model requests were not run. No passing runtime baseline is claimed.
- Proposed scope for loan analysis starts with the existing presence and count queries. The final duplicate prevention step proposes optional request identifiers and H2 receipts. These are design decisions for review.
- Record the date, step, changed files, commands, results, skipped checks and remaining risks for each increment. Mark a step complete only after verifying its acceptance criteria.
