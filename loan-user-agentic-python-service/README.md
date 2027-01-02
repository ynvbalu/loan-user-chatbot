# Loan chatbot service

## Explicit file review

W3.1.3 connects the [chat widget](../loan-user-frontend/src/components/ChatbotWidget.tsx) to the [review API](src/api/review.py). Set `REVIEW_GRAPH_ENABLED=true` in the FastAPI process environment before starting the service. Restart it if already running. The default is off. The rest of the [local setup](../README.md) stays the same.

1. Open the chatbot in **Loan assistant** mode. Choose **Review file**. The button stays hidden in public document searches and on disabled or older servers.
2. With [financial chat](#financial-document-chat) configured (`LLM_PROVIDER=mistral`, `FINANCIAL_CHAT_ENABLED=true`, existing verified index and provider access), the panel offers CFPB Regulation X, its official interpretations and archived VA Manual 26-3. Enter public text only. Do not include applicant details. Browsing the choices leaves your draft and pending transfer intact.
3. **Start live review** sends the public question through [LangGraph](src/review/evidence.py). It retrieves passages using a fresh Mistral embedding and Qdrant. If passages are available, Mistral selects evidence and the server validates the citations. A new review incurs provider usage and cancels a pending transfer in this session. No loans move. Enable `RAG_RETRIEVAL_DETAILS_ENABLED=true` to inspect the ranking.
4. **Back to chat** restores the composer. **New Chat** resets the session. Typing “Review my loan application” in ordinary chat gives directions to the button without starting a review.

W3.1.4 adds **Supervisor decisions** to each new public result. Expand it to inspect each step without making another request. An empty search skips assessment. Unsupported questions prompt clarification. If any retrieved passage fails the source checks, the review stops before model assessment and withholds the invalid ranking. Check the source manually. No case is filed. A replay shows the original reasons and reports usage for the replay request only. The model count excludes the embedding.

W3.1.5 adds **Validation checks** below **Supervisor decisions**. Expand it to see each specialist's input and output checks without starting another search. For example, ask the archived VA manual “Which technician is on duty at the VA regional office right now?” Valid passages can pass source checks while none support the question. The expected result is **Insufficient evidence**. A failed check instead stops the review for manual inspection.

Each review has separate [working state](src/review/supervisor.py) for one run. The supervisor binds each assignment to the case, revision, specialist and attempt. The [public contracts](src/review/public_contracts.py) keep the retrieved passages immutable. The assessment can select positions in that list or abstain. The server builds citations from the original passages. The public response includes `validation.revision` and ordered `validation.checks` with the worker, input and output flags and passage counts. Offline intake and policy steps carry a `check` each. The summary contains no case or session identifiers.

The review widget checks validation counts against the workflow and citations, checks the expected model and search counts for a supervised reply and checks each citation against the pinned edition. When reindexing a newly reviewed edition, update the [widget check](../loan-user-frontend/src/services/review.ts) alongside the [source catalog](src/rag/financial.py).

The [supervisor](src/review/supervisor.py) allows three public steps including the outcome, one search and at most one assessment. The offline workflow allows four steps including the outcome and at most two sample policy calls. Both enforce a turn deadline, reject stale observations and stop at the terminal node. The API returns an ordered `supervisor` list of step and reason pairs alongside the existing `steps`. The browser checks their agreement before displaying citations.

If the source becomes unavailable while the widget is closed, reopening it preserves your draft and disables the start button. Use **Back to chat** and choose **Review file** again to open the currently available mode.

Try “According to Regulation X section 1024.40(a)(1), when must personnel be assigned to a delinquent borrower?” Then choose the VA manual and ask “In the archived VA manual, who is assigned the case if the loan defaults again after reinstatement?” Check the cited edition and location for each. The sources are pinned historical copies. The public document search does not fetch new editions, accept application uploads or assess a borrower.

The widget discovers live choices through `GET /api/v1/review/sources`. The [live endpoint](src/api/routes.py) at `POST /api/v1/review/evidence` requires `session_id` and `request_id` as UUIDs, `financial_source` and `text`. The response includes the observed steps, request identity, replay and cancellation flags, validated extracts when supported, and usage for this request. An error never automatically resends a paid question or switches to samples.

Without a configured public review, the enabled graph offers [offline examples](#scripted-file-review) through `GET /api/v1/review/scenarios`. In that mode only, select a sample and press **Start review**. The separate `POST /api/v1/review/start` accepts the two UUIDs plus one named `scenario`. Its steps use no paid calls.

**Retry review** on a live review sends the original request with `replay_only: true`. It can recover a saved answer without another search. The server returns 410 if the result is gone and 503 if the original review stopped. A fresh paid attempt requires **Start live review**. API clients should also set the flag when recovering lost replies. Omitting it can start a new search after a server restart or cache eviction.

The [session lock](src/core/memory.py) orders reviews with chat and reset. Review receipts stay in memory for up to one hour, at most 128 per session, separate from business replies. Reset or restart clears them. They provide no case history or resume. Disabled, conflicting and invalid starts return 404, 409 and 422 respectively. Unavailable or timed-out runs return 503 or 504 without switching to ordinary chat. See the [routing tests](tests/test_review_routing.py) and [public review checks](tests/test_financial_chat.py).

## Application PDF check

W3.2.1 adds **Application PDF** to **Loan assistant → Review file** when `REVIEW_GRAPH_ENABLED=true`. It works alongside the sample or public panel with no additional provider or index configuration. Use only fictional training files. The confirmation is a user declaration. The checker cannot determine whether personal data is real.

1. Choose one unencrypted text-based PDF up to 5 MiB and 20 pages. Selecting it sends nothing.
2. Confirm it contains only training data and click **Upload and validate**. Starting a file check clears a pending transfer. No model, loan API, chat history or index receives the document.
3. If a page lacks usable text, replace the file with a text-based export. Switching away from the application panel, removing the file or starting a new chat clears the selection. A pass confirms basic readability only. No loan fields are extracted and no resumable case is created.

The [application API](src/api/application.py) exposes limits via `GET /api/v1/review/application`. Send raw bytes to the same path with POST, content type `application/pdf`, UUID headers `X-Review-Session` and `X-Review-Request`, and `X-Training-Only: true`. The browser checks the extension and sends no filename. FastAPI limits the stream even without Content-Length. The [local parser](src/review/pdf_check.py) has eight seconds to check structure, encryption, page count and text. Every page needs at least three alphabetic characters. This simple threshold can miss a scan with a text header or reject a numeric-only page. There is no OCR or malware scan.

Completed checks report the request ID, byte count, outcome, page count when available, unreadable page numbers, transfer cancellation and replay status. The server discards bytes and text. It keeps a digest and compact result in the existing session receipt cache for up to an hour. Repeating the same request returns the receipt without consuming a newer transfer. Reusing the ID with different bytes returns 409. **New Chat** clears the session. Treat uploaded content as data only.

The browser offers uploads only for HTTP or HTTPS chat endpoints on `localhost`, `127.0.0.1` or `[::1]`. The application API also checks the browser's `Origin` against those hosts before accepting files, starting extraction or returning receipts. Command-line requests can omit `Origin`. Keep the local service on loopback without forwarding uploads. Redirects and limits above the training caps disable the picker. Each upload slot stays occupied until its parser exits, including during cancellation.

If the reply is lost, choose **Recover result**. The browser sends a bodyless `GET /api/v1/review/application/receipt` with the original session and request headers. Only a matching completed PDF result can return with `replayed=true`. A 410 means the result is unavailable. Confirm again before starting a new upload. Recovery cannot run the parser, create a session or cancel a subsequent transfer.

## Application extraction

W3.2.2 uses the existing **Application PDF** panel. Start FastAPI with `REVIEW_GRAPH_ENABLED=true`, `LLM_PROVIDER=mistral` and the existing private Mistral configuration. You do not need financial search, policy indexing or a new model dependency. Selecting or validating a PDF makes no model request. To extract, check **Send all page text, including values, to Mistral** and click **Extract fields with Mistral**. Use fictional training files only. This sends the entire extracted text to the provider, including any names, IDs, numbers and instructions printed on the pages. There is no automatic redaction. Other providers retain local validation.

1. The browser resends the selected PDF to the local service. The server verifies the current session, original validation ID, byte count and digest. A changed file needs a fresh check and consent. The isolated parser rereads up to 64 KiB of text. The request must also fit the existing input budget, including the prompt and response schema. No pages are silently truncated.
2. The [LangGraph supervisor](src/review/supervisor.py) assigns one [extraction task](src/review/extraction.py). Mistral receives physical page numbers and text in one paid call. The service sends no file metadata, session IDs, conversation history or tools. The output contract defines business concepts. No list of acceptable input headings is needed. The model proposes each field's original value, page, contiguous quote and uncertainty.
3. [Local evidence checks](src/review/application_fields.py) match the exact text after whitespace normalization and check value boundaries. An invented value, invalid page, stale assignment or malformed response stops the review. When a value exists on its page but the proposed quote is unsupported, the service withholds that fact and flags the page. Dates, money, percentages and terms are normalized only after the evidence check. Conflicting cited alternatives remain visible without selecting a winner.
4. Before saving fields, the service checks that it recorded one model call and that the supervisor's decision agrees with the field statuses. Recovery returns the same evidence with zero new calls. The model can miss fields or misinterpret a figure. Review the original before relying on the result. No credit decision, case update, indexing, or transfer runs here.

**Examples.** The checker accepts `USD 50 000`, `.75%` and `twenty-five years` as 50,000.00 USD, 0.75% and 300 months. It rejects a shortened quote that changes any of those values. A file may pass the readability check and still exceed the extraction text or prompt limit. In that case the service returns HTTP 413 before contacting Mistral. Replace the file with a shorter training PDF and validate it again.

**Training limits.** See the [layouts](../docs/W3.2.2_DEMO.md). Extraction requires selectable text. Complex tables may lose their reading order. The schema allows at most 48 facts, 96 characters per raw value and 200 per quote, subject to the configured model budget. Use explicit currency codes and unambiguous dates. A bare dollar sign does not establish USD. Individual quotes and results stay in the local in-memory review receipt until reset, expiry or eviction. The service does not persist full documents. External processing is subject to the provider's data practices.

**API.** `GET /api/v1/review/application/extract` advertises `provider=mistral` and `input=page_text`. POST the original bytes to the same path with the validation upload headers, a fresh `X-Review-Request`, the prior ID in `X-Validation-Request`, and `X-Share-Page-Text: mistral`. Legacy label-only consent is insufficient. A duplicate request with matching bytes returns the receipt with zero new calls. A different payload under the same ID is rejected. After an interrupted response, **Recover extraction** uses a bodyless GET on `/api/v1/review/application/extract/receipt` with the session, validation and extraction IDs. A missing result does not trigger another model request.

## Application clarification

After a successful extraction that needs evidence, **Clarify application** asks about conflicts first, then uncertain fields and missing values. A conflict requires a choice from the cited evidence. If neither value is correct, leave the question open and obtain a corrected file. For a missing or uncertain field, check the source and enter the value only if known. Money uses numbers alone, currency has its own field, rates include a percent sign and dates can use `YYYY-MM-DD`.

**Your answers** identifies the selected page or labels a typed reviewer entry without a citation. **Edit** lets you change an answer or reopen the question. **Leave open** moves to the next question. Use **Resume open questions** in the same panel to return to a deferred question. The original extraction, its supervisor decisions and its quotes stay unchanged. Answering every question does not establish that the file meets policy requirements.

A cited amount keeps its explicit currency. If the selected page says CAD 49,000, choosing USD from a different page fails even if both quotes are genuine. The previous answers and revision stay intact. Check the file, then correct or reopen the related answer. A bare dollar sign leaves the currency unspecified. The browser checks that a save preserves every other answer. After a stale edit, **Reload answers** requires a newer revision.

The [application API](src/api/application.py) exposes `GET` and `PUT` on `/api/v1/review/application/extract/clarifications`. Use the same `X-Review-Session`, `X-Review-Request` (extraction ID) and `X-Validation-Request` headers as extraction. GET returns a revision starting at 1, the answers and remaining field keys. PUT sends one change with the current revision. For example, select the second cited amount with `{"revision":1,"key":"amount","action":"select","evidence_index":1}`. The server looks up the value and page. For a rate, use `"action":"enter"` with a `value` such as `"6.5%"`. Use `"action":"reopen"` without a value or index to remove an answer.

[Answer validation](src/review/clarification.py) rejects stale edits (409), unavailable receipts (410) and unsupported changes (422). Saving a change cancels a pending transfer. Repeating the latest identical update or reloading answers does not consume another turn. **Reload answers** uses GET after an interrupted save. No clarification sends a PDF or answer to Mistral, updates a loan or creates a persistent case. New Chat, receipt expiry, eviction or service restart removes access. Changing the PDF starts a separate review. Closing the panel loses the browser's current view.

## Intake validation

An amount or rate can lose meaning if the model copies only the number. The [citation check](src/review/application_fields.py) looks at the text immediately beside the value. For example, a quoted `CAD 49,000` retains its currency even when the model selects `49,000`. A quote that omits an adjacent currency or rate type, or that repeats the selected number ambiguously, requires verification. Typed entries do not repair a missing citation.

After every successful application extraction, including one with no questions, the widget requests the current revision from the [clarification endpoint](#application-clarification). The [service](src/review/clarification.py) derives an `intake` object on GET and PUT. Its `cited` and `needs_evidence` lists and the existing `remaining` list partition the fields for that revision. The client checks the lists against the extracted fields and saved answers before showing a result.

| Status | Meaning | Next action |
| --- | --- | --- |
| `needs_clarification` | One or more questions remain. Previously answered fields can also have gaps. | Check the original quotes. Select a supported value or leave the question open. |
| `needs_evidence` | All questions have answers, but a typed entry lacks a citation or another page still needs checking. | Obtain a corrected PDF and start a new extraction with consent. |
| `ready_for_policy` | Every displayed field has PDF evidence, including any explicit choices among competing values. | Verify the quotes before a separate policy review. |

The seven core fields are product, amount, currency, annual rate, term, application receipt date and file reference. Additional fields count when extracted. **Review field sources** uses the current selection and retains the original evidence below. **Recheck intake** refreshes the same receipt when no answer is being edited. Neither action makes a model request. Reopening a question removes readiness. Product-specific requirements, deadline calculations and human approval remain separate. See the [demo](../docs/W3.2.4_DEMO.md).

## Application policy specialist

After a ready intake, the [policy graph](src/review/policy.py) reads the reviewed training library and asks Mistral to select the common requirements, product-specific documents, review desk and target. The request contains only a library product label and two checklist clauses, plus two timing clauses for complete files. The earlier extraction call sends the full fictional page text. The policy call does not resend the PDF, dates or file reference.

Use `POST /api/v1/review/application/extract/policy` with the extraction's `X-Review-Session`, `X-Review-Request` and `X-Validation-Request` headers. Confirm `X-Share-Policy-Product: mistral` separately. Send only the current integer `revision` in a JSON object. A new check consumes any pending transfer. Recover with a bodyless GET on the same path with `?revision=1` for revision 1 and the same three identifiers. A repeat returns the saved result for that revision with zero new calls. A stopped check without a saved result requires fresh extraction. Edits invalidate the receipt. The normal session reset, expiration and retention limits apply.

The [dated retriever](src/review/policy_retrieval.py) selects DOC-012 on the application date and SLA-009 on the date of the last required receipt. An edition includes its start and excludes its end. Historical editions can apply only inside their own intervals. The training library cutoff limits all evidence. A gap, overlap, stale review, unknown product or uncertain receipt stops the check before the model. The model's selection must agree with the cited cells and the local document list. No attachment authentication, deadline calculation, credit decision or loan write occurs. See the [walkthrough](../docs/W3.3.2_DEMO.md).

### Policy rule selection

For [W3.3.3](../docs/W3.3.3_DEMO.md) the same policy call supplies request-specific choices from the retrieved clauses. Mistral fills `rule_refs` with the product row, the requirement that all items be present and the response to a missing item. With a complete file it also selects the target row, day zero, counting convention, weekdays, holiday treatment, pause and resume rules. The [verifier](src/review/policy_models.py) resolves these choices into `checklist.rules` using local source text. It rejects missing, duplicate, out-of-section, unsupported or unnecessary selections. A correct number alone cannot establish a target.

Keep the training sentences, table parser and [browser checks](../loan-user-frontend/src/services/policy.ts) aligned when adding an edition. A change in meaning or wording requires explicit review. Showing hold instructions does not establish that a hold occurred.

### Policy verification

For selection, recovery and verification, send each review identifier exactly once. Use the JSON revision for selection and a single positive integer query revision for either GET. Duplicate identity headers, a competing query revision on selection or a repeated revision on a GET return HTTP 422 before the service looks up the review.

For [W3.3.4](../docs/W3.3.4_DEMO.md), send a bodyless `GET /api/v1/review/application/extract/policy/verify?revision=1` for revision 1 with the same `X-Review-Session`, `X-Review-Request` and `X-Validation-Request` headers. Omit the sharing header. The service checks the current intake, rereads the training library and compares the selected pages, required receipts, dates, editions, clauses and rules. It does not reopen the uploaded PDF. It uses the selected evidence from the extraction.

Only successful verification sets `verified_against_sources=true`. The response also has `replayed=true`, `model_calls=0` and `transfer_cancelled=false`. Recovery still returns the original snapshot. Neither GET replaces the saved policy result or consumes a pending transfer.

On 409 refresh the intake. On 410 start again with the file. A 422 means there is no supported finding to check or intake needs attention. A mismatch (412), service failure (503) or timeout (504) must hide the finding. Retry the verification GET or refer the case for review. Never turn a failed check into a paid retry.

To update the browser reference, run `python -B -m evaluation.policy_sources` from this service in its configured environment. Review the output against both active and archived policy PDFs before replacing [policySources.json](../loan-user-frontend/src/services/policySources.json). Update the table and rule checks if wording changed. Run the [policy tests](tests/test_application_policy.py) and rebuild the frontend. The reference contains only public training clauses.

For [W3.3.5](../docs/W3.3.5_DEMO.md), a checklist includes `earlier_targets`. Each entry contains an archived timing edition, its quoted clause and the differing number of business days for the same product. Partial checklists and matching targets return an empty list. Excluded rows stay local and do not count toward the selected clauses. Verification compares this list with a fresh read. A mismatch returns HTTP 412.

The issues `overlapping_editions` and `conflicting_rules` stop policy selection before a model call. The supervisor reports `manual_review` and the response has no checklist. Have the policy owner check the effective ranges or competing rows. A newly corrected source requires a fresh review.

## Exception and review specialist

With file review and Mistral enabled, [W3.4.1](../docs/W3.4.1_DEMO.md) follows a supported policy check. Send a bodyless `POST /api/v1/review/application/extract/policy/exceptions?revision=1` for revision 1 with the same `X-Review-Session`, `X-Review-Request` and `X-Validation-Request` identifiers plus `X-Share-Exception-Evidence: mistral`. Supply each identifier and the current revision exactly once. The server rechecks the saved policy against current evidence before reserving the first request. That reservation cancels a pending transfer.

The [specialist](src/review/exceptions.py) makes at most one tool-free Mistral call per intake revision. It sends the required and reported item names and two training instructions. Dates, values, original quotes and file identifiers stay local for this call. The [validator](src/review/exception_models.py) checks the proposed action, missing items and supporting rule. Python counts weekdays after the last required receipt only for complete checklists. The result assumes no holds and the training calendar has no holidays. The browser checks the calendar and source references independently.

The server reads the policy again after the model responds and before saving its result. A change blocks publication and leaves the attempt reserved. On a successful policy verification GET, `exception_status` is `null` for an unused attempt, `saved` for a completed review or `unavailable` for an attempt without a saved result. Only the verification endpoint reports this state.

Use a bodyless GET on the exception URL with the three identifiers for recovery. It rechecks the saved evidence without a provider call or a transfer change. Repeated POSTs also recover the result. A timeout leaves the original reservation in place. Never retry it as a new paid request. Intake edits clear both saved results. A reset or process restart discards the session.

| Outcome | Response |
| --- | --- |
| Missing reported receipts | `needs_evidence` with the required names still missing, no day zero and no counted days |
| Complete reported receipts | `draft` with application pages, policy references and provisional counted weekdays |
| Unsupported model recommendation | `manual_review` with no draft |
| Changed evidence | HTTP 412. Withhold findings and recheck the policy |
| Stale, missing or unsupported input | HTTP 409, 410 or 422. Refresh the revision or obtain current evidence |

## Documented holds

After a complete exception draft, send a single training PDF with `PUT /api/v1/review/application/extract/policy/exceptions/holds?revision=1&version=0`. Use the current revision, the three review identifiers, `Content-Type: application/pdf` and `X-Training-Only: true`. Use zero for the first upload. For a replacement, use the current `draft.register.version` or the `hold_version` returned by verification. See the [training register format and walkthrough](../docs/W3.4.2_DEMO.md).

The service checks the file reference, register, policy and saved draft under the session lock. It returns the original `baseline`, revised `counted_days`, distinct `excluded_days` and the versioned `register`. It saves parsed entries and a digest in session memory. A successful replacement clears pending transfer confirmation. No hold operation calls a model or changes a loan.

An identical retry of the most recent upload at its original version returns the saved result. On a stale revision or version (409), verify again and recover the exception review. An expired review (410) needs a new intake. Changed evidence (412) requires rechecking the sources. An invalid or mismatched register (422) leaves the saved result intact. Correcting the intake clears the register.

The browser reads the saved exception review after a file rejection because the upload can fail before the policy check. Recovery, verification and replay reject saved registers with a different application reference or skipped or reversed page numbers. A fresh verification cannot lower the register version that the browser has already confirmed for that intake.

## Exception flags

After a saved exception draft, use `PUT /api/v1/review/application/extract/policy/exceptions/flags?revision=1&version=0` with the three review headers, `Content-Type: application/pdf` and `X-Training-Only: true`. Use the current intake revision and the last verified `flag_version` (initially zero). The [flag report format](../docs/W3.4.3_DEMO.md) requires a dated header on each page. Confirm the latest signed exercise record with the reviewer. The service checks the structure, dates and file reference. It cannot authenticate a signature.

The response contains the current hold version, the ordered `assessments`, their report rows and the verified RISK-008 edition and clauses. The final assessment is current. A replacement supplies all rows. Its assessment date may stay the same or move forward through the training cutoff. The service keeps up to ten reports in the active session. Only a new save clears pending transfer confirmation. No flag operation calls a model or updates a loan.

Recover using `GET` on the same path with only `revision` in the query and the same three review headers. An identical retry at the immediately preceding version replays the saved result. Missing reports (404), stale writes (409), expired sessions (410), unverified drafts (412), rejected PDFs (422) and unverified flag rules (424) require different recovery actions. Recheck the policy and recover a stale review, correct a rejected file or ask a reviewer to verify unavailable sources. Intake changes reset both the register and flags.

Each report stores `page_count` from the parsed PDF. Both the service and browser check that row pages start at one, stay in sequence and reach that final page. Verification returns `flag_urgent` for the latest validated report alongside `flag_version`. A positive entry triggers the warning even when the report cannot support a tier. If a concurrent hold correction changes `hold_version`, verify again before displaying a date or tier.

## Referral role

If the same figure appears with two currencies, the reviewer confirms which currency applies. The service prefers the amount from that citation and keeps an explicit amount selection intact. A confirmed CAD amount stays outside the USD matrix even if the application also quotes USD.

The flag PUT and GET responses include `referral`. The service uses the currently selected amount and currency evidence, the latest reconciled tier and AUTH-007 sections 1–3 on the report date. The result shows the two application pages, full USD amount, tier, minimum role from each input, suggested `role`, controlling `basis` (`amount`, `tier` or `both`), edition and quoted clauses. [Try all four roles](../docs/W3.4.4_DEMO.md).

When a recommendation cannot be supported, the value is `tier_required`, `amount_required`, `usd_required` or `matrix_unverified`. Keep any critical warning visible. Replacements, identical retries and same-session recovery recompute the recommendation locally. There is no additional endpoint, model call or assignment.

## Consolidated review brief

Use `GET /api/v1/review/application/extract/policy/brief?revision=1&hold_version=0&flag_version=0` with the current values and the same three review headers. Send no body. The service holds the session lock while checking the selected intake and reading one policy snapshot. The result includes seven cited application facts, the checked policy and exception results, optional flags, a prioritized next action and zero new model calls. An unsupported policy can produce a manual handoff with no checklist, date or role.

If the saved report is valid but RISK-008 cannot be verified, `unassessed_report` contains the latest dated rows and page numbers. In that case `flags` is null and the tier and referral are withheld. A confirmed critical event still prompts immediate human attention. Otherwise, after any missing receipts are addressed, `check_flag_policy` asks the policy owner to check the rule. A disputed report uses `check_flags`. In all other cases `unassessed_report` is null.

Expect 409 after a revision or register change, 410 for an absent session or receipt, 412 for evidence that no longer verifies and 422 for incomplete intake or missing review steps. Recheck the current evidence before reopening. This read does not consume a pending transfer or save a human decision. See the [worked example](../docs/W3.4.5_DEMO.md).

## Human reviewer decisions

The brief includes a `brief_id` derived from the checked evidence, an `awaiting_reviewer` flag and a nullable `decision`. Reading it does not start a review. Use the same `X-Review-Session`, `X-Review-Request` and `X-Validation-Request` headers for both JSON requests below. Send no query parameters.

1. On **Review decision**, POST to `/api/v1/review/application/extract/policy/brief/pause`. Copy `brief_id`, `revision`, `hold_version` and `flag_version` from the displayed brief and its policy. A new pause cancels a pending transfer. Check the returned versions, IDs and `status: "awaiting_reviewer"`. An identical retry returns the same wait with `replayed: true`. The [LangGraph node](src/review/human.py) uses an in-memory checkpoint on the extraction receipt. The server owns the thread and interrupt IDs. No HTTP request stays open while the person reviews the file.
2. On explicit confirmation, POST to `/api/v1/review/application/extract/policy/brief/decision`. Send the same four fields, the server-issued `pause_id` from the pause response, a fresh UUIDv4 `decision_id`, `confirmed: true` and one supported pair below. The service rechecks eligibility and resumes the matching interrupt. A stale pause receives 409. A missing or malformed `pause_id` receives 422.

An identical pause request returns the current `pause_id` while that checkpoint is waiting. After a failed resume, reopen the form to get a fresh ID even on unchanged evidence. A delayed choice for the discarded checkpoint cannot complete the new one. An exact retry of an already recorded choice keeps both identifiers.

| Action | Reason | Effect |
| --- | --- | --- |
| `accept` | `verified` | Only a draft at `check_documents` can close as accepted. |
| `correct` | `application`, `holds` or `flags` | Requires `can_request_correction`. Holds require an established calendar. Flags require a draft with fewer than ten reports. |
| `escalate` | `manual`, `policy` or `critical` | Close for manual follow-up. The critical reason requires a confirmed critical exception. |

The service checks the current sources and versions under the session lock. A new choice cancels any pending transfer. An exact retry returns the original receipt with `replayed: true` and leaves a later transfer alone. Reopening the current brief also returns its recorded choice. A changed decision under the same ID, a competing decision or a stale version receives 409. Expired sessions receive 410. Unverifiable evidence receives 412. Invalid choices receive 422.

The service keeps up to 32 receipts per extraction in process memory. After 31 corrections, `can_request_correction` becomes false so the reviewer can still accept an eligible brief or escalate. A change in page layout or row order alone cannot satisfy a correction. The original pages remain available for citations. New Chat, expiry or service restart ends access. The [reviewer walkthrough](../docs/W3.5.1_DEMO.md) uses the current session without identity verification, loan changes, external messages or an additional model call for the choice.

## Scripted file review

W3.1.2 adds an opt-in [LangGraph workflow](src/review/graph.py) to the existing [FastAPI app](src/main.py). Run the same graph from this service directory without starting servers, loading `.env`, supplying API keys or uploading a file. Install the [service dependencies](requirements.txt) in the project's Python 3.11 environment first.

On macOS, preview the options, run all four scenarios or name one. Help works with the graph disabled. A disabled run or an unknown scenario exits with status 2. The switch applies to that command only.

```zsh
.venv/bin/python -B -m src.review --help
REVIEW_GRAPH_ENABLED=true .venv/bin/python -B -m src.review
REVIEW_GRAPH_ENABLED=true .venv/bin/python -B -m src.review outage
```

In Windows PowerShell, use a child process to keep the switch local to the demo.

```powershell
cmd.exe /c "set REVIEW_GRAPH_ENABLED=true&& .venv\Scripts\python.exe -B -m src.review"
```

| Scenario | What the graph does |
| --- | --- |
| `complete` | Counts four sample documents, checks the scripted policy and reaches the draft step. |
| `missing` | Finds three items and requests the cash-flow summary and its receipt date. Stops before policy lookup. |
| `retry` | Times out once, succeeds on the second lookup and reaches the draft step. |
| `outage` | Times out twice and stops for manual review. Produces no draft. |

Each line comes from a node update. The document list and policy responses are scripted. A draft step only signals readiness for human review. There is no actual policy search, saved case, model call, loan decision or transfer. Each run isolates its node events from the caller's LangChain callbacks and disables LangSmith tracing.

FastAPI reads `REVIEW_GRAPH_ENABLED` when it creates the app. Only `true` enables the graph. The default leaves `app.state.review_graph` empty and skips importing LangGraph. Enabling it compiles one graph per app, with fresh state per run. See the [implementation sequence](../docs/WEEK3_IMPLEMENTATION_PLAN.md#implementation-sequence) and [offline tests](tests/test_review_graph.py).

## Financial comparison

See the [Week 2 report](../docs/WEEK2_FINANCIAL_EVALUATION_REPORT.md) and [60 scored rows](../docs/WEEK2_FINANCIAL_RESULTS.csv). Run from this service directory with the service virtual environment active. The preview needs the reviewed financial snapshot, saved chunks and cached o200k_base tokenizer. It uses no network or credentials.

```sh
python -B -m evaluation.financial_experiment
```

For a paid run, use the [pinned MiniLM assets and optional CPU packages](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-reranking-on-windows), set `LLM_PROVIDER=mistral` and configure `MISTRAL_API_KEY` locally. On macOS with the service environment active, the following runs the experiment with optional packages in a temporary uv environment.

```sh
uv run --no-project --active --with onnxruntime==1.23.2 --with tokenizers==0.22.1 python -B -m evaluation.financial_experiment --live
```

`--prepare` creates only the two local indexes and also incurs embedding costs. `--live` includes preparation if needed, 15 shared question embeddings and 60 separate answer checks. Results, query vectors and the two embedding checkpoints stay under ignored `var/financial-comparison/`. The evaluator never updates Qdrant. It resumes completed batches and rows with a matching protocol. After an interruption check usage before resuming, as a request may have been billed before its checkpoint was written. The published comparison is in `run-v8/`. New live evaluations use `run-v9/` to keep decisions made under the revised checks separate. The two verified index checkpoints can be reused.

To verify the published run from its local checkpoints without making any calls, run `python -B -m evaluation.financial_report --run 8`. Omit `--run 8` for a completed run 9. This rebuilds the shortlist from each recorded ranking, checks the prompt version, eligible citations, exact formatted answer and evidence spans, then writes `scores.csv` and `summary.json` under the selected run. It does not invoke MiniLM or a provider. The CSV omits raw replies.

Each live call uses a JSON schema restricted to that request's eligible passage labels. E1 through E5 refer to the five sent passages in order. For a unique recurring assignment or linked contingency, passages outside the matched event stay visible as context. The validator rejects malformed replies, checks that each evidence group still has support after filtering and declines current staffing requests even without an explicit date. The tagged cases and independent questions in the earlier comparisons remain separate.

## Financial document chat

**Chat source** groups Regulation X and official interpretations under the **Consumer Financial Protection Bureau (CFPB)**. The archived Manual 26-3 belongs to the **U.S. Department of Veterans Affairs (VA)**. The full agency name appears below the picker, on cited replies and in retrieval details. Switching sources leaves earlier replies attributed to their original agency and makes no paid request.

Use the existing chatbot with `LLM_PROVIDER=mistral` and `FINANCIAL_CHAT_ENABLED=true` in this service's ignored `.env`. Restart FastAPI. The default is off. The reviewed local financial snapshot, cached tokenizer, `MISTRAL_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY` and matching financial collection are required. Training policy flags and MiniLM are independent.

Open the chatbot and choose **Chat source**. Select CFPB Regulation X, CFPB official interpretations or the archived VA manual. Ask a complete public question such as “Which records does § 1024.40(b)(2) cover?” Avoid personal and account data. Live searches can incur embedding and chat charges. Each turn uses just the question, verifies the ranked hits against the local snapshot and uses the [v6 evidence check](src/prompts/rag/v6/financial_check.txt) by default. Only a verified pair of consecutive procedure steps in separate passages uses the [v5 procedure check](src/prompts/rag/v5/financial_check.txt). Only selected excerpts and their locations are displayed. Incomplete evidence leads to abstention. The indexed editions are dated 2023-04-19 and 2017-06-09 respectively. Links to CFPB pages may show newer text. The VA manual is historical.

The existing `POST /api/v1/process` and `/api/v1/process/structured` accept an optional `financial_source` of `regulation`, `official_interpretation` or `historical_manual`. See `GET /api/v1/financial/sources` for enabled choices. Omit `search_strategy` on financial turns and keep the question within 2,048 UTF-8 bytes. Source changes require a fresh request ID. Structured replies include citations, retrieval count and reported query embedding tokens. AI Metrics counts the search and evidence check, with costs for chat tokens only.

Document turns consume pending approvals and bypass Spring and the loan agent. Financial questions and extracts stay out of future agent prompts. Select **Loan assistant** to resume ordinary chat. **New Chat** clears the session and restores the default mode.

Reloading the tab restores its financial source. If that source is unavailable, choose another source explicitly before sending. The widget keeps unsent drafts separate while switching sources in the same page. It checks the response against the selected source, document ID, location and edition consistency before showing citations.

If an accepted document lookup times out, the server caches the timeout under its request ID. Reusing that ID recovers the result while the cache entry survives. A new submission starts another billable search. A timeout while waiting to acquire the session lock does not reserve the ID.

## Financial evidence evaluation

Both financial evaluation commands apply [evidence safeguards](../docs/WEEK2_EVALUATION_PLAN.md#financial-evidence-safeguards). In paired output, `decision` includes local checks before MiniLM and `reviewed_decision` includes the final recheck. Singular and plural requests require the right contact type for each named recipient in selected text. A reception number alone cannot support a lookup for both reception and the service desk. Fax lines, account IDs and numeric emails cannot supply a missing telephone number.

From this directory, run the offline guard tests with `.venv/bin/python -B -m unittest discover -s tests -p test_financial_guards.py` on macOS or `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_financial_guards.py` on Windows.

Run `.venv/bin/python -B -m evaluation.compare_financial --independent` on macOS or `.\.venv\Scripts\python.exe -B -m evaluation.compare_financial --independent` on Windows for the [independent financial preview](../docs/WEEK2_EVALUATION_PLAN.md#independent-financial-validation). It verifies 15 cases and 16 expected locations locally. Omitting `--independent` keeps the historical set. Adding `--live` requires separate approval. The two synthetic guard probes run offline in `test_financial_guards.py` and are excluded from the live score.

Preview the [15-question financial comparison](../docs/WEEK2_EVALUATION_PLAN.md#independent-financial-comparison) with `.\.venv\Scripts\python.exe -B -m evaluation.compare_financial`. It checks the local citation key offline. Live comparisons require separate approval and the cached MiniLM runtime.

The [financial comparison](../docs/WEEK2_FINANCIAL_EVALUATION_REPORT.md) and the historical [v4 checks](../docs/WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) use the same 15 questions as regressions. Search returns the original dense rank and final rank for up to five verified passages. The optional local evaluation checks list entries and redundant standalone passages. Existing vectors remain compatible.

For VA and CFPB sources, follow the [financial index guide](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#index-financial-references-on-windows) and [standalone financial search examples](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#search-financial-references-on-windows). The separate collection is isolated from training policies and loan operations.

Run `.\.venv\Scripts\python.exe -B -m evaluation.financial_validation` from this directory for an offline [financial validation preview](../docs/WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation). This checks the citation key against the local index checkpoint. Append `--case M3` to select a single case. Live classification requires separate approval and the [cached MiniLM runtime](../docs/WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) for local review of list entries.

Ask the [dashboard](../loan-user-frontend/README.md) a question in plain English, such as **"Is Alex out of the office?"** The selected model interprets the question, LangChain runs the appropriate Python function, and the [Spring Boot API](../loan-user-backend-service/README.md) supplies the current data. We use **OOO** as shorthand for *out of office*.

## Read-only policy chat

W2.8 is an opt-in experiment for synthetic data. Keep `RAG_ENABLED=false` for ordinary chat. To try it locally on Windows, finish the [library and indexing steps](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-the-library-on-windows) below. Use the same verified local bundle and indexed Qdrant collection. Set `RAG_ENABLED=true` in the ignored service `.env`, then restart Python. Revert the setting and restart to disable it.

**Provider usage.** Set `MISTRAL_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY` and the key for the configured chat provider. Each recognized question can send one query to Mistral for embedding, the vector and permitted IDs to Qdrant, then the question and up to five training passages to the chat model. This can consume credits. Chat metrics cover model generation, excluding embedding cost. Never enter private records.

| Try in the chatbot | Expected result |
| --- | --- |
| Where is the eligibility rule in LOAN-POL-001? | Section 1, Eligibility, page 2. A unique heading lookup skips generation. |
| Which desk handles coverage questions? | Desk B in the current training edition, with a numbered citation. |
| Calculate project work load | The opening of “Calculate projected workload” in LOAD-010, section 5, page 4. |
| Half day correction? | The SLA-009 table on page 5 says to count the day. |
| Can Alex's loans go to Linda under the policy? | Training guidance plus separate current Spring checks. No transfer or proposal. |
| Which rules apply now? | A request for the topic or document. |
| How many loans does Alex have? | The existing Spring lookup. |

The [skill](src/skills/policy-intelligence/SKILL.md) uses literal phrases, document IDs and a small set of named handoff questions. The LangChain executor runs one terminal policy tool. It defaults to [semantic search](#policy-search-strategies) and the v2 answer prompt. It does not pass the answer back to the business model. Policy turns consume any pending approval and stay out of business history. Use a complete question each time. Mixed checks recognize explicit named handoffs and a source returning to work. Other policy answers state that current records were not checked. Use the standalone command with an explicit date for historical research.

**Try v4 locally.** With policy chat configured, set the following in the ignored service `.env` and restart Python. This clears active sessions and pending approvals. Leave the business agent's `PROMPT_VERSION` alone. To restore v2, remove `RAG_ANSWER_VERSION` or set it to `v2` and restart Python.

```dotenv
RAG_ENABLED=true
RAG_ANSWER_VERSION=v4
```

The [v4 prompt](src/prompts/rag/v4/answer.txt) asks for each statement and its source line range. Python copies the cited lines, checks numbers against that excerpt and builds the source card. Ambiguity prompts a request for clarification. Missing support or an invalid citation withholds the answer. For a manual check, ask “Workload for a senior loan officer?” and expand the source. Verify that the answer uses the maximum of 30 active loans in the current training table, distinct from the example count of 24. A valid line range can still refer to the wrong column. See the [offline comparison](../docs/WEEK2_EVALUATION_PLAN.md#w2101-comparison-protocol) for limits.

**Copied passages.** When policy chat is enabled, the agent also checks otherwise unmatched input against active training sections loaded at startup. Restart Python after a library refresh. This fallback accepts distinctive phrases of at least three words and 12–400 normalized characters. It tolerates hyphenation and spacing, including split compounds in headings. A unique section match narrows the search. Current authorized chunks must still match and pass the Qdrant score threshold. The chatbot quotes the source directly without a generation call. This lookup does not calculate an employee's current workload. Use a full policy question for ambiguous phrases.

Both POST formats keep the existing session and request IDs. `/api/v1/process` returns the answer with source locations. `/api/v1/process/structured` also returns `tool_used` set to `search_loan_policies` and, on success, `data.as_of` and `data.citations` with source metadata and quotes. Review the cited text. A valid quote alone cannot guarantee the model interpreted a rule correctly. An unavailable index or insufficient evidence never triggers a write.

### Policy search strategies

**W2.10.5 is available through the chat API.** A request can select one strategy for document lookups, including copied headings and the policy portion of an eligibility check. Spring reads, transfers and approvals follow the existing paths. The optional [chatbot dropdown](#chatbot-search-dropdown) and [retrieval details](#view-retrieval-details) use this same API.

| `search_strategy` | What runs |
| --- | --- |
| `semantic` (default) | One Mistral query embedding and a Qdrant search for up to five passages. |
| `keyword` | Local BM25 on the verified training bundle. No query embedding or Qdrant request. |
| `hybrid` | Up to 20 candidates per method, combined by reciprocal rank fusion. One query embedding and one Qdrant search. |
| `hybrid_reranked` | The hybrid candidate pool scored by a local MiniLM cross-encoder before taking the top five. |

All methods use the same visibility, policy dates and citation checks. The 0.70 similarity floor applies to vector matches before they can contribute to an answer. A passage can qualify independently through a positive keyword match. Ranking alone cannot verify a claim. **All modes can use paid chat calls** for enabled routing, rewriting or generation.

**Windows setup.** With the [verified library](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-the-library-on-windows) in place, edit the ignored service `.env` and restart Python after saving pending work. A restart clears sessions and approvals. The normal environment supports the first three methods.

```dotenv
RAG_ENABLED=true
RAG_SEARCH_STRATEGIES=semantic,keyword,hybrid
```

For the fourth mode, complete the [one-time MiniLM setup](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-reranking-on-windows), append `,hybrid_reranked` to the list and start Python from the service directory using the cached optional packages. Use a free port 8000. The server verifies the local model files on first use.

```powershell
uv --offline run --no-project --python .\.venv\Scripts\python.exe --with onnxruntime==1.23.2 --with tokenizers==0.22.1 python -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

**Try one request.** The same optional field works with `/api/v1/process` and `/api/v1/process/structured`. This synthetic example uses the copied-label path with default routing.

```powershell
$body = @{
    text = 'Half day correction?'
    search_strategy = 'keyword'
    request_id = [guid]::NewGuid().ToString()
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/process/structured' -ContentType 'application/json' -Body $body
```

Expect a citation to SLA-009 in the current training library. Omit the field for semantic search. A retry uses the original ID, text and choice. For a comparison, generate a new ID. An ID reused with a different enabled strategy returns HTTP 409. Unknown or disabled choices return HTTP 422. If the local reranker cannot run, chat reports an error and keeps the selected mode. Restore `RAG_SEARCH_STRATEGIES=semantic` and restart to disable alternatives.

### Optional dynamic tool selection

**W2.10.4 is off by default.** Configure [read-only policy chat](#read-only-policy-chat) first. To isolate routing on Windows, put these switches in the ignored service `.env` and restart Python after saving pending work. Restarting clears sessions and pending approvals. Leave the business prompt and answer version unchanged. Set `RAG_DYNAMIC_ROUTING=false` and restart to restore the default selection path.

```dotenv
RAG_ENABLED=true
RAG_DYNAMIC_ROUTING=true
RAG_QUERY_REWRITE=false
```

Each eligible question can add one paid selection call to the configured chat provider. A successful lookup can also use the usual extraction, embedding and answer calls. Use only synthetic data. The [first Mistral trial](../docs/WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) matched 9/12 selections. The model can ask unnecessary questions or select an irrelevant lookup.

| Try in a new chat | Expected result |
| --- | --- |
| How full may a senior officer's queue get before new files must be declined? | Search policy documents and show verified sources when supported. |
| Is Brian on duty today? | Check availability in Spring. |
| What about Linda? (immediately after Brian) | Look up Linda's availability using a fresh Spring request. |
| How many users? (after Linda, then send it again as a new message) | Each message gets a new routing decision. Expect `get_user_count` and the current Spring total in `data.user_count`. |
| Any files sitting with Alex right now? | Check Alex's current loan count in Spring. |
| Given today's records, is Alex eligible to hand his cases over to Linda? | Explain the training rule and report live checks separately. No proposal or transfer. |

In the browser's Network panel, inspect the structured response for `tool_used`, `status` and `data`. Mixed eligibility uses `search_loan_policies` with separate Spring reads. A clarification has no successful tool data. The examples show intended behavior. The live selection trial stopped before tool execution.

The [router](src/core/read_router.py) receives one question with the [read-only choices](src/prompts/rag/v1/route.txt). For an eligibility check, the service independently identifies the owner and any recipient from the original question. Both roles must agree with the selection. Indirect names, alternatives such as “Brian instead of Linda” and unsupported wording prompt clarification before either policy search or Spring access. To clarify, ask “Can Alex's loans go to Brian under the policy?”

After a successful availability or loan lookup, a short follow-up with another username can reuse that lookup type once. The extractor must confirm the new name. Spring supplies the current answer. A different turn or New Chat clears the previous lookup, while a cached replay leaves it unchanged. The router receives no prior results, policy evidence or approval state. Explicit document IDs, supported named handoffs, copied passages and actionable commands retain their dedicated paths. Confirmation and cancellation remain under application control.

### Optional policy query rewriting

**W2.10.5.1A.** Only the query embedding can use expanded headings. BM25, MiniLM and answer generation use the original question. Hybrid results can still change through the vector ranking. Keyword search skips embeddings and Qdrant even with rewriting enabled, but the rewrite call can still request clarification. See the [offline regression checks](../docs/WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input).

**W2.10.3 is off by default.** With policy chat configured, set `RAG_QUERY_REWRITE=true` in the ignored service `.env` and restart Python. Restarting clears sessions and pending approvals. Remove the setting or set it to `false` and restart to disable it. The setting is independent of `RAG_ANSWER_VERSION`. Live use can add one paid chat call per eligible policy lookup.

The [v2 rewrite prompt](src/prompts/rag/v2/rewrite.txt) keeps detailed questions intact and asks for one heading for a short fragment. In the [live evaluation](../docs/WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) both workload searches ranked the role table lower. Leave rewriting off for ordinary use.

With semantic search, try “Senior loan officer work load?” in a new chat. After routing, the configured model can choose “Employee workload limits” and “Capacity by role” from the eligible policy headings. Python appends these terms only to the embedding input. The answer model receives the user's original question and retrieved evidence. The chatbot can also ask which policy you mean before searching. The model can pick an unhelpful topic or miss an ambiguity.

The feature does not change routing, copied-passage lookups or the separate checks for named transfer participants. It uses only the current policy question and the dated catalog. See the [Windows previews](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#preview-query-rewriting-on-windows) and [evaluation](../docs/WEEK2_EVALUATION_PLAN.md#w2103-query-rewriting-checks).

### Structured policy evidence

In the [12-question Mistral comparison](../docs/WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions), v5 restored missing table headings. Six of ten answerable questions received complete answers. Review the cited policy for omitted conditions. This comparison used saved passages and bypassed chat routing.

**W2.10.2 is opt-in.** With the existing training library and index ready, set `RAG_ENABLED=true` and `RAG_ANSWER_VERSION=v5` in the ignored service `.env` and restart Python. A restart clears sessions and pending approvals. Live questions can consume provider credits. Keep `PROMPT_VERSION` unchanged. Restore `RAG_ANSWER_VERSION=v4` to compare with numbered lines or remove the setting to return to v2.

Try “Workload for a senior loan officer?” and expand **Policy sources**. If the model selects the senior row, its quote should include the heading “Maximum active” and the value “30 loans”. The 24 active files in the example are a separate value. The quote can include intervening rows because the application displays a continuous passage. Numbers in those neighboring rows cannot validate the selected row.

The [evidence preparation code](src/rag/evidence.py) groups paragraphs, list items and recognized table rows before the model call. The [v5 prompt](src/prompts/rag/v5/answer.txt) asks the model to use one block per claim. Unrecognized layouts stay in the original text. There is no separate ingestion step for v5. See [supported formats](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#prepare-structured-evidence) and the [offline comparison](../docs/WEEK2_EVALUATION_PLAN.md#w2102-structured-evidence-checks).

## Preserve policy tables

**W2.10.5.4** uses the existing **Loan assistant** with [policy search](#policy-search-strategies) enabled. It works with retrieval details on or off. Asking a new question can use provider credits. Opening a saved citation stays local.

1. Ask “What is the maximum workload for a senior loan officer?” Expand **Policy sources** and open **LOAD-010**. Section 1 on page 2 highlights **30 loans**. The row above shows the loan officer's 20-loan limit. The last column illustrates free capacity.
2. Select **View original text** to compare the excerpt with the cells. The excerpt starts at the header and stops at the cited row. Ask the same question for an operations lead to see all three rows and the 12-loan limit. These are synthetic training policies.
3. Choose **Hybrid Search** if enabled. Ask “What is the maximum workload for a senior loan officer and what happens if the projected count exceeds the limit?” Check the separate condition in section 2 on page 3. Reload the same tab and reopen the source without resubmitting.

The server checks role, maximum, units and attached conditions in recognized PDF and Markdown workload tables. It withholds a number when it cannot verify the row or its marked note. Rows on different pages are never joined. Other sources, older replies and invalid table data keep the text view. See the [live checks](../docs/WEEK2_EVALUATION_PLAN.md#2026-12-19-policy-tables).

## Validate evidence and clarify ambiguity

**W2.10.5.3** runs in the existing **Loan assistant** when `RAG_ENABLED=true`. Use the [training library and search settings](#view-retrieval-details) below. The default answer prompt remains v2. No new index or feature flag is required. Live searches and answers may use provider credits.

1. Ask “What is the workload limit?” The chatbot asks for the role before searching. Reply “Senior loan officer” immediately in the same chat. A recognized role completes this simple lookup. New Chat or an intervening turn clears the hint.
2. Choose **Hybrid Search**. Ask “What is the maximum workload for a senior loan officer and what happens if the projected count exceeds the limit?” Check the two sources under the answer. In the training library, LOAD-010 section 1 gives the limit and section 2 explains what to do if the count exceeds it. Expand the optional retrieval panel to compare rank, model input and citations.
3. Try “Which transfer rules apply?” or “Which policy applied back then?” Include the scope or date in the full follow-up, for example “What was the chat transfer policy as of 2026-11-30?” Use a date within the library's coverage.
4. Ask “What interest rate does the company offer on a 30-year mortgage?” The training library has no verified rate. The chatbot should explain the gap without presenting a percentage.

**PR #60 checks.** A current count and a policy ceiling answer different questions. “How many active loans does a senior loan officer currently have?” needs a username. Ask the full current-count question with that username to check Spring. A role-only policy follow-up tolerates extra spaces. Rates require a direct statement in the cited text. A fee, a down payment or an APR cannot establish a requested interest rate.

For direct workload limits the validator checks the requested role, maximum field or explicit rule and recognizable conditions in the same document. It rejects conflicting limits and requires evidence for requested qualifiers. A model draft must still pass the source, quotation, quantity and condition checks. Unsupported wording can lead to a refusal. The checks do not prove every paraphrase or search beyond the selected passages. Review the citations for important conditions. Policy advice cannot authorize a transfer. Any requested current checks use separate read-only calls to Spring.

## View retrieval details

**W2.10.5.2 is off by default.** For a trusted local demo, add `RAG_RETRIEVAL_DETAILS_ENABLED=true` to the ignored service `.env` or the Python process environment. It applies independently to any enabled document source. Save pending work before restarting FastAPI. A restart clears server sessions and approvals. Ask a fresh question in the chatbot. Older replies have no measurements to display.

To reproduce the [seven live examples](../docs/WEEK2_EVALUATION_PLAN.md#2026-12-19-live-chatbot-demonstration), first prepare the [training library and optional CPU MiniLM assets](#policy-search-strategies) and [reviewed financial index](#financial-document-chat), including the Mistral and Qdrant credentials. Use these settings together for both libraries.

```dotenv
LLM_PROVIDER=mistral
RAG_ENABLED=true
RAG_SEARCH_STRATEGIES=semantic,keyword,hybrid,hybrid_reranked
RAG_SEARCH_SELECTOR_ENABLED=true
FINANCIAL_CHAT_ENABLED=true
RAG_RETRIEVAL_DETAILS_ENABLED=true
```

1. Choose **Loan assistant** and ask “What is the maximum workload for a senior loan officer?” Compare the four **Search strategy** choices on the synthetic training PDFs. Each submission can incur charges. Only **Hybrid + Reranking** shows the combined rank before MiniLM and the final rank.
2. Choose **CFPB · Regulation X** and ask “Which records must assigned personnel retrieve promptly under section 1024.40(b)(2)?” Try the archived VA manual with a question about a five-day office closure. These sources use semantic search with source-specific context selection. Treat the VA edition as historical.
3. Expand **View retrieval details** under any of these replies. The structured response includes optional `retrieval` data tied to that turn. Opening the panel and restoring the tab reuse it. Replaying a cached request preserves its original timings. Plain-text responses stay unchanged. Replies that skip search have no panel.

**Reading the counts.** Candidates are unique passages in the pool before final selection. Semantic policy search retrieves up to five, keyword up to 20, hybrid combines up to 20 per method and financial search verifies up to 64 within the chosen source. Selected lists up to five. Sent counts passages included in the model request. Cited counts passages supporting the displayed answer. A passage can be left out for space, sent but uncited, or quoted directly without a model call. A refusal can have five selected and zero cited.

If the ranking is incomplete or inconsistent with the reply, the answer stays visible without the panel. The widget checks the policy date and matches cited financial excerpts to the displayed quotes on both receipt and reload. An older saved policy answer without a separate date can lose its panel on reload.

**Timing and scope.** Retrieval starts after scope preparation and any query rewrite. It includes applicable embedding, search, filtering, fusion and reranking. Keyword search uses local BM25 alone for ranking. Server total starts before the session lock and includes answer construction. Browser delivery is excluded. The panel shows the effective date or source edition and an abbreviated revision of the verified corpus.

**Local data.** The panel can expose up to 220 characters per authorized passage, including uncited text. Treat excerpts as reference material. Keep the demo limited to public documents and public training material. The tab retains the details with the reply until cleared. Use **New Chat** to clear the conversation. Keep the feature disabled on shared deployments.

## Chatbot search dropdown

**W2.10.5.1 is off by default.** After following the [Windows setup](#policy-search-strategies), add `RAG_SEARCH_SELECTOR_ENABLED=true` to the ignored Python service `.env`. Keep `RAG_ENABLED=true` and configure two or more strategies. Save pending work before restarting Python, which clears active sessions and approvals. Reload the frontend and open the chatbot.

1. Find **Search strategy** above the input. Select **Keyword Search** and ask “What is the maximum workload for a senior loan officer?” Live questions can consume provider credits.
2. Change to **Hybrid Search**. No message is sent until you submit the question again. Compare the two replies and their sources. In Chrome’s Network panel, check `search_strategy` on each structured request. A retry preserves the original request ID and method.
3. Select **New Chat** to return to **Semantic Search**. Each tab holds its own selection in memory. Reloading also restores the default. The selector has no effect on Spring lookups or transfers.

`GET /api/v1/policy/search-strategies` returns only the configured strategy identifiers and default. It performs no search, model load or credential checks. With either feature flag off it returns an empty list and a null default. If fewer than two choices are available, the list is invalid or the request fails, the widget hides the selector and omits `search_strategy`. Disabling the selector alone leaves the API choices available. The server validates the chosen method on every message.

## Field and paragraph selection

The [v6 prompt](src/prompts/rag/v6/answer.txt) asks the model to choose an ID for each claim. Python builds the citation from the original passage. For example, if a table lists a capacity of 52 and an example of 21 in separate fields, selecting the capacity field cannot justify a numeric claim of 21. Only the selected field and row key supply numbers. Prose uses a complete paragraph or list item. The displayed quote may include the table header and earlier rows for context.

To try v6 with an existing policy setup, set `RAG_ENABLED=true` and `RAG_ANSWER_VERSION=v6` in the ignored service `.env` and restart Python. Restarting clears active chats and pending approvals. Leave `PROMPT_VERSION` and the search configuration unchanged. No reindexing is needed. Remove the answer setting or set it to `v2` to restore the default on the next restart.

For a local preview from the service directory, run the following without `--live`. It checks the template and search scope without generating an answer.

```powershell
.\.venv\Scripts\python.exe -m src.rag.retriever "Operations lead workload limit under LOAD-010?" --prompt-version v6
```

Live chatbot questions can consume credits. Inspect the cited rule alongside the reply. A valid quote and matching digits do not guarantee a correct interpretation of timing, negation or exceptions. The [12-question comparison](../docs/WEEK2_EVALUATION_PLAN.md#fixed-passages-for-v6) found nine complete answers and one misleading explanation. This setting is experimental.

## Standalone policy setup

**Financial chunks.** After saving the four-source review below, run `.\.venv\Scripts\python.exe -B -m src.rag.financial_chunking` to preview. Add `--save` to generate `var/financial/chunks.json`. See [Windows chunking and citation checks](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows). This command runs offline and leaves the training index alone.

**VA and CFPB references.** Follow the [Windows intake guide](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#review-financial-sources-on-windows) to prepare the four [registered sources](knowledge_base/SOURCES.md). Preview with `.\.venv\Scripts\python.exe -B -m src.rag.financial`. Add `--save` to write the isolated `var/financial/review.json` for inspection. Complete review, chunking and indexing before enabling document chat.

New builds request [Mistral Embed v23.12](https://docs.mistral.ai/models/model-cards/mistral-embed-23-12) as `mistral-embed-2312`. Search requests the exact identifier recorded by the selected bundle. Existing aliases remain aliases. Check `source_model` and `target_model` in the preview. Changing the environment cannot establish an old model version. See [legacy model safeguards](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#embedding-version-safeguards).

**Updating an existing index on Windows?** Before replacing any generated files, run `.\.venv\Scripts\python.exe -B -m src.rag.refresh` here. It compares the reviewed library to the saved local build with no network access or index writes. Check `inputs_to_embed`, `estimated_batches`, `full_rebuild_reason` and `staging_points_upper_bound`. Follow the [incremental refresh and recovery guide](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-an-existing-index-on-windows) for changes. The setup commands below build the original unversioned installation.

For Week 2, [refresh the local policy library](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-the-library-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.ingestion` from this directory after setup. [Compare fixed and section-aware chunks](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-chunks-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.chunking`. Preview [Mistral embeddings](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#check-mistral-embeddings-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.embeddings`. The embedding command sends policy text only with `--probe` or `--live`. These commands run independently of chatbot startup and do not enable search.

[Check Qdrant Cloud](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#check-qdrant-cloud-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.qdrant` from this directory. The read-only check uses `QDRANT_URL` and `QDRANT_API_KEY` independently of the chat provider. Add `--create` only to provision the missing `loan_policies` collection.

With a complete local embedding bundle, [preview vector indexing](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#index-policy-vectors-on-windows) using `.\.venv\Scripts\python.exe -m src.rag.indexing`. The preview is read-only. Add `--apply` to insert missing vectors and citation metadata into `loan_policies`. This command does not generate embeddings.

Preview [semantic search](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#search-policy-passages-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.search "Where is the eligibility rule in LOAN-POL-001?"`. Add `--live` to embed one synthetic question using Mistral credits and retrieve up to five passages from Qdrant. Use `--as-of YYYY-MM-DD` for a historical query. Search runs separately from chat.

Preview [standalone cited answers](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#ask-a-policy-question-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.retriever "Where is the eligibility rule in LOAN-POL-001?"`. With `--live`, one search can be followed by one chat request using the configured provider. Use only synthetic training questions. Review the [live results and limitations](../docs/WEEK2_EVALUATION_PLAN.md#cited-answer-checks) before interpreting an abstention.

For [metadata filtering](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#filter-policy-search-on-windows), add `--document-id LOAN-POL-001 --version 2.0 --department "Loan Operations"` to either command. Keep `--as-of` explicit for historical dates. The optional `--infer-filters --live` can make one extra chat call to extract named constraints. Preview the three-case comparison with `.\.venv\Scripts\python.exe -m evaluation.compare_filters`.

Try [hybrid search](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-hybrid-search-on-windows) with `.\.venv\Scripts\python.exe -m src.rag.hybrid_search "Which rules apply under LOAD-010?"`. The default runs local BM25 against the verified corpus. Add `--live` for one Mistral embedding, one Qdrant search and LangChain rank fusion. See the [15-question comparison](../docs/WEEK2_EVALUATION_PLAN.md#hybrid-retrieval-comparison) before choosing a ranking method.

The optional [local reranking benchmark](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-reranking-on-windows) compares fusion, MiniLM and rule selection at three depths. [Replay the paraphrases separately](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#check-rule-selection-and-fresh-wording) to check wording sensitivity. Model files and saved rankings stay under ignored `var`. The experiment leaves application startup unchanged.

Use [document retrieval](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-document-retrieval-on-windows) to compare a three-manual shortlist on the same cached rankings. The `--validation` option selects a separate set of synthetic questions. The chatbot still uses its existing tools.

With `--documents`, [compare passage selection](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#compare-passage-selection-on-windows) on the same candidate passages. Use `--passage-validation` for the W2.7.2 wording set. The extra ranking step runs locally.

Use [the W2.7.3 accuracy check](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#evaluate-retrieval-accuracy-on-windows) with `--documents --accuracy-validation` to compare reviewed references, workload context and manual selection against the previous ranking on fresh wording.

## How one question becomes an answer

1. **The dashboard sends the question.** FastAPI receives `POST /api/v1/process/structured` with the question, session ID and submission ID. [The route](src/api/routes.py) passes the question and the session's recent messages to LangChain.
2. **The model chooses a tool.** A tool is a Python function the model can ask LangChain to run. The model sees the question, relevant skill instructions and permitted tools. For this question, it can request `check_user_ooo` and pass the question as `input_str`.
3. **The tool looks up Alex.** LangChain runs the Python code in [tools.py](src/core/tools.py). The tool asks the model to extract a username as JSON, for example `{"username":"Alex"}`. Python then calls `GET /api/users/username/alex` and reads `oooStatus` from the user record.
4. **The model explains the result.** LangChain sends the tool result back to the model. If the backend returned `oooStatus: true`, the dashboard might show **"Yes, Alex is currently out of office."**

One chat message can therefore make several model requests. In this example, the model chooses the tool, extracts the username, and writes the answer. The backend determines Alex's actual status.

## Follow-up questions and New Chat

Try this conversation in one tab.

| You send | What should happen |
| --- | --- |
| Is ALEX out of office? | The chatbot checks ALEX's current status. |
| How many loans does he have? | It uses the previous exchange to identify ALEX, then looks up the current count. |
| Transfer his loans to LINDA. | If ALEX is out of office, the tool asks you to confirm the names and that all loans will move. |
| No | The proposal is cancelled. No loans move. |

Reply **Yes** as the next message within five minutes to approve a pending transfer. The server uses the saved usernames once and checks current availability and assignments before posting. Any other message discards the proposal. A fully specified command such as `Transfer all loans from ALEX to LINDA` can run immediately. If the reference is unclear, the model is instructed to ask which user you mean.

The widget keeps a random session ID and up to 20 recent messages in the tab's session storage for refreshes. **New Chat** switches IDs, clears the display, and calls `DELETE /api/v1/sessions/{session_id}` to discard the old conversation and any pending transfer. This leaves backend records unchanged.

For API clients, reuse one UUID across requests. Omitting it keeps the request independent.

```json
{"session_id":"4e8e00bc-9555-4304-b0b4-5da0b65c5a13","text":"Is ALEX out of office?"}
```

```json
{"session_id":"4e8e00bc-9555-4304-b0b4-5da0b65c5a13","text":"How many loans does he have?"}
```

[Conversation memory](src/core/memory.py) keeps the last 10 completed exchanges per session in one Python process. The server expires sessions after one idle hour and holds up to 256 sessions. Restarting Python clears model context even if a tab still displays messages. The model receives recent questions and replies on each turn. Use sample data and keep session IDs private.

### Session context

Each UUID has its own in-memory conversation. The server serializes requests for a single UUID while different conversations can run concurrently. Sessionless requests start fresh.

| State | Lifetime | Example |
| --- | --- | --- |
| Transcript | Up to ten complete exchanges, filtered by token budget | Earlier questions and answers |
| Business reference | One validated username within this session | ALEX can still resolve a later “he” after the original exchange is gone. |
| Execution state | Current request only | Original input, candidate names, intermediate tool results and iteration count |
| Pending transfer | Next message only, for less than 300 seconds | Exact source and destination awaiting confirmation |

Only successful turns commit reference changes. A lookup with no loans needs a separate user existence check. An unknown user, multiple resolved people in a turn or a transfer clears the single-user reference. An unrelated count query can leave it intact. Only simple usernames of up to 64 letters, digits, underscores, periods or hyphens are retained as references. The agent still reads current status and ownership from Spring Boot. A saved username is never approval.

For a transfer, use both names explicitly or refer to the verified user with a clear pronoun and name the other person. If the extracted target of a status change or transfer cannot be tied to the current message or that reference, the tool requests clarification. Use explicit names when a reference is ambiguous. New Chat, eviction, expiry and a Python restart discard session context.

### Token-aware history

Before each agent iteration, [context.py](src/core/context.py) estimates the tokens used by rendered messages and tool schemas, including tool arguments and observations. It sends the newest consecutive complete exchanges that fit. An oversized pair also excludes older pairs. Stored history, approval expiry and the tab display stay independent of this selection. Extraction requests have their own budget check.

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `CONTEXT_TOKEN_BUDGET` | 16384 | Local ceiling per model call. Set within the configured model's context window. |
| `OUTPUT_TOKEN_RESERVE` | 2048 | Reserved tokens and model output limit |
| `MESSAGE_TOKEN_RESERVE` | 256 | Margin for provider-specific formatting |

All values must be positive integers and reserves must leave room for input. Restart Python after changing them. The defaults allow 14,080 estimated input tokens. Serialized messages approximate provider formatting, so actual billed usage may differ. If required input alone exceeds the budget, chat returns a plain-text warning without replaying tools. Check any prior changes before retrying.

The first run of `tiktoken` for a known encoding needs access to its public vocabulary download. To prepare offline tests for the default model, run the following once from the Python service folder after setup, using the same Windows account and cache directory as the tests.

```powershell
.\.venv\Scripts\python.exe -c "import tiktoken; tiktoken.encoding_for_model('gpt-5.6-terra')"
```

For another model, substitute its name. Unknown model mappings use the UTF-8 byte length as a conservative estimate. No model call is needed to count tokens.

## Agent skills

The [loader](src/core/skills.py) scans `src/skills/*/SKILL.md` at startup. It reads trusted local YAML metadata and rejects unknown tools, duplicate skill names, invalid metadata, empty instructions and paths outside the skill root. No file path comes from the chat message. The Markdown body is loaded and cached on first use. Restart Python after changing a definition.

| Skill | Example | Eligible tools in addition to `get_user_count` |
| --- | --- | --- |
| [Loan analysis](src/skills/loan-analysis/SKILL.md) | How many loans does Alex have? | `check_user_loans` |
| [OOO management](src/skills/ooo-management/SKILL.md) | Is Linda available? Mark Linda as OOO. Send these as separate messages. | `check_user_ooo`, `set_user_ooo` |
| [Loan reassignment](src/skills/loan-reassignment/SKILL.md) | Transfer his loans to Linda. | `check_user_ooo`, `check_user_loans`, `transfer_loan` |

Selection uses case-insensitive whole phrases in the current message. Higher priority wins, so a transfer mentioning loans selects the reassignment workflow. Equal-priority matches can combine. A short follow-up such as “What about Linda?” can reuse the previous question's topic with write tools removed. If nothing matches, only the user count tool is offered. Rephrase with a specific term like “loans” or “out of office” if needed.

The agent includes a short catalog and only the selected bodies in its token budget. Its parser rejects tool calls outside the chosen set. The tools independently check the original message and strictly validate extracted fields. Use an explicit status command such as `Mark Linda as available`. A missing or contradictory boolean cannot cause a PUT. Selected or partial loan requests cannot create an all-loan approval. Use the [manual API](../loan-user-backend-service/README.md#transfer-behavior) for individual IDs. Unsupported phrasing can require clarification.

### Add a local skill

Create a directory under `src/skills` and add a `SKILL.md` following an existing example. The YAML header between `---` lines requires a lowercase hyphenated `name` matching the directory, a `description`, a three-part `version`, a nonempty `allowed-tools` list and a nonempty `triggers` list. Optional integer `priority` defaults to 0 and can range from 0 to 100. Follow the header with plain Markdown instructions. Only registered Python tools are accepted. No executable hooks are supported.

Add a scenario to [test_skills.py](tests/test_skills.py) and run the [browser suite](../docs/TESTING.md) after editing. New metadata can combine existing capabilities. New operations still require reviewed Python tools and backend checks.

## The five tools

The first three tools only read data. **The last two change records.** The paths below are relative to the Spring Boot service at `http://localhost:8080`.

| Ask the chatbot | LangChain tool | What the Python code does |
| --- | --- | --- |
| How many users are there? | `get_user_count` | Calls `GET /api/users/count` directly. No username extraction is needed. |
| Is ALEX available? | `check_user_ooo` | Calls `GET /api/users/username/{username}` and reads `oooStatus`. |
| How many loans does LINDA have? | `check_user_loans` | Calls `GET /api/loans/username/{username}/has-loans` and reads `loanCount`. |
| Mark BRIAN as out of office. | `set_user_ooo` | Extracts the username and requested status, then sends `PUT /api/users/username/{username}/ooo`. |
| Transfer all loans from ALEX to LINDA. | `transfer_loan` | Checks ALEX's status and loan assignments before sending `POST /api/loans/transfer`. |

### What happens during a transfer

The model extracts the source and destination usernames. Before sending a transfer, Python requires an explicit `true` from `GET /api/users/username/alex/ooo` and checks that ALEX has loans. If either check fails, the tool stops. If both pass, it sends this request body to Spring Boot.

```json
{
  "fromUsername": "alex",
  "toUsername": "linda",
  "requireSourceOoo": true
}
```

The backend checks ALEX's status again before changing ownership. **The chatbot transfers all loans held by the source user** because it omits `loanIds`. To move only selected loans, use the [backend transfer endpoint](../loan-user-backend-service/README.md#transfer-behavior). Use sample data when trying changes and verify both users' assignments afterward.

## How LangChain connects the model and tools

- **Model configuration.** [llm_factory.py](src/core/llm_factory.py) creates one `ChatOpenAI` client for the selected provider. The agent uses it to choose tools and compose answers. Four tools also call `llm.invoke()` to extract fields from the user's words.
- **Tool registration.** Each tool extends `BaseTool` and defines a name, a description, and a `_run` method. In [create_agent()](src/core/agent.py), `convert_to_openai_tool` describes each tool's inputs to the model. `llm.bind` attaches those descriptions, and `AgentExecutor` gets the actual Python tools to run.
- **Instructions and context.** `ChatPromptTemplate` combines the system instructions, the current message, and an `agent_scratchpad`. The `chat_history` placeholder holds earlier questions and replies. The scratchpad holds tool calls and results for the current request only.
- **Execution.** `_parse_reply` distinguishes a tool request from a final answer, including when a tool call arrives in streamed pieces. With `parallel_tool_calls=False`, the agent requests one tool at a time. `format_to_tool_messages` pairs each result with its call so the model can decide what to do next. The executor allows up to three iterations by default. Both write tools return their results directly.
- **Empty replies.** If the model returns no final text, FastAPI uses the latest nonempty tool result without repeating the action. If neither is available, it returns HTTP 502.

## Structured chat responses

Use `POST /api/v1/process/structured` for a JSON reply. The original `POST /api/v1/process` continues to return plain text. Both accept the same input, share conversation state and use the same replay cache. Reuse the original request ID and session when retrying across formats. Sending a second unkeyed request can repeat a change.

With all three local services running, try this read-only PowerShell example.

```powershell
$body = @{
    text = 'How many loans does Alex have?'
    session_id = [guid]::NewGuid().ToString()
    request_id = [guid]::NewGuid().ToString()
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/process/structured' -ContentType 'application/json' -Body $body | ConvertTo-Json
```

With the initial sample data, a successful lookup can return the following. Token counts come from the simulated test provider. Timings are illustrative. Live values will vary.

```json
{
  "message": "User alex has 2 loan(s)",
  "status": "SUCCESS",
  "tool_used": "check_user_loans",
  "data": {"username": "alex", "loan_count": 2},
  "metadata": {
    "model_calls": 3,
    "reported_calls": 3,
    "usage_status": "complete",
    "input_tokens": 47,
    "output_tokens": 13,
    "total_tokens": 60,
    "estimated_cost_usd": 0.00001485,
    "cost_status": "estimated",
    "latency_ms": 1250.0,
    "model_latency_ms": 1050.0,
    "tool_latency_ms": 350.0,
    "tool_calls": 1
  }
}
```

[ChatResponse](src/core/models.py) describes the last tool outcome of the turn. The service uses the tool's own message and validated values, so wording can differ from the model's plain-text answer. No extra model call is required. Counts and availability come from Spring. The transfer endpoint confirms success without returning loan IDs or a count.

| Status | Meaning |
| --- | --- |
| `SUCCESS` | Spring confirmed the lookup or change. Data contains a user count, loan count and username, availability and username, or transfer participants. |
| `PENDING_APPROVAL` | The two usernames describe a proposed transfer. No loans have moved. |
| `MESSAGE` | Conversational text without a verified tool result. Treat the text as untrusted. |
| `NEEDS_INPUT`, `REJECTED`, `CANCELLED` | Clarification is needed, the action was refused or the user cancelled. |
| `ERROR`, `TIMEOUT`, `UNCERTAIN` | The operation failed, timed out or may have completed. Check current records before repeating a change. |

Only `SUCCESS` and `PENDING_APPROVAL` carry data. Check the HTTP status first. Existing HTTP errors, including 409 for conflicting request IDs and 422 for invalid input, retain their error responses.

## Token usage

The [LangChain callback](src/core/token_usage.py) counts each model run once, including streamed decisions, field extraction and follow-up calls. Input tokens cover the whole model input, including context and tool definitions. Output tokens cover generated content, including tool calls. These counts are separate from the local prompt budget.

The structured endpoint returns per-request counts in `metadata`. The text endpoint keeps its original body and sends the same fields as HTTP headers, including `X-AI-Model-Calls`, `X-AI-Reported-Calls`, `X-AI-Usage-Status`, `X-AI-Input-Tokens`, `X-AI-Output-Tokens` and `X-AI-Total-Tokens`. The service logs a numeric summary and usage status without prompts, responses or session identifiers.

| Usage status | Meaning |
| --- | --- |
| `complete` | All model calls reported valid counts. |
| `partial` | Only some calls reported counts. The totals cover those calls only. |
| `unavailable` | No valid usage was returned for the attempted calls. Token fields are null in JSON and omitted in headers. |
| `no_calls` | No model ran. All counts are zero, including on cached replies and direct confirmations. |

To check a replay, run the last PowerShell command above again with the same `$body`. The answer should be unchanged and usage should show `no_calls`. After an interrupted call the summary reflects only reports received before the request ended. These counts are not a billing record.

## Estimated cost per request

The structured endpoint adds `estimated_cost_usd` and `cost_status` to `metadata`. The plain-text endpoint provides `X-AI-Estimated-Cost-Usd` and `X-AI-Cost-Status` headers. A missing estimate is null in JSON and omitted from headers.

For Mistral Small 4, [cached input](https://docs.mistral.ai/inference/pricing) costs $0.015 per million tokens. Only the uncached portion is priced at $0.15 per million. Prior records without a cache breakdown retain their original cost status.

The [rate table](src/config/pricing.py) uses standard text prices in USD per million tokens, reviewed December 12, 2026. Check provider pricing before changing models, especially when an alias moves to a new version. To price a new model, add its exact provider and model ID to the table with verified rates and test cases.

| Model | Input | Output | Pricing reference |
| --- | ---: | ---: | --- |
| `mistral-small-latest` and the listed Small 4 aliases | $0.15 | $0.60 | [Mistral Small 4](https://docs.mistral.ai/models/mistral-small-4-0-26-03) |
| `gpt-5.6-terra` | $2.00 | $12.00 | [OpenAI GPT-5.6 Terra](https://developers.openai.com/api/docs/models/gpt-5.6-terra) |

Each call is priced separately and summed using decimal arithmetic. For the simulated Mistral lookup above, (47 * $0.15 + 13 * $0.60) / 1,000,000 = $0.00001485. Small amounts can appear in scientific notation. For Terra the calculator prices reported cache reads at $0.20 and cache writes at $2.50 per million tokens. Above 272,000 input tokens in one call, input rates double and output rates increase by 50%.

| Cost status | Interpretation |
| --- | --- |
| `estimated` | All calls have usable token reports and supported standard rates. |
| `no_calls` | Zero new model cost. A replay or direct confirmation can skip the model. |
| `incomplete_usage` | At least one model call lacks a valid token report. No partial price is shown. |
| `unpriced_model` | The selected provider and model have no rate entry. |
| `unsupported_usage` | Usage includes unsupported details such as invalid cache counts or nonstandard tier indicators. |

Estimates exclude credits, negotiated pricing, taxes and other provider charges. No additional provider request is made. Compare the result with the provider's usage dashboard for actual charges.

## Metrics summary API

With the updated Python service running, open [the summary](http://127.0.0.1:8000/api/v1/metrics/summary) or use **metrics** in [Swagger UI](http://127.0.0.1:8000/docs). To check Mistral traffic in PowerShell, run

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/metrics/summary?provider=mistral'
```

`GET /api/v1/metrics/summary` reads all retained records. The optional `provider` accepts `mistral` or `openai`. This local endpoint has no authentication. Keep the service on loopback.

- `total_requests` and `average_latency_ms` include cached requests. `replayed_requests` counts those separately. `http_errors` counts HTTP statuses of 400 or higher. Business outcomes returned with HTTP 200 are excluded from that error count.
- `model_calls` and `tool_calls` sum recorded work. `total_tokens` is null when `incomplete_usage_requests` is positive. `estimated_cost_usd` is null when `missing_cost_requests` is positive. For incomplete totals, `reported_tokens` sums the tokens providers reported, including partial reports. `known_cost_usd` sums available per-request estimates. Each subtotal is null if no values were recorded. These measurements cover saved rows only.
- With no records, counts and cost are zero and average latency is null. Reading the summary creates no file or measurement. Unreadable storage returns HTTP 503 without exposing local paths.
- Send a new chat message and refresh the summary to verify the request count increases. A running service started before this change needs a restart.

## Local SQLite metrics

After a chat request reaches either process handler, FastAPI attempts to append one row to `request_metrics` in `var/metrics.sqlite3`. The first write creates the directory, file and table. Set `METRICS_DB_PATH` before startup to change the location. Relative paths resolve from the Python service folder. Python includes SQLite.

After sending a message, run this read-only query from `loan-user-agentic-python-service` in PowerShell. Adjust the file URI if you changed the path.

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; db = sqlite3.connect('file:var/metrics.sqlite3?mode=ro', uri=True); print(db.execute('SELECT recorded_at_utc, provider, outcome, replayed, total_tokens, estimated_cost_usd, latency_ms FROM request_metrics ORDER BY id DESC LIMIT 5').fetchall())"
```

- Each row includes a UTC timestamp, provider, model, prompt version, outcome, HTTP status, final tool name when available, and the same usage, cost and timing fields as structured metadata. Timing excludes persistence. Missing estimates remain SQL `NULL`.
- A cached retry adds a row with `replayed = 1`, zero new model cost and no executed tool. Filter on `replayed = 0` to exclude cached retries. Health checks, session resets and validation failures before the handler produce no row.
- `session_hash` groups requests by a SHA-256 hash of the session UUID bytes. It is null for sessionless requests. The table excludes raw session and request IDs, messages, tool arguments, business data, credentials and exception text.
- **New Chat** and restarts retain measurements. There is no automatic deletion. Keep this linkable local file private. Chat memory and pending approvals remain in memory.
- The handler waits up to 500 ms for storage. A worker can finish later. A failed write can leave a gap, and the service logs a warning without repeating the chat operation. Treat this as operational reporting, not an audit log.
- Browser tests use `e2e/test-results/metrics.sqlite3` under the repository root. Python persistence tests use temporary files.

## Request timing

The structured API reports elapsed milliseconds in `metadata`. The plain-text API exposes the same measurements in response headers. The tracker uses a monotonic clock and records the current request independently of cached answers.

| Metadata field | Response header | What it measures |
| --- | --- | --- |
| `latency_ms` | `X-AI-Latency-Ms` | Server time from entry into chat processing until an answer or failure, including any wait for the session lock. Excludes browser, network transit to the chat service and HTTP response serialization. |
| `model_latency_ms` | `X-AI-Model-Latency-Ms` | Sum of model calls, including streamed decisions, extraction and failed attempts, even if token usage is missing. |
| `tool_latency_ms` | `X-AI-Tool-Latency-Ms` | Sum of tool execution times including extraction, Spring calls and read retries. Direct transfer confirmations also count. |
| `tool_calls` | `X-AI-Tool-Calls` | Number of tool invocations, including a direct confirmation. A tool can perform multiple HTTP requests. |

**Use `latency_ms` for the total.** A model call inside a tool contributes to both component timings. Adding them would count extraction twice. Work still running at timeout is measured only up to the request snapshot. An identical cached replay measures its own lookup time with zero model and tool work.

For a manual check, run the [PowerShell example](#structured-chat-responses) twice with the same request body. Compare the timing fields. For a browser check, inspect `metadata` in the `structured` response under Network.

## Duplicate requests

A client may send a UUID `request_id` with `POST /api/v1/process`. Reuse the same ID, session and text only to recover that submission. The widget offers **Retry last message** after a missing reply. Retry does not run automatically. The button expires after one hour and disappears on reload, New Chat or a new submission.

- [The route](src/api/routes.py) checks the ID under the conversation lock before consuming an approval. Replays return the original reply without appending to history, refreshing an approval or re-running the agent. Different text with a cached ID returns HTTP 409. Leading and trailing whitespace are ignored.
- [Conversation memory](src/core/memory.py) keeps up to 128 replies per conversation for up to one hour. Session eviction, reset or Python restart can remove them earlier. A sessionless ID has an isolated entry and shares no context with other messages. Clients omitting the ID retain independent submissions.
- Within a turn, both write tools share one guard. Repeated identical tool calls reuse the answer, including an uncertain outcome. A different write in the same turn is refused.
- For keyed requests, the service derives a stable Spring operation key from the session and submission. A confirmed transfer uses the proposal's key. A replay after Python loses its cache can re-run lookups or need a new confirmation. [Spring receipts](../loan-user-backend-service/README.md#duplicate-write-protection) protect the actual keyed mutation while retained. Always check current records if a change was uncertain.

## Timeouts and retries

One deadline covers waiting for the session, model decisions, field extraction, Spring requests and direct transfer confirmations. The [Spring client](src/core/backend_client.py) checks the time before each request. Set these optional values in the service's local `.env` and restart Python. Durations must be finite and positive. Counts must be positive integers.

| Setting | Default | Purpose |
| --- | --- | --- |
| `TURN_TIMEOUT_SECONDS` | 60 | Total time for one chat request |
| `MODEL_TIMEOUT_SECONDS` | 30 | SDK timeout for model calls, including extraction |
| `BACKEND_CONNECT_SECONDS` | 3 | Spring connection timeout |
| `BACKEND_READ_SECONDS` | 10 | Spring socket read timeout |
| `BACKEND_READ_ATTEMPTS` | 3 | Maximum GET attempts including the first |
| `AGENT_MAX_ITERATIONS` | 3 | Maximum agent iterations, including parser corrections |

Only Spring GET timeouts and HTTP 429, 500, 502, 503 or 504 can trigger retries. The delay starts at 100 ms and doubles up to one second, within the remaining turn time. Model SDK retries are disabled. The service never automatically repeats a turn, status update or transfer.

A timeout can stop the chat from waiting while an already submitted operation finishes. **Check the dashboard before repeating an uncertain change.** A separate submission can still change data again. The service rejects malformed counts or status values and only reports a successful status change when Spring confirms the requested value.

## Prompt versions

The agent and tools use one prompt version per Python process. [settings.py](src/config/settings.py) defaults `PROMPT_VERSION` to `v1` for both providers. The [loader](src/core/prompt_loader.py) reads five UTF-8 files at startup and caches the validated templates by version. A missing file, invalid version or malformed placeholder prevents startup. Prompt logs identify the version and template names. Keep private information out of these tracked files.

| File | Purpose | Required field |
| --- | --- | --- |
| [system.txt](src/prompts/v1/system.txt) | Agent instructions and transfer rules | `{reference}` |
| [transfer.txt](src/prompts/v1/transfer.txt) | Source and destination usernames | `{input_str}` |
| [check_ooo.txt](src/prompts/v1/check_ooo.txt) | Username for an availability check | `{input_str}` |
| [check_loans.txt](src/prompts/v1/check_loans.txt) | Username for a loan count | `{input_str}` |
| [set_ooo.txt](src/prompts/v1/set_ooo.txt) | Username and requested availability | `{input_str}` |

For a new version, copy the entire `src/prompts/v1` directory to the next version, such as `src/prompts/v2`. Keep the existing version for rollback. Include the required field exactly once per file. Escape literal braces in JSON examples as `{{"username": "user1"}}`. User input is inserted once. LangChain still supplies the human message, history and scratchpad in Python.

After creating the new directory, set `$env:PROMPT_VERSION = 'v2'` in PowerShell and restart the chatbot from that shell. Run the [Python checks](../AGENTS.md#windows-verification) and [browser suite](../docs/TESTING.md). To roll back, set `$env:PROMPT_VERSION = 'v1'` and restart. Only `v1` ships today. The rollback test creates its own temporary `v2`. A Python restart clears active sessions and pending transfers.

## Set up locally

Start the backend on port 8080. Install uv, then run these first-time setup commands in PowerShell from the folder containing [requirements.txt](requirements.txt).

```powershell
uv venv --python 3.11
uv pip install -r requirements.txt
```

### Optional local settings

From this service directory, copy [.env.example](.env.example) once in PowerShell. The command leaves an existing `.env` untouched.

```powershell
if (-not (Test-Path -LiteralPath .\.env)) {
    Copy-Item -LiteralPath .\.env.example -Destination .\.env
}
```

Edit only `.env`. Set `LLM_PROVIDER` and the matching key for chat, or use the launcher's hidden prompt. Live embeddings use `MISTRAL_API_KEY` even when chat uses OpenAI. Fill in `QDRANT_URL` and `QDRANT_API_KEY` only for the [Qdrant Cloud commands](../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#check-qdrant-cloud-on-windows). Offline unit tests and default browser tests need no credentials.

### Choose a provider

From the repository root, run `.\Start-Chatbot.cmd --provider mistral` or `.\Start-Chatbot.cmd --provider openai`. Stop an existing chatbot first. Enter the selected key at the hidden prompt. No key for the other provider is required. To make Mistral the default for double-click startup, set `LLM_PROVIDER=mistral` in the private `.env` beside `requirements.txt`. The launcher flag takes precedence over the process environment, then the local file.

| `LLM_PROVIDER` | Key variable | Model override | Default model |
| --- | --- | --- | --- |
| `openai` (default) | `OPENAI_API_KEY` | `OPENAI_MODEL` | `gpt-5.6-terra` |
| `mistral` | `MISTRAL_API_KEY` | `MISTRAL_MODEL` | `mistral-small-latest` |

For direct Uvicorn startup set the selected key in the environment or ignored service `.env` before starting. Use a model with streaming, tool calling and JSON output. The service never automatically switches providers. Only use synthetic loan records when testing. The selected provider receives the prompt, recent history and relevant tool results.

Mistral uses the [OpenAI-compatible chat endpoint](https://docs.mistral.ai/resources/migration-guides) and a conservative UTF-8 byte estimate for prompt budgeting. This can trim history earlier than a model-specific tokenizer. Mistral requires no OpenAI vocabulary download. The backend URL is `http://localhost:8080`.

## Start and verify

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window, check [service health](http://127.0.0.1:8000/health).

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health"
```

A healthy response confirms FastAPI is running. To check the selected provider and backend together, send a read-only question. This makes model requests and may incur usage charges.

```powershell
$body = @{ text = 'How many users are in the system?' } | ConvertTo-Json
Invoke-RestMethod "$base/api/v1/process" -Method Post -ContentType 'application/json' -Body $body
```

Expect a plain-text answer reporting four users on a fresh backend. [Interactive API docs](http://127.0.0.1:8000/docs) show the JSON input schema.

## Troubleshooting

- If startup fails, check the virtual environment and key configuration. Restart the service after changing `.env`.
- If health passes but messages fail, check [the backend user count](http://localhost:8080/api/users/count) and model access. [routes.py](src/api/routes.py) handles requests, [agent.py](src/core/agent.py) selects tools, and [tools.py](src/core/tools.py) calls the backend.
- Keep `.env` and `loan_service_debug.log` private. Debug logs can contain message text and user details.
