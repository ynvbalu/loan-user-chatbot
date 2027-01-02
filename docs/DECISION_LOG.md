# Decision log

Status as of 2027-01-01. **Adopted** describes current practice or an agreed direction. **Proposed** needs a decision. **Deferred** has a reason to revisit it later. **Superseded** points to a newer decision. Implementation and test evidence belong in [progress](IMPLEMENTATION_PROGRESS.md).

## D96 · Bind confirmation to the current pause

**Adopted · 2027-01-01.** A failed resume can leave the same brief eligible for a fresh checkpoint. Its evidence fingerprint alone cannot distinguish two attempts. Give each new pause a separate ID, keep it stable on reopen and require it on confirmation. Keep the LangGraph thread and interrupt IDs internal. Recheck findings after a service error and preserve critical warnings.

## D95 · Pause one verified brief for a human

**Adopted · 2027-01-01.** Keep the brief read-only until the reviewer opens the decision form. Run a separate LangGraph interrupt so resuming never repeats a paid specialist call. Bind the in-memory checkpoint to the current extraction and evidence. Confirm through the existing decision endpoint after rechecking the sources. A changed version requires a fresh pause. Store the resulting decision once and discard the checkpoint. A restart still ends the review.

## D94 · Keep a way to complete a review

**Adopted · 2026-12-30.** Only offer corrections that the current review can accept. Respect the ten-report limit and keep the final decision available for acceptance or escalation. On reopening, compare the complete saved choice and timestamp with the response. A retry may change the replay and transfer indicators without changing what the reviewer confirmed.

## D93 · Bind the human decision to the reviewed evidence

**Adopted · 2026-12-29.** The reviewer confirms an action on one version of the brief. The server rechecks the evidence because a rule can change even when the document counters stay the same. Retain the request ID and receipt in the existing session so a lost response can be recovered safely. Limit corrections to the requested evidence. Leave durable checkpoints and authenticated reviewer identity for later work. Acceptance closes only the review and escalation requires a person to follow up.

## D92 · Assemble the brief from checked findings

**Adopted · 2026-12-28.** The three specialists already supply the facts, policy choices and exception checks. A local read checks them together and derives the next human action. This avoids a fourth model request and keeps the calendar reproducible. A critical event takes priority even when a receipt is missing. An unverified rule cannot supply a date or role. Reviewers must reopen the draft after editing evidence.

## D91 · Keep the amount tied to the confirmed currency

**Adopted · 2026-12-28.** When several citations support one number, prefer the matching currency citation and check the page again in the browser. The service keeps the original unit private to the extraction. A confirmed non-USD choice still requires manual review. If the authority table is unreadable, preserve the separately verified flag assessment and withhold the role on both submission and recovery.

## D90 · Compare two minimum review roles

**Adopted · 2026-12-28.** Use the full cited USD amount and the latest reconciled tier. Select the more senior role under the reviewed AUTH-007 edition for the report date. Comparing exact amounts locally keeps boundary cases reproducible and avoids sending the file out again. A new matrix requires review of its limits, wording and client checks. Withhold an unsupported role independently of the calendar and critical alert. No employee selection, assignment or credit decision follows.

## D89 · Preserve critical warnings during recovery

**Adopted · 2026-12-28.** Return whether the latest validated report contains a positive critical entry when verifying a saved intake. Keep that warning separate from a tier, which requires the full policy and flag check. A reviewer can see the warning after recalculating holds or rejecting a replacement. Recheck the original page count to detect a missing final page, even when the remaining totals still agree.

## D88 · Separate critical attention from a verified flag tier

**Adopted · 2026-12-28.** Reconcile a [dated training report](W3.4.3_DEMO.md) locally against the reviewed RISK-008 clauses. Group matching IDs, preserve source pages and exclude only documented earlier closures. A critical entry requires immediate human attention. A tier also requires a consistent count, critical status and evidence for each item. Keep the supported calendar and superseded assessments available in the same session. A reviewer confirms the replacement record. This step cannot assign a role or notify anyone.

## D87 · Recheck a saved date after an upload fails

**Adopted · 2026-12-28.** A register can fail PDF validation before the application checks the current policy. After a file rejection, the browser reads the saved review once and displays the date only after checking the response. The read sends no PDF, requests no model work and preserves pending transfers. The browser also rejects a verification older than the last confirmed register for the same intake. Recovery checks the saved register against the selected application reference and requires consecutive source pages.

## D86 · Recalculate from a complete register

**Adopted · 2026-12-28.** Keep the [hold register](W3.4.2_DEMO.md) separate from model input. A file reference and page sequence connect it to the review. Each complete replacement gets its own version, so a late upload cannot overwrite a correction. Keep the evidence for each entry and exclude a qualifying weekday once, even when two pages report it. Recount from the original last receipt using its verified policy edition. This also handles holds on days reached by an extension.

The local service and browser check the dates independently. This design supports a fixed training format and same-session recovery. A person still checks the source, approval and completeness. Durable review history remains open.

## D85 · Recheck policy before saving an exception review

**Adopted · 2026-12-23.** Read current sources before reserving the paid call and again before saving its result. The second local read adds latency but prevents a changed rule from producing a stale date. Keep the attempt reserved on failure. Report whether a review is saved or unavailable during local verification. Recovery still checks the evidence before showing a draft.

## D84 · Verify exception recommendations before displaying a draft

**Adopted · 2026-12-23.** A separate [LangGraph specialist](../loan-user-agentic-python-service/src/review/exceptions.py) reconciles required and reported document names using two applicable training instructions. A person explicitly requests this call. Local code checks the recommendation, binds the citations to the saved intake revision and calculates a weekday baseline. No complete file means no date. An unsupported answer yields manual review. A changed source prevents both selection and recovery.

This preserves evidence pages and keeps the model away from amounts, dates and lending decisions. The original selection remains in temporary session memory. The review assumes no holds until documented hold evidence is supported. See the [worked example](W3.4.1_DEMO.md).

## D83 · Preserve source rows when detecting conflicts

**Adopted · 2026-12-23.** The [policy parser](../loan-user-agentic-python-service/src/review/policy_models.py) compares product names without differences in spacing or case. Citations and model options keep the exact source text. The [browser](../loan-user-frontend/src/services/policy.ts) distinguishes a missing historical product from an ambiguous table. Repeated headings across PDF pages stop selection or invalidate a fresh check. This keeps competing targets out of paid selection while preserving the original receipt for recovery.

## D82 · Compare targets after checking coverage

