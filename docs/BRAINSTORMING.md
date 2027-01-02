# Brainstorming and open questions

## PR #82 · What if a late confirmation arrives after a timeout?

Two forms can show exactly the same documents yet refer to different checkpoints. A new decision ID only identifies a submission. Give the browser a separate ID for the pause so that a late confirmation cannot consume the replacement. A reviewer returning to an existing wait keeps the same pause ID.

## W3.5.2 · When should the review pause?

A processor may open a brief simply to check a page. Start the wait only when the reviewer asks for the decision form. A checkpoint lets the browser close the dialog without holding a request open or rerunning the three specialists. A changed register needs a new pause because it can change the date. Before supporting restarts, decide which verified references can be retained and how to verify ownership and expiry on recovery.

## PR #81 · What counts as corrected evidence?

A new PDF can move the same facts onto another page. Compare the register entries or dated flag rows without relying on page order. Preserve row counts so a reviewer can correct a duplicate entry. Keep the page references in the source records for inspection. Reserve a final decision for closure so the processor can still escalate at the end of the session budget.

## W3.5.1 · Who decides what happens next?

A chat message such as “yes” could refer to a different request or an earlier date. Put the choices beside the evidence and ask the reviewer to confirm a specific action. A structured reason lets the widget offer the right document to replace. How should a second reviewer establish identity and recover the same evidence after a restart? That needs a separate design for access and durable review state.

## W3.4.5 · What belongs in a single review?

Combining separate screen results could pair a corrected calendar with an earlier flag report. Recheck them under the same session lock and show the current versions together. Let the processor expand the receipts and rules without losing the next action. Durable decisions and recovery across restarts remain separate work.

## PR #79 · Which page supports the confirmed currency?

Equal figures in CAD and USD can give one numeric amount and two currency choices. Always citing the first page would make page order determine whether a referral appears. Prefer the amount on the confirmed currency's page with the same quote. Keep an explicit amount selection when the figures differ.

## W3.4.4 · What if the amount and the tier point to different reviewers?

An amount alone misses a small, critical request. A tier alone misses a large request with one open flag. Compute both requirements, show which one raises the review level and let the reviewer inspect both sources. The consolidated brief still needs to distinguish missing evidence from a supported recommendation.

## PR #78 · What should remain visible while correcting evidence?

A rejected replacement says nothing about the last confirmed critical event. Keep a warning tied to its report version while the reviewer checks the evidence again. A hold change is different. It can move the date, so a mismatched calendar version should hide the old date and lead to fresh verification.

## W3.4.3 · What makes a flag count?

Two notes can describe one open issue. Counting mentions inflates the tier, while trusting a total alone can hide a missing entry. Compare the report total with distinct IDs, keep each page visible and require dated evidence for closures. If records disagree, ask the reviewer for a complete replacement. Combining old and new pages could silently reuse a critical status that no longer applies.

## PR #77 · Is the previous date still usable after a rejected upload?

The rejected file leaves the saved calendar unchanged, but the policy may have changed or another tab may have supplied a correction. A local read adds one request on that error path and lets the reviewer see the current evidence. If verification fails, hide the date and offer recovery.

## W3.4.2 · How can a reviewer correct a hold?

Adding one day for each entry would double-count duplicate paperwork and miss holds on newly reached days. Appending a correction could leave the earlier approval active. Instead a reviewer supplies a complete replacement for the same file. The calendar starts again at the verified completion date and the reviewer can inspect the source pages.

The fixed training layout keeps the hold records local. Accepting arbitrary memos would require separate checks for authorization, dates and missing pages. Before durable handoffs, decide who can replace a register and how to retain superseded versions.

## PR #76 · What can change while the reviewer waits?

The session lock protects the intake. It cannot prevent a policy file from changing while the model answers. Check the current sources again before saving a draft. When the reviewer verifies again, the server can distinguish a saved response from a timed-out attempt even if the browser lost the reply. Use that information to offer recovery or a manual check.

## W3.4.1 · What can a third specialist add to a checklist?

A processor needs to know what to request next and which receipts justify the timeline. Free-form model prose could introduce a date or condition that the evidence never established. Ask for a structured handoff, verify it against the current file and compute a provisional calendar locally. The next question is how to establish that a specific full-day hold was approved and documented before adjusting that calendar.

## PR #75 · When are two product rows the same?

A PDF can put two spaces or a tab between the product name and “loan”. Direct text comparison can miss a competing rule. Rewriting the whole row would also change the evidence a reviewer sees. Compare the product names with consistent spacing and case, then check and display the original row. Look for repeated headings across all pages so a second copy cannot escape the page map.

## W3.3.5 · What should we show when two rules disagree?

Hiding every old rule leaves a reviewer wondering why the seven-day row was ignored. Sending both editions to Mistral lets an expired row influence selection. Compare the dates locally and show the excluded row beside the applicable one. When both editions agree, one target is enough. If two rows could apply, ask the policy owner to resolve the conflict.

The reviewed examples share one clock trigger. A future change to that trigger or the way days are counted needs its own comparison before the chatbot can interpret it. See [D82](DECISION_LOG.md#d82--compare-targets-after-checking-coverage).

## PR #74 · Which revision should the verifier use?

The server could silently choose the first or last value when two revisions arrive. That makes the result depend on parameter order. Reject ambiguous requests before looking up the file. In the browser, when a progress indicator temporarily replaces the verification button, return keyboard focus to the next action unless the reviewer has moved elsewhere.

## W3.3.4 · What does verification establish?

Suppose a response says eight days and even quotes a row saying eight. Comparing those two strings would miss the error. Repeating the model call could repeat it and incur another charge. Instead, read the applicable policy again and compare its exact text with the saved result. Give the browser a separately reviewed copy so it can catch changes in transit. How should a reviewer handle two applicable policies that disagree?

## W3.3.3 · Is a correct target enough?

Four days sounds plausible even if a model cites another product or omits when counting begins. Ask the model to point to a complete row and the sentences that govern it. Let the reviewer see why timing applies or what is missing. A receipt log only reports an event. How should a later review handle a document that arrived but was unusable?

## PR #72 · Can a plausible date still be wrong?

Yes. Two dates can fall within the same edition even when the PDF supports only one. Recheck the selected page and value before saving. Use the same verified library for the entire run so a second read cannot introduce a different edition. In the browser, compare returned dates and citations with the public manifest from the build. Rebuild the UI when that library changes.

## W3.3.2 · Which date should choose the policy?

Using today's policy could change a historical target. Using the last date anywhere in a file would allow an unrelated document to move it. Match the checklist on the application date, then find the last required receipt locally. Defer timing while a required item is missing. A production review would still need evidence that each attachment was usable.

## PR #71 · When is a cited receipt reliable?

An exact excerpt can omit a status such as “expected” from the same line. Check that context and keep ambiguous entries open for review. A correct response shape can also hide a missing requirement or another product’s target. Check the full row before saving and displaying the result. Keep the verified result with its intake revision so canceling an edit does not invite a second request.

## W3.3.1 · How should the specialist choose a policy?

The processor needs a checklist, the desk and the conditions behind the target. A broad similarity search might miss the common clause or return an adjacent row. The two source IDs are known, so retrieve their reviewed sections directly. Keep the rules in the documents and verify Mistral's proposed cells against the original rows. A receipt log establishes what the application reports. Confirming that each attachment is usable remains a separate review.

## PR #70 · What does a number alone prove?

The same percentage can appear beside both fixed and variable terms. A second request in CAD can also lose its currency if extraction returns only the digits. Check the immediate page context and keep only qualifiers covered by the quote. Ask for evidence when the citation is too short.

## W3.2.4 · When is intake ready for the next step?

A typed rate can answer a question without establishing what the document says. Counting answered questions alone would hide this gap. Derive readiness from the current receipt and retain separate source labels for PDF values, cited choices and reviewer entries. The next specialist will check which documents a product requires.

## PR #69 · Can two accurate quotes produce an incorrect answer?

Selecting CAD 49,000 on one page and USD on another would create an unsupported combination. Retain the unit attached to the verified amount, then check the pair before accepting a selection. Allow a reviewer to reopen either field. A bare dollar sign alone still leaves currency unresolved.

## W3.2.3 · What if neither amount can be confirmed?

A model could guess which page supersedes another. That would erase the reason to ask the reviewer. Offer both original passages, leave the question open if neither can be confirmed and allow a corrected PDF to start a new review. Keep typed answers separate so a missing rate cannot acquire an invented citation.

## PR #68 · When is a literal match incomplete?

The text “five years” occurs inside “twenty-five years”. A copied substring alone is insufficient. Check the characters around the selected value on the physical page, while leaving the choice of field to the model. Verify the original workflow before saving its receipt, since a read-only recovery cannot establish how many calls the first run made.

## 2026-12-22 · How can a new layout work without adding aliases?

Classifying known labels duplicates work. Redacting every number would remove the evidence needed to distinguish principal from purchase price. [D69](DECISION_LOG.md#d69--extract-cited-facts-from-fictional-page-text) permits an explicit, training-only call with page text. Keep the model away from tools, enforce the input budget and verify citations independently. A quote can be authentic yet describe the wrong concept, so keep the underlying words available for human review.

## 2026-12-22 · Which parts of the application does the model need?

Sending whole pages would expose names and unrelated instructions. Keeping the PDF after validation would also change retention. [D68](DECISION_LOG.md#d68--classify-labels-and-bind-values-locally) sends only recognized field labels and rereads the selected training copy when the user requests extraction.

## 2026-12-22 · How do we recover a lost PDF response?

Resubmitting the file with a new request ID can repeat the work and consume a newer pending transfer. Reusing the ID still sends all the PDF bytes. [D67](DECISION_LOG.md#d67--recover-a-completed-pdf-check-without-resubmitting-the-file) reads the compact receipt instead. Expired or missing results require a fresh confirmation.

## 2026-12-22 · How long should a training upload survive?

Saving uploads would let the next step reuse them, but also creates a retention and deletion obligation before resume exists. [D66](DECISION_LOG.md#d66--validate-training-pdfs-locally) keeps the first check local and short-lived. For extraction, decide whether to perform both checks in one explicit action or ask the user to reselect the file and verify its digest.

## 2026-12-22 · What should a specialist remember?

Two extracts can share a page and section. Deduplicating by location alone would suppress one of them. Checking only the chunk ID would let two copies of the same extract count as separate evidence. Check both the ID and the combination of location and text.

Giving every worker the whole case simplifies coordination but exposes unrelated data and allows accidental changes to the evidence. Chat history can also contain earlier questions from a different review. [D65](DECISION_LOG.md#d65--validate-each-specialist-handoff) keeps the case with the supervisor and sends each specialist a validated assignment. When human corrections arrive, which edits invalidate extracted fields, policy checks or the entire draft?

## 2026-12-21 · Who decides what runs next?

Checking only the selected citation leaves the rest of the model input unchecked. Silently dropping bad candidates could change evidence labels or remove a required lead-in. [D64](DECISION_LOG.md#d64--let-the-supervisor-authorize-each-step) stops that review before assessment.

An extra model call could choose a route, but the available evidence already tells us which actions are permitted. A fixed [transition table](DECISION_LOG.md#d64--let-the-supervisor-authorize-each-step) keeps a bad selection from authorizing another search. When saved cases arrive, decide which changed facts require new checks before accepting a draft.

## 2026-12-21 · What should start a file review?

After a network failure the browser cannot tell whether a search already ran. Reusing the original ID only protects retained receipts. [D63](DECISION_LOG.md#d63--use-live-evidence-for-public-document-reviews) separates checking for that receipt from authorizing a fresh search.

The four sample paths explain control flow but cannot check a new question. The [public review graph](DECISION_LOG.md#d63--use-live-evidence-for-public-document-reviews) can check the existing public library without uploading a case. Keep the historical VA edition visible. A question about current operations still needs independent current evidence.

A model could infer intent, but “review this policy” could mean a document search. A new source in the search dropdown would mix a multistep task with reference material. A dedicated button lets the processor inspect examples before using a turn. [D62](DECISION_LOG.md#d62--require-an-explicit-review-action) records the choice. When uploads arrive, decide how to preview the selected evidence and what to retain after cancellation.

## 2026-12-21 · Which file review should we build first?

Start with the [missing cash-flow summary](WEEK3_IMPLEMENTATION_PLAN.md#worked-example). It exercises evidence, a pause and a revised deadline using the existing training policies. A checklist alone would be simpler, so compare it with the proposed workflow on time, corrections and missed exceptions. A separate application would duplicate the current evidence and chat controls. [Officer coverage](WEEK2_REASSIGNMENT_PLAN.md) still lacks verified role data.

- What file and page limits, checkpoint lifetime and deletion rules should the local exercise use?
- Which reviewed policy editions and dated synthetic examples will serve as independent checks? Who adjudicates ambiguous cases?
- What reduction in active review time would justify the extra calls and review effort? Which errors must stop the pilot?
- Can a smaller deterministic check replace a model call without sacrificing useful explanations? Measure before adding long-term memory, caching or remote agents.

## 2026-12-20 · Where should the full agency name appear?

The two CFPB choices need distinct document titles even on a narrow screen. A native dropdown can hide group names from accessibility tools when closed. Keep the short titles, name the agency on each accessible option and below the selection, and derive each saved reply's attribution from its own verified source.

## 2026-12-19 · When does a policy table lose its meaning?

A clipped example can leave a plausible maximum beside an incomplete row. A repeated heading can point to two places on a page. A second table can reuse the first table's footnote marker. Keep complete lines with the heading, check adjoining PDF cells and stop looking for notes at the next paragraph or table. For a future cross-page example, require evidence of continuity before joining any cells. The current implementation withholds unsupported values.

## 2026-12-19 · Can the same percentage support two different facts?

A mortgage rate and application fee can both be 4% in one passage. A passage-level check would accept a citation to the fee alone. Bind the rate to a direct statement in the quoted evidence, and keep a positive test for the matching statement. Apply the same distinction to a current workload and a maximum. Preserve the source text for display and normalize spacing for role matching.

## 2026-12-19 · Why did keyword search miss a supported limit?

The governing row was already first. Boosting its rank could not help. Sending all five passages also put several worked examples in the answer prompt. For direct workload limits, inspect the five for conflicting values first and send the applicable rule with its conditions. The keyword retest succeeded. Measure false refusals on unseen questions before generalizing this approach to other policy topics. Future work should also check conditions that span chunks or appear in a separate policy.

## 2026-12-19 · Where did the answer come from?

A list of citations hides useful evidence when the assistant abstains. Running retrieval again on expansion could change the order or cost another call. Capture the original top five and show ranking, prompt inclusion and citation separately. The workload example illustrates why the highest-ranked passage can remain uncited. Follow up on the keyword miss in the evidence review before changing ranking defaults.

## 2026-12-19 · What can offline verification establish?

The saved ranking, source windows and selected labels make it possible to reconstruct the displayed answer exactly. A substring check misses extra claims. Keep this check independent of provider credentials. Replay the optional MiniLM ranking separately on a machine with the pinned assets. Fresh model decisions require a separate live measurement.

## 2026-12-19 · Financial evidence selection after retrieval

All seven remaining errors had complete retrieval. More candidates cannot resolve a malformed selection. Limit provider output to the available passage labels, keep independent validation, and use the actual question wording to distinguish alternatives and procedural stages. Ambiguous matches must preserve the model's uncertainty.

## 2026-12-19 · Why did a relevant passage disappear?

Ranking alone can overlook an explicit paragraph or separate two adjacent procedure steps. Increasing the passage budget would also change the benchmark. Prefer retrieving the relevant structural context within five slots, then check that the selected evidence contains the requested reference and conditional action.

## 2026-12-19 · Comparing financial passages

Fixed windows can cover two VA facts under one new start offset. Scoring starting offsets would penalize a correct answer. Use source intervals and score the union of selected quotes. Local cosine ranking avoids creating or replacing remote collections. A broader evaluation would need more long, boundary-sensitive questions.

## 2026-12-19 · What should happen after a document search is interrupted?

Restoring the messages alone can silently switch the conversation back to loan operations. Keep the source selection visible and pause submissions when the source is unavailable. Cache an interrupted search result because the worker may still be running. Let a new submission start a fresh search.

## 2026-12-19 · How should chat distinguish public guidance from operations?

Automatic intent detection could route a question about a transfer into a loan operation. An explicit source choice in the shared widget keeps the boundary visible. Extracts let users verify scope and wording. Generating individualized answers would require additional evaluation.

## 2026-12-19 · Can the browser checks run unchanged across operating systems?

A copied Mac suite would drift from the Windows assertions. [D49](DECISION_LOG.md#d49--share-the-browser-suite-across-mac-and-windows) keeps one suite and varies only command paths, browser defaults and native select keys. Recheck the keys when changing the dropdown or browser.

## 2026-12-19 · How should we preserve one-off benchmarks?

The historical scripts change global settings and expect private files beside the source. [D48](DECISION_LOG.md#d48--isolate-historical-benchmarks) preserves their logic behind an archive guard. Any future reproduction needs a separate review of inputs, model access and output handling.

## 2026-12-19 · Which contact belongs to the requested recipient?

Searching for a name and a number anywhere in one passage can confuse adjacent directory entries. [D47](DECISION_LOG.md#d47--require-contact-values-under-the-requested-recipient) uses a direct label and stops at an intervening recipient. How often do valid sources use aliases or put a name after its contact details?

PR #53 exposed a second ambiguity. Falling back to any number when a named lookup uses unfamiliar wording can give the wrong party's contact. Prefer abstention in that case. Can a future source-specific directory resolve aliases without weakening attribution?

## 2026-12-17 · Can a correct abstention mask a weak guard?

Yes. The model may decline before the guard runs. [D46](DECISION_LOG.md#d46--separate-financial-selection-quality-from-guard-behavior) pairs live questions with controlled offline errors. How should the evaluator verify which person or office a value belongs to when several appear in one excerpt?

## 2026-12-17 · What makes a citation sufficient?

Adding every ancestor can pull unrelated headings into the result. Prompt guidance alone leaves required evidence optional. [D45](DECISION_LOG.md#d45--check-financial-evidence-before-and-after-local-review) combines narrow structural and contact checks with the existing classifier. How well does it handle unseen list punctuation and paraphrases?

## 2026-12-16 · How much of a policy refresh can we reuse?

Rebuilding every vector is simple but repeats provider work. Updating a live collection in place risks mixing old citations with new passages. [D34](DECISION_LOG.md#d34--refresh-embeddings-before-expanding-the-library) proposes staging a verified revision. Can the current collection budget accommodate staging? Which source editions permit each intended use? Resolve these questions before any live refresh.

## 2026-12-16 · Who can cover an absent officer?

The [recommendation plan](WEEK2_REASSIGNMENT_PLAN.md) needs a verified role before it can apply a workload limit. A synthetic mapping would isolate the Windows demo. A Spring field would keep the role with the officer but change the API and seed data. Which should own the role, which statuses count toward capacity, and does policy justify ranking by remaining capacity? Keep these questions open for W2.10.5.5A.

## 2026-12-16 · Why did a better ranking yield the same number of complete answers?

The [pilot](WEEK2_EVALUATION_PLAN.md#2026-12-15-pilot-on-15-new-questions) leaves two possibilities. A workload exception may have disappeared during extraction or selection, or the answer may have missed a condition that was in the prompt. Before adjusting ranking weights or changing the answer prompt, [trace the evidence](DECISION_LOG.md#d32--trace-evidence-before-changing-search-defaults). Which stage accounts for the most incomplete answers, and does reranking justify its extra latency?

## 2026-12-15 · What if the right policy is already present?

Changing the ranking cannot fix a rejected quotation when the governing rule is already first. Quotation copying is compact but sensitive to formatting. Line selection gives exact quotations but a table row can contain several numbers. [D31](DECISION_LOG.md#d31--select-policy-evidence-by-field-or-paragraph) tries a separate ID for each field or paragraph. Can the model reliably explain which condition decides a case while keeping the source checks strict and the input small?

## 2026-12-14 · How can a tester compare document searches?

A server setting alone makes it hard to try the same question from the chat window. An automatic four-way comparison is convenient but can multiply provider calls. [D30](DECISION_LOG.md#d30--compare-search-strategies-in-the-chatbot) records the choice to run one selected strategy per message. Use the evaluation to decide whether local reranking earns its extra Windows setup and latency, and whether any strategy should replace the current default.

## 2026-12-14 · Which tool should handle an unfamiliar question?

More trigger phrases leave gaps on unseen wording. Giving the business agent unrestricted access to retrieved text would mix evidence and action planning. [D29](DECISION_LOG.md#d29--let-the-model-select-a-read-only-tool) isolates the read decision. Compare the rate of correct first choices against the current router and track unnecessary clarification and added latency.

Use this page for ideas worth revisiting. An idea here carries no approval to build it. Move decisions to the [decision log](DECISION_LOG.md) and results to [progress](IMPLEMENTATION_PROGRESS.md).

## 2026-12-14 · Can a heading make a good search worse?

[Both workload probes](WEEK2_EVALUATION_PLAN.md#rewrite-v2-decision-and-ranking-comparison) selected a procedure instead of the role table. Consider keeping a strong original ranking or comparing original and expanded candidates. A second search costs another embedding and vector query. Would fresh, independently labeled questions justify that cost?

## 2026-12-14 · How should short policy questions be expanded?

Free-form model rewrites can lose negation, add an assumption or replace a named document. Handwritten synonyms require continual updates. [D28](DECISION_LOG.md#d28--expand-the-search-from-scoped-headings) limits added terms to eligible headings and retains the request. How often does extra terminology improve the top five results? How often does it bias them toward the wrong section? Measure both before enabling it broadly.

## 2026-12-14 · Where should we recover table structure?

Changing chunk text at ingestion would require new embeddings and a fresh index comparison. Inferring headings from word spacing risks placing multiword labels under the wrong column. [D27](DECISION_LOG.md#d27--prepare-structured-evidence-after-retrieval) uses verified layout at answer time. How often does a passage contain a row without its header? Measure this before revisiting chunk boundaries. Keep evaluation of model interpretation separate from recovery of source structure.

## 2026-12-14 · How should the model point to evidence?

Copying a quote can fail on punctuation or whitespace. Citing the entire passage can hide a mismatch between a rule and a worked example. [W2.10.1](WEEK2_IMPLEMENTATION_PLAN.md#w2101-evidence-grounded-answers) proposes short line ranges that the application can look up directly. Check whether the added line numbers reduce available context or confuse the model on wide tables. If correct quotes still accompany incorrect summaries, compare direct excerpts before considering a second model call.

## 2026-12-13 · How can answers preserve conditions?

[W2.7.4](WEEK2_EVALUATION_PLAN.md#w274-prompt-comparison) found an exact quote paired with a wrong interpretation of an optional check. Could selecting a whole rule with its conditions before summarizing reduce errors? Compare that approach with quoting the rule directly. Include optional flags, empty lists, limits and cases where no rule is available.

## 2026-12-13 · What Week 1 taught us

| Observation | Design question for Week 2 |
| --- | --- |
| The model could select a transfer tool yet the original wording failed validation. We added regression cases for “since Alex is OOO” and “then make Linda out of office.” | Can we recognize a policy question containing the verb “transfer” and keep the whole turn read-only? |
| “Move funds” was a misleading example for a loan ownership tool. We removed it and clarified the boundary. | Does a document mention a related topic without actually answering the question? |
| A healthy service could still have a rejected provider key. A read-only user count checked the live path. | Can a known question verify indexing, retrieval and answer generation separately? |
| Missing usage reports produced incomplete cost totals. The dashboard now distinguishes reported subtotals from complete totals. | What do embedding, search and generation cost separately? How do we mark an unpriced step? |
| Pending approvals survive history trimming but expire after an unrelated turn. | What happens if someone asks about policy between a transfer proposal and “Yes”? Test that the old transfer cannot run. |

## 2026-12-13 · Ideas to test

The [accuracy review](WEEK2_EVALUATION_PLAN.md#retrieval-accuracy-on-unseen-wording) found no gain on unseen phrasing. Before another tuning cycle, consider testing more independent business questions. When a comparison needs two manuals, should the evaluation also measure whether the final five include both? How often do revision notes crowd out governing tables?

The [passage selection experiment](WEEK2_EVALUATION_PLAN.md#passage-selection-within-the-same-manuals) separated confirmation from recovery on the earlier misses. Would comparing each manual's relevance with the leading passage prevent unrelated procedures from displacing evidence? Can numeric matching distinguish a starting workload from a projected total?

| Idea | Smallest useful experiment | When to decide |
| --- | --- | --- |
| Ground answers in the project's own operating guide | Choose a rule about reassignment, its exception and a question the guide cannot answer. Label evidence before building retrieval. | First Week 2 discussion |
| Compare embedding options | Index the same sanitized text locally and, if approved, with Mistral. Compare recall, setup effort, response time and charges. | After a baseline works |
| Compare OpenRouter with the existing providers | Reuse a fixed set of lookup, refusal and tool-selection cases. Inspect structured output and pricing coverage. | Only if provider differences affect the demo |
| Trace an agent turn with Langfuse | Sketch a trace of routing, retrieval, tool time and generation using synthetic identifiers. Check redaction before any external export. | After local measurements expose a gap |
| Show why the agent answered | Start with clickable section citations. Add a side-by-side search playground only if it clarifies measured failures. | After the first cited answer |
| Inspect the knowledge base | Show version, document count, chunk count and last successful refresh. | After index lifecycle tests pass |
| Improve multi-document answers | Try query decomposition or one bounded follow-up retrieval when the first search misses a required condition. | Only after repeated measured misses |

### Questions to resolve before implementation

1. Which materials may we publish and use as evidence? Prefer the project's own verified documentation. Clearly label fictional supplements and confirm that the chosen corpus fits the submission.
2. Should questions about past policy versions require an explicit date or version? How should the chatbot explain a conflict between a document and the live system?
3. [D10](DECISION_LOG.md#d10--use-qdrant-cloud-for-the-first-collection) selects Qdrant Cloud for the trial. If an offline database becomes necessary, what memory, setup time and restart behavior should we test on Windows?
4. Can mixed policy and live-data questions fit the existing three-iteration default and token budget? If they cannot, test a narrower read-only workflow before increasing limits.

### Ideas with a recorded direction

[D16](DECISION_LOG.md#d16--compare-rank-fusion-independently-of-answer-generation) asked whether broader retrieval could recover the six missing anchors. [D17](DECISION_LOG.md#d17--keep-reranking-experimental) found all six in the wider pool. [Rule selection](WEEK2_EVALUATION_PLAN.md#rule-selection-and-wording-validation) retained the example in case 25. Would ranking manuals before choosing sections help when unfamiliar wording makes an unrelated rule look relevant? Compare against fresh questions and include missing-evidence cases.

[D15](DECISION_LOG.md#d15--keep-metadata-filters-optional) keeps filtering optional. Should an ID in a multi-document question boost a source instead of excluding every other guide? Compare case 25 with the same labels in W2.7.

[D14](DECISION_LOG.md#d14--clarify-dated-contact-questions) covers narrow routing questions. Would a larger sample of historical questions show the same effect from separating the date and subject? Track generated answers, direct quotes and false refusals separately.

[D13](DECISION_LOG.md#d13--verify-each-claim-before-displaying-an-answer) separates location lookups from generated answers. In [case 08](WEEK2_EVALUATION_PLAN.md#cited-answer-checks), would selecting a supporting sentence first reduce false refusals? Compare with the same two passages and include unrelated questions to measure unwarranted answers.

[D12](DECISION_LOG.md#d12--filter-by-reviewed-point-ids-before-ranking) uses the local library to constrain search. In [case 04](WEEK2_EVALUATION_PLAN.md#three-live-searches), operational examples ranked above the reassignment rule. Would hybrid ranking or a larger candidate pool recover both required passages without lowering precision on policy IDs?

[D11](DECISION_LOG.md#d11--verify-the-full-policy-index-and-insert-only-missing-points) records the insert-only approach for 165 passages. When should full collection checks give way to a staged index per revision with rollback?

[D09](DECISION_LOG.md#d09--trial-mistral-embed-separately-from-chat) records the hosted embedding trial. Would a local embedding model provide comparable results on the same labeled policy questions if future documents cannot leave the machine?

For W2.2, [D07](DECISION_LOG.md#d07--rebuild-a-local-snapshot-for-w22) records the choice of an explicit full refresh over watching files or maintaining incremental state. The [W2.3 comparison](WEEK2_EVALUATION_PLAN.md#passage-preservation) found identical anchor coverage but different table row coverage. Does preserving a complete row improve the rank of the right answer when the user describes an exception in their own words?

Separate weekly repositories, early production rollout and a new agent framework were considered. See [D01, D04 and D06](DECISION_LOG.md) for the reasoning. New cohort materials may change the sequence. Record the reason if that happens.