**Adopted · 2026-12-23.** The [retriever](../loan-user-agentic-python-service/src/review/policy_retrieval.py) uses the last required receipt to select one timing edition. It checks earlier rows for the same product and complete-file trigger locally. Only applicable clauses enter model selection. Different historical targets remain available for inspection and verification, outside the selected rules. A reviewer can now tell why an older target was excluded.

Overlapping editions or duplicate required sections or product rows stop selection before a policy call. The chatbot asks the policy owner for a correction. No ranking score or model vote can resolve this ambiguity. Both services must agree on the reviewed sources before showing findings. See the [two live examples](W3.3.5_DEMO.md).

## D81 · Require an unambiguous policy request

**Adopted · 2026-12-23.** The [policy endpoints](../loan-user-agentic-python-service/src/api/application.py) check that each review identifier occurs once. Selection takes its revision from the request body. Recovery and verification require one positive decimal integer in the query. Repeated identifiers or competing query revisions return HTTP 422 before a session read, transfer change or model request. Existing single-revision requests work unchanged.

## D80 · Verify saved findings against fresh sources

**Adopted · 2026-12-23.** A reviewer can recover the original selection after a lost response or explicitly request a fresh check. [Verification](../loan-user-agentic-python-service/src/review/policy.py) checks the saved finding against the current intake revision and rereads the training policies. It preserves the original selection and any pending transfer. Only a successful verification response carries the verified flag. The [browser](../loan-user-frontend/src/services/policy.ts) compares entire quotes with a reviewed copy to catch a coordinated change to a quote and its conclusion. This requires rebuilding the browser when an edition changes. If verification fails, hide the finding until a successful check. A reviewer still has to inspect the actual attachments. See the [two examples](W3.3.4_DEMO.md).

## D79 · Require evidence for each policy condition

**Adopted · 2026-12-23.** Keep one consented policy call. Give Mistral [references to whole rows and sentences](../loan-user-agentic-python-service/src/review/policy_models.py) from the selected editions. Require three checklist references. Include seven more for timing only when every required item has a supported receipt. Python resolves the selections to source text, verifies the product and conditions, then returns the supported rules. The [frontend](../loan-user-frontend/src/services/policy.ts) checks them again against the quoted clauses. This prevents a plausible number from hiding a wrong row or missing prerequisite. The checks assume the reviewed training wording and table layout. Changes require review in both services. See the [live comparison](W3.3.3_DEMO.md).

## D78 · Verify policy dates against independent sources

**Adopted · 2026-12-23.** Protect the application date with the same source-line status check as document receipts. The [policy graph](../loan-user-agentic-python-service/src/review/policy.py) reads the training library once per request through LangGraph runtime context. Check the returned product, dates, pages, receipts, editions and clauses against the selected evidence and that snapshot before saving. The [browser](../loan-user-frontend/src/services/policy.ts) verifies edition metadata and section references against a public subset of the build-time manifest. Changes to reviewed policies require rebuilding the UI. A mismatched reply can only trigger read-only recovery.

## D77 · Select editions using the dates they govern

**Adopted · 2026-12-23.** Extend D75 with [dated retrieval](../loan-user-agentic-python-service/src/review/policy_retrieval.py). For this exercise the application date selects the checklist. The timing standard fixes the target on the date of the final required receipt. Retrieve a unique edition for each date. A local table check determines which receipts affect timing before the specialist request. Mistral independently selects the requirements, desk and supported target. A disagreement stops the check. This keeps application dates local during policy selection. New table layouts still require review.

## D76 · Keep policy results tied to their evidence and workflow

**Adopted · 2026-12-23.** Check the source line for each receipt quote, including repeated matches on the cited page. Reject ambiguous statuses. Give the live policy workflow its own allowed transitions so sample retries and drafts cannot run there. Verify the ordered requirements, owner and conditional timing against the cited clauses before saving or showing a checklist. Keep a verified result in the open panel across an unchanged intake check or canceled edit. A saved edit requires a fresh check. The status check covers known wording on the same line and cannot authenticate an attachment.

## D75 · Verify the policy selection before comparing receipts

**Adopted · 2026-12-22.** Run a separate LangGraph policy assignment on a ready intake revision. Retrieve the known checklist and timing sections by exact edition and verify the original library bytes. Ask Mistral to identify the matching requirements. Reconstruct the rows and compare named receipts locally. This limits what the second call receives and prevents a plausible neighboring target from passing. New layouts require review before use. A missing item withholds timing. A new answer invalidates the saved result.

## D74 · Preserve units in intake evidence

**Adopted · 2026-12-22.** Verify adjacent currency and rate qualifiers against the page and the exact quoted span before normalizing values. Keep a qualifier already inside the quote. Flag an incomplete citation for that field without discarding unrelated evidence. A reviewer entry cannot turn this gap into a citation.

## D73 · Check evidence on every intake revision

**Adopted · 2026-12-22.** Derive the intake check from the verified extraction and revision-bound answers on each read or save. An explicit choice can resolve a cited conflict. A typed value or an unresolved page check still needs evidence. Show readiness only for the fields represented in this extraction. Reuse the session receipt to avoid a second model call, duplicate storage and stale completion flags.

## D72 · Validate related answers together

**Adopted · 2026-12-22.** Keep an explicit currency with its amount in the local evidence. Reject a contradictory currency in either edit order. A successful save may update only the chosen field. A stale or inconsistent reply requires a fresh read of the same receipt.

## D71 · Keep clarification separate from extracted evidence

**Adopted · 2026-12-22.** Use the existing in-memory extraction receipt for revision-checked reviewer answers. A conflict needs an explicit selection from the original evidence. A missing or uncertain value needs a validated reviewer entry. Keep both kinds visible separately from the original extraction. Reuse the saved result without another model call. Durable resume and policy checks remain later milestones.

## D70 · Check complete values before saving extraction results

**Adopted · 2026-12-22.** Check value boundaries in the cited page, including when the quote itself is short. Save fields only after verifying a single observed model call and a consistent supervisor decision. Limit browser application requests to local origins. Report text and prompt limits before provider contact so the user can shorten the training file.

## D69 · Extract cited facts from fictional page text

**Adopted · 2026-12-22.** A heading dictionary already decided what each label meant. Replace D68 with one structured Mistral call using all bounded, numbered training pages and no tools. Require fresh page-text consent. Reject a label-only client. Verify literal evidence, normalize values locally and show conflicts. Meaning and completeness still require a reviewer. Never use real applicant records in this training workflow.

## D68 · Classify labels and bind values locally

**Superseded by D69 · 2026-12-22.** The first design classified recognized labels and bound their values locally. It could not interpret prose or unfamiliar layouts. The bounded session receipt cache remains.

## D67 · Recover a completed PDF check without resubmitting the file

**Adopted · 2026-12-22.** A second submission could consume a newer transfer proposal. Use the original session and request headers to read only a completed PDF receipt. A miss requires a new confirmation. Restrict picker discovery to loopback and retain the upload slot while a cancelled parser exits. See the [recovery contract](../loan-user-agentic-python-service/README.md#application-pdf-check).

## D66 · Validate training PDFs locally

**Adopted · 2026-12-22.** The [application check](WEEK3_IMPLEMENTATION_PLAN.md#w321--application-document-upload-and-validation) streams one raw PDF after explicit training confirmation. This avoids multipart disk spooling and keeps the filename in the browser. Use the existing pypdf dependency in a time-limited child process with no service keys. Limit local training uploads to 5 MiB and 20 readable pages. Fail early on scans or protected files. Keep a session receipt for deduplication and discard the document. The next step cannot retrieve raw files from this cache.

## D65 · Validate each specialist handoff

**PR #66 review · 2026-12-22.** Reject contradictory retrieval metadata before model assessment. Check for repeated chunk IDs and repeated extracts at the same location independently. Hide optional retrieval details if they disagree with the validated result, preserving a valid clarification. A worker can stop without calling the search tool. Show that outcome as a manual stop.

**Adopted · 2026-12-22.** Keep [working state](WEEK3_IMPLEMENTATION_PLAN.md#w315--shared-state-and-specialist-validation) private to one run. A specialist with access to a mutable case could change evidence or routing decisions. Give each specialist a frozen Pydantic input and validate its result against the assigned case, revision, step and attempt. Resolve selected positions against the original evidence on the server. Invalid data stops the review. A valid abstention asks for clarification. Only the compact checks accompany the result on replay. Saving a case for later work remains part of W3.5.

## D64 · Let the supervisor authorize each step

**PR #65 review · 2026-12-21.** Validate every candidate before assessment. Even a passage that is never cited could influence selection or be sent to the provider. Stop for manual inspection if any candidate fails and keep the invalid ranking out of diagnostics. Check call counts against the reported route in the widget. Keep the original receipt and its replay usage separate.

**Adopted · 2026-12-21.** Both [review graphs](WEEK3_IMPLEMENTATION_PLAN.md#w314--supervisor-transitions) return worker observations to a deterministic supervisor. Mistral selects passages. Only the server can authorize a citation after checking the source and selection. This avoids an additional routing call and makes the path reproducible from the same observations. A sample lookup may retry once. A paid search requires a new start. Store only step names and reason codes in the decision trace so a replay can explain the original result without additional provider work.

## D63 · Use live evidence for public document reviews

**PR #64 review · 2026-12-21.** Recover interrupted requests with `replay_only`. An ID can outlive the in-memory result, so sending the original start request again could repeat a paid lookup. Recovery now requires a retained result and never consumes a newer transfer confirmation. Starting again remains an explicit user choice.

**Adopted · 2026-12-21.** Extend [D62](#d62--require-an-explicit-review-action) with a separate read-only graph for the existing public library. Only **Start live review** submits one question and source. Reuse the verified Week 2 shortlist, Mistral evidence selection and citation validation. This keeps the public documents out of the business agent and prevents sample data from filling gaps in real evidence. The trade-off is billable usage. Show the model call count and replay status, reserve the ID before retrieval and require a fresh action to start another paid review.

## D62 · Require an explicit review action

**Adopted · 2026-12-21.** [W3.1.3](WEEK3_IMPLEMENTATION_PLAN.md#w313--explicit-workflow-routing) starts the scripted graph through a separate endpoint. Only **Start review** sends a chosen sample. The user can inspect options without losing a draft or consuming a transfer confirmation. A typed request can offer directions. Neither a model decision nor a document search can start the graph.

An accepted start consumes the session's pending confirmation before the graph runs. A separate, bounded receipt cache protects later proposals from duplicate submissions without evicting business replies. This requires a session and request ID and provides replay protection only while the receipt is retained. Saved cases and human approval remain future work.

## D61 · Keep the first graph local and scripted

**Adopted · 2026-12-21.** [W3.1.2](WEEK3_IMPLEMENTATION_PLAN.md#w312--langgraph-foundation) implements the foundation of D60. Compile one graph per enabled FastAPI app, pass only a named example to each run and leave the chat routes untouched. This lets us test conditional execution, isolation and termination before exposing review inputs. The command-line demonstration uses the same factory and needs no credentials. The wider design remains proposed.

## D60 · Add a separate review workflow to the existing chatbot

**Proposed · 2026-12-21.** A processor needs to resume a partially documented file and explain a changing deadline. Use an opt-in LangGraph supervisor and three specialists in the existing FastAPI service. Preserve Week 1 business tools and Week 2 search. Keep rule calculations in Python, require a human to accept the brief and exclude business writes. A separate app duplicates the widget. A simple checklist costs less but leaves staff to reconstruct the case after a correction.

The [plan](WEEK3_IMPLEMENTATION_PLAN.md) adds checkpoint retention, dependency and failure-recovery work. Compare staff time and error rates in the [pilot](WEEK3_EVALUATION_PLAN.md#business-pilot) before expanding. [D33](#d33--plan-a-read-only-coverage-recommendation) remains a distinct follow-up. This planning decision authorizes no implementation or deployment.

## D59 · Show the issuing agency with the document

2026-12-20 · Adopted in PR #61. Group financial sources by agency. Keep abbreviated document labels in the compact picker and use full names in its accessible labels, selected description, reply headings and retrieval details. Derive the heading from the validated source and edition on reload. Existing request identifiers and saved source values remain compatible.

## D58 · Keep the cited row with its column headings

2026-12-19 · Adopted for W2.10.5.4. Build the table from verified source cells. Keep the continuous quotation from the header through the selected row so another reader can check the alignment. Only the requested role's maximum supplies the limit. Require a consistent unit and bind marked conditions to their own table. Cite those conditions separately. Preserve the original quote for older clients and when a saved table fails validation. Keep the fixed-window baseline stable and avoid reconstructing missing cells across pages.

## D57 · Check what each quoted value measures

2026-12-19 · Adopted in PR #60. A matching number in a relevant passage is insufficient when several facts share a number. Require an explicit maximum field or rule for a workload ceiling. A quoted rate must identify the relevant rate type, product and term within the selected evidence. Check the actual selection before expanding a citation for display. The stricter rules can withhold unfamiliar phrasing, so keep positive controls next to each refusal test.

## D56 · Validate the governing rule before presenting a workload limit

2026-12-19 · Adopted. For a direct question about one role, inspect the scoped passages for a maximum field or an explicit rule. Keep the original passage labels, exclude worked examples and require space for each recognized qualifying condition. Decline on conflicting values, an unsupported draft or incomplete evidence. Render the checked limit and quote the conditions from the local sources. This keeps the existing call budget and makes the distinction between ranking and citation visible.

Ask for a missing decision input before searching when possible. A simple workload clarification keeps a single flag for one turn in that session. Only an explicit supported role can complete that question. No extracted text, proposed action or approval carries over from the policy answer. The checks are deliberately limited to known forms and can miss novel wording.

## D55 · Keep retrieval details with the original reply

2026-12-19 · Adopted. A second search could return different evidence and incur new charges. Record the scoped ranking, actual model inputs and accepted citations during the original turn. Bind a bounded, validated summary to the structured reply and reuse it on replay. Keep this opt-in because even uncited excerpts are visible in the tab. Preserve the plain-text contract and omit the panel on replies without a search.

## D54 · Verify each financial evidence group after filtering

2026-12-19 · Adopted. A filter that removes an incidental list item can remove the only evidence for a separate requested fact. Retain the model's group boundaries through validation. Decline if filtering leaves any fact without its evidence, including when only the shared lead-in remains. Start new live evaluations in a separate folder so old decisions cannot be mixed with the revised checks.

## D53 · Constrain the financial selection response

2026-12-19 · Adopted in the shared financial chat and evaluation selector. Require a nonempty list of evidence groups, including an explicit empty group for missing facts. Enforce valid label choices at generation and revalidate locally. Keep the failure veto, existing citation checks and the five-passage budget. No extra requests on invalid replies.

When a manual describes several stages, background can introduce unrelated citations. Limit selectable labels to a unique assignment match or linked procedure, keeping the other passages visible for context. Preserve all choices on ambiguous matches and verify the selected evidence against the question. The same controls apply across configurations.

## D52 · Preserve requested context within the shortlist

2026-12-19 · Adopted. Respect explicit regulatory paragraphs and recover related numbered instructions only inside the verified source, edition, section and page. Require supporting text for a definition reference or fallback. Keep existing scoring spans, model settings and chunk boundaries for a paired live comparison.

## D51 · Evaluate ranking before selection

2026-12-19 · Adopted for evaluation. Rebuild two local cosine indexes from the same verified text. Use Mistral sentence vectors for semantic cuts and the pinned MiniLM scorer on the full eligible pool. Hold the evidence prompt and safeguards constant. This isolates ranking changes from earlier post-selection pruning. Local timings exclude Qdrant and the browser.

## D50 · Search public financial references in chat

2026-12-19 · Adopted for local use. Enable document search separately from training policies. Bind the selected authority to the request ID, bypass the agent and consume pending approvals. Share the evaluator's evidence check without loading its examples or scoring keys. Return passages from the reviewed editions with their locations. Keep the optional MiniLM comparison in evaluation. Preserve document mode across reloads. A timed-out lookup can still incur a charge, so bind its outcome to the accepted request ID while the conversation cache survives.

## D49 · Share the browser suite across Mac and Windows

2026-12-19 · Adopted. The Windows keyboard sequence left the dropdown unchanged on macOS. Use native type-ahead in Chrome on Mac and keep the existing Windows keys. Select the service virtual environment and Maven command by platform. Both paths use the same assertions, synthetic data and isolated ports. The Windows startup scripts remain Windows-only.

## D48 · Isolate historical benchmarks

2026-12-19 · Adopted. Keep the original policy experiment logic available for inspection. Block imports and in-place execution before the scripts change settings or write reports. Ignore local experiment data in the archive. This preserves the historical comparison without adding another supported evaluator.

## D47 · Require contact values under the requested recipient

2026-12-19 · Adopted for standalone evaluation.

Two forced selections exposed false support even though the classifier could abstain on its own. Extend [D45](#d45--check-financial-evidence-before-and-after-local-review) to plural requests and require a local link between a named recipient and each requested contact type in selected text. Repeat the check after pruning. This can reject valid paraphrases. Keep the probes separate from live comparison scores.

**PR #53 review.** Check each named recipient within the relevant clause. An unresolved request must abstain. A numeric email remains an email, and explicit fax or account labels override a phone-shaped value. Require a phone cue for unformatted digits. This can reject a real phone number printed without a label or separators.

## D46 · Separate financial selection quality from guard behavior

2026-12-17 · Accepted for independent validation.

Freeze a new question set and compare paired outcomes from identical retrieval and classification. Use separate forced selections to check whether a missing value or another department's number can pass the guard. The reviewed corpus cannot guarantee a realistic distractor for every question. Preserve the original set and treat both sets as regression data after use.

## D45 · Check financial evidence before and after local review

2026-12-17 · Accepted for standalone evaluation.

A retrieved list item can omit the definition that gives it meaning. A passage about telephone access can lack the requested number. Use verified list structure and explicit contact values to check Mistral's selection, then repeat those checks after MiniLM pruning. Keep the existing prompt, scoring key and five candidates. Accept additional abstentions when a required parent is absent or ambiguous. Revisit these heuristics for new document formats.

## D44 · Recover list context before financial evidence selection

**Adopted for standalone evaluation · 2026-12-17.** Use one wider scoped search and a local [clause selector](WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) instead of repeating embeddings or expanding the classifier beyond five passages. Keep dense ranks visible. Mark linked lead-ins explicitly. Apply standalone citation filtering only in the optional evaluation review, recording original selections for comparison. The two corrected over-selections were used in development. This evidence does not establish safety on unseen questions. Financial chat remains disabled.

## D43 · Keep local sibling review experimental

**Adopted · 2026-12-17.** In the [independent comparison](WEEK2_EVALUATION_PLAN.md#independent-financial-comparison), both approaches passed 10/15. Only one case invoked MiniLM scoring. It changed no selections and added runtime. The earlier replay remains useful evidence for a specific failure. This sample gives no reason to require MiniLM in financial chat. Prioritize missing context and unsupported positive selections. Keep the original nine cases and these 15 separate from any future holdout.

## D42 · Validate evidence for each part of a request

**Adopted for evaluation · 2026-12-17.** The original classifier made one decision for the whole question. For [v2](WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up), ask for grouped passage labels in one call. Allow reuse across parts, require complete support and keep the expected locations local. Include same-edition section titles to resolve numeric references. Keep search, scoring and application behavior unchanged. The original invalid response was discarded, so its specific cause remains unknown.

**Follow-up · 2026-12-17.** V2 fixed the same-page and mixed-authority cases but overselected two sibling categories in M3. V3 distinguishes operative list entries from unrelated alternatives. Retain strict scoring and allow targeted verification by case ID. Only the evaluation runner sees the ID.

**Local review · 2026-12-17.** A targeted v3 check repeated the extra selections. Reuse MiniLM to compare selected sibling provisions in isolation and with their parent. Keep the original decision visible and apply the same strict citation key. The evaluator requires the cached runtime for live review. Validate this experimental heuristic independently before any use in chat.

## D41 · Separate financial retrieval coverage from evidence selection

**Adopted · 2026-12-17.** A relevant passage can leave exceptions or another part of the question unresolved. Use an independent local citation key and a [bounded classifier](WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) with no business tools. Score what search returned separately from what the model selected. Reject invalid or incomplete selections. Keep this evaluation outside chat and require fresh approval for any repeat external processing. The pilot found three selection failures despite complete labeled retrieval.

## D40 · Require explicit financial scope for standalone retrieval

**Adopted · 2026-12-17.** Require the caller to choose VA or CFPB and optionally narrow by exact source, edition or authority. Build the eligible ID list locally before Qdrant ranks it. Reuse the existing cosine and metadata checks and render citations from the verified local snapshot. This requires a full local checkpoint. It avoids automatic routing and cross-collection fallback while retrieval is evaluated. Keep candidate text outside chat and write tools.

## D39 · Isolate the reviewed financial edition

**Adopted · 2026-12-16.** Store VA and CFPB vectors together in `loan_financial_references`. A shared training collection would make isolation dependent on every search filter. A dedicated collection keeps training unchanged and allows a pinned model without re-embedding older vectors. The [export decision](../loan-user-agentic-python-service/knowledge_base/SOURCES.md) covers one exact edition. Keep text local for citation lookup and require new review for changes. Future retrieval must distinguish historical guidance, regulation and commentary.

## D38 · Keep Week 2 chunking scoped to the reviewed sources

**Adopted locally · 2026-12-16.** Reuse the existing section-aware splitter with a [384-token financial budget](WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows). Keep each source citation intact and prefer numbered VA items over arbitrary cuts. A separate budget preserves the current 160-token training behavior. Broader document onboarding is deferred. No additional parser dependency is required.

## D37 · Separate financial reference intake from training evidence

**Adopted locally · 2026-12-16.** Use a [review-only source catalog](../loan-user-agentic-python-service/knowledge_base/SOURCES.md) and ignored JSON snapshot. Direct VA links redirected, so preserve the archived file's original URL, capture and publication dates. Use the historical manual only for comparison. Keep CFPB interpretations distinct from regulatory text. A separate catalog avoids widening training permissions and prevents accidental embedding of the new sources. Effective periods and external processing remain open.

## D36 · Require historical evidence for legacy model identity

**Adopted locally · 2026-12-16.** Pin fresh builds to `mistral-embed-2312`. Preserve the original model label on existing data. Five similar samples establish agreement on those inputs only. No local compatibility exception is enabled. An alias-only baseline requires a reviewed rebuild when new text would be mixed into it, unless a future migration establishes historical provenance. See [version safeguards](WEEK2_KNOWLEDGE_BASE_PLAN.md#embedding-version-safeguards).

## D35 · Publish one verified policy revision

**Adopted locally · 2026-12-16.** [Incremental refresh](WEEK2_KNOWLEDGE_BASE_PLAN.md#refresh-an-existing-index-on-windows) keeps the sortable passage metadata separate from the exact input used for vector reuse. Since the corpus hash changes every payload, stage all target points in an isolated collection and switch one local revision pointer after verification. This needs extra collection capacity and a Python maintenance restart. Avoid combining fresh vectors with an unversioned baseline. Retain prior revisions for authorized rollback.

## D34 · Refresh embeddings before expanding the library

**Adopted for planning only · 2026-12-16.** Schedule [incremental refresh](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051b-incremental-embedding-and-indexing) before [financial document integration](WEEK2_KNOWLEDGE_BASE_PLAN.md#w21051c-financial-document-integration). Exact-build recovery alone cannot reuse unchanged passages across corpus revisions. Plan to validate cached vectors and publish coherent revisions, at the cost of temporary staging space. Review VA and CFPB sources first. Keep reference material separate from operational authority and the training benchmark. No acquisition, publication, paid processing or index updates are approved by this decision.

## D33 · Plan a read-only coverage recommendation

**Adopted for planning only · 2026-12-16.** Use [LangGraph inside one read-only tool](WEEK2_REASSIGNMENT_PLAN.md#workflow) for a request that can stop at source verification, policy lookup or candidate comparison. This makes each exit independently testable. A named-pair lookup can keep its existing path. Retain LangChain Classic for tool selection and keep transfer approval outside the graph. Role data and ordering criteria remain open. No dependency or implementation change is approved.

## D32 · Trace evidence before changing search defaults

**Proposed · 2026-12-16.** In the [pilot](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions), reranked hybrid reached 86.7% mean Recall@5 and keyword search reached 76.7%. Both yielded 7 complete answers out of 15. Keep the default unchanged. [Plan](WEEK2_IMPLEMENTATION_PLAN.md#implementation-sequence) the rewrite fix first, then compare passage ranks, prompt inclusion and citations. Test missing conditions and table integrity before the final evaluation. This proposal changes no runtime behavior.

## D31 · Select policy evidence by field or paragraph

**Adopted as opt-in · 2026-12-15.** Use request-local evidence IDs in v6. The server checks numeric claims against the selected field and row key or the selected prose block, then takes the quotation from the original passage. This reduces copying and prevents using a neighboring example as numeric support for a limit. Keep v2 as the default. The [fixed-passage comparison](WEEK2_EVALUATION_PLAN.md#fixed-passages-for-v6) improved completeness but used more tokens, lost one correct answer and still produced a misleading explanation. Retain the number and reference checks.

## D30 · Compare search strategies in the chatbot

**Deferred · 2026-12-15.** [PR #41](https://github.com/ynvbalu/loan-user-chatbot/pull/41) merged with the [query rewriting bug](WEEK2_EVALUATION_PLAN.md#deferred-p2--query-rewriting-changes-keyword-and-reranker-input) open. Comparisons can continue with rewriting disabled, as in the pilot. Test expanded queries separately before using them to compare strategies.

**Selector adopted · 2026-12-15.** A separate, default-off Python setting controls browser discovery. This keeps existing API-only installations unchanged and avoids duplicating the server allowlist in frontend environment files. The dropdown captures the strategy when sending a message. A retry reuses that choice. Changing the selection never replays a request. Missing or unusable discovery data preserves the original chat format.

**Backend adopted · 2026-12-15.** Enable alternatives explicitly via `RAG_SEARCH_STRATEGIES`. Carry one validated choice with each turn and include it in replay checks. The retrieval layer applies the vector similarity floor before fusion because keyword scores and ranks use different scales. MiniLM runs only on request and shares its verified CPU scorer with evaluation. A missing scorer gives an error so comparisons never silently change methods. The dropdown and evidence panel remain planned.

**Adopted for planning · 2026-12-14.** [W2.10.5](WEEK2_IMPLEMENTATION_PLAN.md#w2105-search-strategies-for-policy-questions) will offer one strategy per policy question through an optional dropdown. Showing ranked evidence and timings beside each answer lets a tester compare the same wording across methods. Running all four on every send would add work and potentially increase provider costs. Keep semantic search as the default and the controls hidden in production unless enabled. Implementation and paid testing remain separate decisions.

## D29 · Let the model select a read-only tool

**Count questions · 2026-12-14.** The phrase “how many” can introduce a new topic. Dynamic routing sends the full question for selection. Only a named continuation such as “And Linda?” can inherit the previous user lookup. This avoids treating the thing being counted as a username. The default planner retains its existing handling of “How many?” after a loan lookup.

**PR #39 refinement · 2026-12-14.** Matching names alone allowed reversed handoffs. Require agreement with the source and destination expressed in one unambiguous question. Unsupported forms may need a rephrase. A successful user lookup can supply its tool name to one short follow-up because the original wording may have no matching skill. Validate the new username, check the enabled menu again and fetch current records. Keep write permissions, policy evidence and prior observations out of this state.

**Adopted for opt-in evaluation · 2026-12-14.** [W2.10.4](WEEK2_IMPLEMENTATION_PLAN.md#w2104-dynamic-tool-selection) gives the model a constrained read menu. The application dispatches only validated choices and owns all authorization. A mistaken choice can still produce an irrelevant lookup. Keep the feature off by default while measuring routing independently of retrieval and generation.

**Reviewed 2026-12-14.** The [live trial](WEEK2_EVALUATION_PLAN.md#w2104-routing-checks) matched 9/12 expected decisions, including all five live-record tool choices. Clarification was unreliable. Keep the default route and record the failed cases before further evaluation.

## D28 · Expand the search from scoped headings

**Adopted for opt-in evaluation · 2026-12-14.** [W2.10.3](WEEK2_IMPLEMENTATION_PLAN.md#w2103-query-rewriting) lets a model select titles and section headings from the eligible corpus after date and metadata checks. Only the embedding input receives those terms. This keeps the original wording, authorization and answer requirements intact. The added chat call costs time and tokens and may still select a poor topic. Keep the feature off by default pending measured results.

**Reviewed 2026-12-14.** [Live rewriting](WEEK2_EVALUATION_PLAN.md#live-query-rewriting-results) requested clarification on every input, suppressing all searches. Retain the opt-in setting. Check decision quality separately before testing ranking improvements again.

**2026-12-14 · Adopted for opt-in evaluation only.** [Rewrite v2](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) prioritizes detailed questions and requests one heading for fragments. It corrected excessive clarification on the development set. Both probe ranks worsened, so keep dense search as the default. The parser still accepts up to two validated IDs.

## D27 · Prepare structured evidence after retrieval

**Adopted for local evaluation · 2026-12-14.** [W2.10.2](WEEK2_IMPLEMENTATION_PLAN.md#w2102-structured-evidence) keeps chunk identities stable. Recover columns from verified layout and Markdown separators only when the corresponding header and values are present in the authorized passage. Keep uncertain text as prose. V5 can display more context than the model selected, but numeric checks still use the selected lines. Revisit ingestion if partial tables frequently lose their headers across chunks.

**Reviewed after the live comparison · 2026-12-14.** [V5 restored headings](WEEK2_EVALUATION_PLAN.md#live-v5-results-on-the-same-questions) and reached 95% citation support on the regression questions. With 60% factual completeness and a missed clarification, keep v5 opt-in. Retain the v2 default pending broader evaluation.

## D26 · Resolve cited lines from supplied evidence

**Adopted for opt-in evaluation · 2026-12-14.** [W2.10.1](WEEK2_IMPLEMENTATION_PLAN.md#w2101-evidence-grounded-answers) gives the model a way to identify the exact source lines behind a claim. The application assembles quotations and references locally. This removes transcription errors without relaxing numeric checks. Line choices and interpretations can still be wrong. Keep [D23](#d23--allow-opt-in-policy-chat-for-learning) in effect during evaluation and compare on the same authorized passages before changing the default.

## D25 · Recognize copied policy fragments

**Adopted · 2026-12-13.** Two short PDF phrases missed literal skill triggers. For otherwise unmatched input, check the active training library for a unique phrase or heading. Use it only as a hint. Revalidate current visibility and source text before a scoped vector search. Show a direct quotation when supported. Existing business skills keep priority over this fallback. Avoid a new model call for every unrelated message. See [examples and limits](../loan-user-agentic-python-service/README.md#read-only-policy-chat).

## D24 · Use one structured request for chat and evidence

**Adopted · 2026-12-13.** Request the answer and citations together. A second request for sources could repeat work or a business action. Preserve the plain-text API for existing clients. Show only validated display fields on successful policy replies. If source data is malformed, keep the original message and omit the expandable rows. See [browser checks](TESTING.md#testing-policy-citations).

## D23 · Allow opt-in policy chat for learning

**Adopted · 2026-12-13.** The owner approved W2.8 as a local integration experiment after the [answer comparison](https://github.com/ynvbalu/loan-user-chatbot/pull/33). This supersedes the hold on local integration only. Retain the quality targets, dense search and v2 prompt. Leave experimental ranking, v3 and production rollout separate. The default is off.

Route recognized questions to one terminal LangChain tool. This avoids a second model turn with retrieved content and keeps approvals separate. For named eligibility questions, read Spring directly and show its findings separately. Limited wording coverage is a tradeoff. Revisit routing and answer quality using observed failures before any default enablement.

## D01 · One repository for the cohort

**Adopted · 2026-12-13.** Continue in `ynvbalu/loan-user-chatbot` with short-lived branches, reviewed changes into `main` and a milestone release for each completed week. Use the [branch conventions](../AGENTS.md#branches-and-documentation), including `doc/` for documentation.

Separate repositories would make demos easy to identify but would multiply maintenance and hide which fixes a later week inherited. Keep weekly snapshots in Git. An optional detached worktree can run a past version with its own dependencies, storage and ports.

Fix defects on the active line. Historical tags stay fixed. Backport a fix only for a supported older release, using a new patch version. Preserve release notes with setup requirements, comparisons, tests, known gaps and public demo links.

**Week 1 released · 2026-12-13.** [v1.0.0 — Agentic AI Foundation](https://github.com/ynvbalu/loan-user-chatbot/releases/tag/v1.0.0) points to [20104c8](https://github.com/ynvbalu/loan-user-chatbot/commit/20104c8349e00c9bedb04fb5ef5956e79e65dce5). The [Windows checks](../AGENTS.md#windows-verification) and [browser suite](TESTING.md) passed before publication. To inspect the release in a separate folder, run `git fetch --tags` and then `git worktree add --detach ..\loan-user-chatbot-week1 v1.0.0` from the repository root. Install dependencies in that folder and stop any services using the same ports before running it. A Git tag does not freeze external model behavior or recreate local databases.

## D02 · Project knowledge stays beside the code

**Adopted · 2026-12-13.** The [project guide](../README.md#project-guide) is the entry point. Keep hypotheses in [brainstorming](BRAINSTORMING.md), decisions here and observed results in progress. This lets a new contributor understand an earlier release without access to private chats or course accounts. Keep the original [Week 1 review](WEEK1_IMPLEMENTATION.md) intact.

## D03 · Keep authority over business changes in application code

**Adopted · Week 1, recorded 2026-12-13.** The model interprets language and proposes tool inputs. Validate original intent, session state and live eligibility before mutation. The chat transfer path retains both direct commands and single-use confirmations. A document, model-generated filter or retrieval result can never grant write permission. Keep the manual API for selected loans. See the [production gaps](PRODUCTION_READINESS.md) for the separate question of caller authorization.

## D04 · Extend the existing chatbot with policy Q&A

**Proposed · 2026-12-13.** Use the existing React surface, FastAPI and LangChain Classic to answer policy questions and cite evidence. Loan reassignment and absence guidance fit the current operating workflow. Compare splitting and ranking methods on identical questions. Validate the proposed corpus and [Week 2 scope](WEEK2_IMPLEMENTATION_PLAN.md) before implementation. No agent framework migration is planned.

## D05 · Choose retrieval technology by measurement

**Proposed · 2026-12-13.** Trial Qdrant Server locally and compare against a simple baseline. Decide on embeddings, hybrid search and reranking separately. Revisit if Windows setup, search quality, latency, maintenance or cost misses the [evaluation goals](WEEK2_EVALUATION_PLAN.md). See [alternatives](TECHNOLOGY_STACK.md#retrieval-experiments).

## D06 · Stage deployment work around cohort learning

**Deferred · 2026-12-13.** The earlier suggestion of a full Week 1.5 production milestone would displace Week 2 retrieval practice. Keep Weeks 1–4 local. Consider staging in Week 5 and a release review in Week 6. Move deployment beyond the cohort if [readiness checks](PRODUCTION_READINESS.md) remain open.

## D07 · Rebuild a local snapshot for W2.2

**Adopted · 2026-12-13.** Rebuild the small reviewed library explicitly with `pypdf` and the standard library, then replace one ignored JSON file. Comparing revisions gives change counts without a second database or background watcher. Keep active and archived editions separate. Invalidate the snapshot if a listed source fails validation. A write failure requires checking the exit code before reading any previous file.

Revisit full rebuilds when corpus size, concurrent readers or index refresh times justify incremental updates. The [offline checks](WEEK2_KNOWLEDGE_BASE_PLAN.md#verification-on-windows) verify page references independently of future retrieval.

## D08 · Compare passages within the same source section

**Adopted for W2.3 · 2026-12-13.** Keep each passage inside a single section and revision so one citation can identify its source. Compare token windows with natural breaks under the same reference budget. Crossing sections would fill more windows but would require mapping multiple evidence locations per passage.

Use the existing `tiktoken` dependency with `o200k_base` as a local reference. The [comparison](WEEK2_EVALUATION_PLAN.md#passage-preservation) supports keeping both strategies. Recount with the chosen embedding model in W2.4 and decide between strategies after measuring ranked retrieval.

## D09 · Trial Mistral Embed separately from chat

**Adopted for W2.4.1 · 2026-12-13.** Compare the hosted `mistral-embed` model against a possible later local model. The first trial uses the existing Mistral account and the section-aware strategy, which kept more table rows together. Keep provider configuration separate from chat so a change of chat provider does not require re-embedding. The API adapter uses the existing HTTP client dependency.

The [one-passage probe](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-mistral-embeddings-on-windows) demonstrates a 1,024-dimensional result. Sending documents to a hosted API requires review of data permissions and cost. Revisit the model before indexing if private data, tokenizer compatibility, an unavailable model revision, retrieval quality or offline use changes the requirements.

## D10 · Use Qdrant Cloud for the first collection

**Adopted for W2.4.2 · 2026-12-13.** This replaces D05's proposed local server trial for this increment. Use the existing cluster so the cohort can focus on retrieval without installing Docker. The Python service keeps chat startup independent of Qdrant credentials. A small provider interface separates inspection and creation from HTTPX requests. Switching to Pinecone would require its own adapter and a data migration.

The [Windows checks](WEEK2_KNOWLEDGE_BASE_PLAN.md#check-qdrant-cloud-on-windows) validate a dedicated collection with Mistral embedding metadata. Preserve the test collection for demonstrations. Revisit hosted storage when privacy, cost or availability requirements change. Production suitability remains open.

## D11 · Verify the full policy index and insert only missing points

**Adopted for W2.4.3 · 2026-12-13.** The reviewed corpus fits a full scan. Compare each point with the complete local bundle, insert missing IDs in batches, then verify the stored payloads and vector directions. Stable UUIDs allow restart after an interrupted write without a second local checkpoint. Retain full text locally and join on the chunk ID.

[Verification](WEEK2_KNOWLEDGE_BASE_PLAN.md#recovery-and-verification) costs a full read of the collection. For a larger corpus or concurrent readers, evaluate a new collection per revision and a controlled cutover. Until then, stop on unexpected data and require a separate migration for changed sources.

## D12 · Filter by reviewed point IDs before ranking

**Adopted for W2.4.4 · 2026-12-13.** For this 165-passage library, derive eligible IDs locally using the verified classification and effective intervals. Apply a [Qdrant ID filter](https://qdrant.tech/documentation/search/filtering/#has-id) before exact cosine ranking. Filtering only after retrieval could let an obsolete revision displace a valid result. Verify returned IDs, metadata and similarity scores before joining the local text.

This keeps the search read-only and requires no new payload indexes. Revisit the ID list and local bundle validation when the corpus grows or before serving concurrent chat requests. The training classification is specific to this synthetic library. Real access rules would need an authenticated source.

## D13 · Verify each claim before displaying an answer

**Adopted for W2.5 · 2026-12-13.** Keep the first answer path standalone and read-only. Reuse the token budget and LangChain chat factory. Give the model request-local IDs and require a supporting quote per statement in one completion. Resolve citations from the reviewed chunks. An unknown ID or altered quote invalidates the entire draft. Exact document and heading lookups can use metadata alone.

The provisional cosine floor of 0.70 keeps both historical candidates observed above that score in case 08. It has not been calibrated across the corpus. Named documents and recognized mandatory references must be present and cited. This conservative check can reject an unrelated dependency and cannot recognize every phrasing. Revisit both checks with the full dataset. The [live checks](WEEK2_EVALUATION_PLAN.md#cited-answer-checks) also show that quote validation cannot establish completeness or prevent false refusals.

## D14 · Clarify dated contact questions

**Adopted for W2.5 · 2026-12-13.** [Replaying the same two passages](WEEK2_EVALUATION_PLAN.md#historical-answer-recheck) showed that Mistral could name the historical desk when the date and question were separated. Keep the user's wording for search. Check “the day before” against the explicit policy date and exclusive end of the selected edition. Clarify the contact question for generation only when its topic matches a unique direct routing rule.

Lowering the score floor would add unrelated material. Retrying chat would add cost. Instead, allow a direct quotation after an empty draft for this limited lookup. Preserve explicit refusals, incomplete retrieval and citation failures. Test conditional rules, other phrasing and conflicting evidence before broadening this behavior.

## D15 · Keep metadata filters optional

**Adopted for W2.6 · 2026-12-13.** Intersect document ID, version and department with trusted visibility and date rules before ranking. Keep `--as-of` under caller control. The existing Qdrant ID filter handles the reduced set without an index migration. Validate optional model suggestions against the remaining values and literal mentions. Skip the model when no eligible field is named. A response cannot supply a database expression or widen the allowed scope.

The [comparison](WEEK2_EVALUATION_PLAN.md#metadata-filter-comparison) showed smaller candidate pools with unchanged recall on three cases. Exact filters suit a named source lookup but can exclude supporting documents. Keep the unfiltered baseline available and measure soft ranking preferences in a later comparison before considering automatic use.

## D16 · Compare rank fusion independently of answer generation

**Adopted for W2.7 · 2026-12-13.** Reuse the verified Mistral and Qdrant path, with one read-only search per question. Build a small local keyword index after policy filtering. This avoids collection migration and keeps passage bodies local during ranking. The in-memory rebuild is appropriate for this training corpus. Measure index reuse and latency before scaling it.

Use `rank-bm25` 0.2.2 with `BM25Plus`, delta zero, so nonmatches receive zero and IDF remains positive in small filtered scopes. Use LangChain Classic's `EnsembleRetriever` for equal-weight reciprocal rank fusion with constant 60. Pass only cached chunk IDs for fusion. Distinct revisions can contain identical text. A shared chunk counts once.

In the [15-case comparison](WEEK2_EVALUATION_PLAN.md#hybrid-retrieval-comparison), fusion improved mean Recall@5 by 3.9 percentage points but dropped a relevant passage in case 04. Keep this opt-in until the evidence gate for fused results and missing candidates are evaluated. Defer an additional reranking model to a separate experiment.

## D17 · Keep reranking experimental

**Evaluated · 2026-12-13.** The [depth experiment](WEEK2_EVALUATION_PLAN.md#candidate-depth-and-reranking) recovered all missing evidence at depth 80. MiniLM placed the same 25 of 37 anchors in the top five at depths 40 and 80. Use depth 40 as the comparison point for further experiments. Keep the existing dense answer path. A larger pool alone does not resolve evidence selection, and neither fusion ranks nor MiniLM scores have a calibrated abstention rule.

Before W2.8, test how to prioritize rules when examples occupy multiple slots. Validate on fresh questions as well as the inspected cases. Require 90% mean Recall@5 and review failure cases before choosing an integration strategy.

## D18 · Require fresh wording checks before integration

**Experimental · 2026-12-13.** [Rule selection](WEEK2_EVALUATION_PLAN.md#rule-selection-and-wording-validation) adds structure to the MiniLM results without another model call. It keeps rule sections, reviewed links and examples inside the eligible candidate pool. The manual layout supplies useful context but can also promote a weak match. The rule selector depends on the Riverglass template.

The original 15 questions cleared 90% mean Recall@5. The first independent wording check reached only 73.7% at depth 40 and 75.3% at 80. Both sets now inform development. Keep integration on hold. Check a fresh set after improving source selection, review weak matches and verify missing-evidence behavior before using the ranking for answers.

## D19 · Evaluate a manual shortlist separately

**Experimental · 2026-12-13.** [W2.7.1](WEEK2_EVALUATION_PLAN.md#document-retrieval-and-fresh-wording) matched depth-80 recall on new wording with fewer passages scored. A manual shortlist can exclude a relevant policy. The experiment still requires a complete dense order, so it has only been evaluated on the small training index. Keep it outside chat. Revisit after improving passage selection and meeting 90% on an independent check.

## D20 · Compare passage selection with a fixed shortlist

**Experimental · 2026-12-13.** Keep the candidate pool unchanged to isolate selection quality. [Paired results](WEEK2_EVALUATION_PLAN.md#passage-selection-within-the-same-manuals) recovered all seven available references missed during W2.7.1 validation. A fresh set improved from 86.4% to 87.8%. Keep the new selector in evaluation only. Review why a strongly ranked rule from a different manual can consume several slots, and test that separately from shortlist changes.

## D21 · Retain the baseline pending independent improvement

**Evaluated · 2026-12-13.** The final [retrieval accuracy comparison](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording) fixed six known misses but did not improve fresh-wording recall over the existing selector. Both reached 88.7%. Keep the experiment reproducible and leave the chatbot unchanged. Review question coverage and the missing-evidence behavior before any adoption decision. Avoid selecting a new default solely on inspected paraphrases.

## D22 · Keep the v3 answer prompt experimental

**Evaluated · 2026-12-13.** [W2.7.4](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) improved complete answers from five to six but introduced a material error about the manual transfer flag. Keep v2 as the standalone default and allow explicit v3 comparisons. Preserve whole-answer rejection on invalid citations. Revisit after testing conditional rules, numeric claims and missing-evidence controls with independent wording. W2.8 remains on hold.

## Recording the next decision

Append a dated entry with a stable ID, status, problem, alternatives, reason, consequences and evidence or revisit condition. When replacing a decision, mark the old entry superseded and link both entries. Keep prior reasoning available.
