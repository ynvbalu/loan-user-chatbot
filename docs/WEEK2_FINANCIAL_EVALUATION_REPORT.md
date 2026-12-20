# Week 2 | Financial document retrieval and answer quality

**19 December 2026 · 60/60 live checks passed, up from 53/60.** All seven previous failures passed, and all 53 previous passes held. The 40 answerable checks supplied every required fact. The chatbot declined all 20 unsupported requests. All 92 citations matched their source text, edition and link, and each contained at least one complete required span.

The improvement came after retrieval. Every row had the same five passages in the same order as the [previous run](WEEK2_FINANCIAL_PREVIOUS.md). The shared chatbot and evaluator now restrict citation choices, check each requested alternative and distinguish historical procedures from current staffing information.

[Final 60 rows](WEEK2_FINANCIAL_RESULTS.csv) · [Previous 60 rows](financial-baseline/WEEK2_FINANCIAL_PREVIOUS.csv) · [Questions and evidence key](../loan-user-agentic-python-service/evaluation/financial_holdout.py) · [Run guide](../loan-user-agentic-python-service/README.md#financial-comparison)

## Which configuration performed best?

All four tied on this question set. Fixed windows without reranking had the lowest median latency. MiniLM added an average of 389 ms in B and 393 ms in D without improving Recall@5 or the pass rate. Keep the current chatbot index and ranking defaults. Test unseen questions, especially those that cross a chunk boundary, before choosing a different configuration.

| Configuration | Previous | Final | Mean Recall@5 | Exact positives | Correct abstentions | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Fixed | 13/15 | **15/15** | 100% | 10/10 | 5/5 | 666 ms | 799 ms |
| B · Fixed + MiniLM | 15/15 | **15/15** | 100% | 10/10 | 5/5 | 1,144 ms | 1,403 ms |
| C · Semantic | 13/15 | **15/15** | 100% | 10/10 | 5/5 | 711 ms | 864 ms |
| D · Semantic + MiniLM | 12/15 | **15/15** | 100% | 10/10 | 5/5 | 1,119 ms | 1,321 ms |

Each configuration retrieved and cited 23 of 23 required spans. In the previous run, 87 of 92 citations individually contained a complete required span. In the final run, 92 of 92 did. The two partial overlaps on H06 A and B disappeared along with the three unrelated H09 citations. H02, H05 and H06 together passed 12/12.

## Seven earlier failures

| Check | Previous outcome | Verified final outcome |
| --- | --- | --- |
| H03 D | Declined a supported successor transfer question | Cited the successor in interest definition in § 1024.31 and both requested transfer categories, items (2) and (4). |
| H05 D | Invalid citation label | Cited the scope of § 1024.30(b) and the qualified lender reference in (b)(3). |
| H09 A | Added unrelated VA page 16 | Cited only the page 17 assignment rule for default after reinstatement. |
| H09 C | Added unrelated VA page 16 | Cited only the relevant page 17 semantic window. |
| H09 D | Added unrelated VA page 16 | Kept the same page 17 evidence after reranking. |
| H12 A | Malformed missing-evidence response | Explicitly declined the unsupported request for a submission email address. |
| H12 C | Malformed missing-evidence response | Explicitly declined the same request using semantic windows. |

### How the shared chatbot changed

- The [selector](../loan-user-agentic-python-service/src/rag/financial_evidence.py) uses a [structured response](https://docs.mistral.ai/inference/conversations/structured-output/custom) with a nonempty list of evidence groups. The prompt requests one group per fact. An empty group vetoes support. Python independently rejects duplicate, malformed and out-of-scope labels. Invalid replies still fail the evaluation.
- [Clause matching](../loan-user-agentic-python-service/src/rag/financial_clauses.py) distinguishes alternatives within a list. The [evidence checks](../loan-user-agentic-python-service/src/rag/financial_guards.py) require both requested alternatives, remove incidental cross-references and decline current staffing lookups against static material.
- When the question and source text uniquely identify an assignment or a linked procedure, the model sees all five passages but can cite only the matching ones. H09 used E1, H06 used E1 and E2, and the remaining 52 rows allowed all five labels. The CSV records the allowed labels in the order of the sent passages. The model can always decline. Scoring labels and case IDs stay outside the selector.
- The [v6 instructions](../loan-user-agentic-python-service/src/prompts/rag/v6/financial_check.txt) handled 56 rows. Four linked, two-passage procedures used [v5](../loan-user-agentic-python-service/src/prompts/rag/v5/financial_check.txt).

## What happened in the live retests?

Each row below represents a complete, separate measurement. The headline uses run 8 alone. No individual answers were retried or substituted to construct the score.

| Measurement | A | B | C | D | Passed | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [5 · Previous](financial-baseline/WEEK2_FINANCIAL_PREVIOUS.csv) | 13 | 15 | 13 | 12 | 53/60 | 0.00513530 |
| [6 · Structured labels and alternative matching](financial-baseline/WEEK2_FINANCIAL_SCHEMA_CHECK.csv) | 13 | 14 | 14 | 14 | 55/60 | 0.00562526 |
| [7 · Staffing and reference checks](financial-baseline/WEEK2_FINANCIAL_SCOPE_CHECK.csv) | 14 | 14 | 15 | 15 | 58/60 | 0.00185930 |
| [8 · Focused VA citation choices](WEEK2_FINANCIAL_RESULTS.csv) | 15 | 15 | 15 | 15 | **60/60** | 0.00277001 |

**Run 6** resolved six of the seven previous failures. H05 A, C and D added a general rule. H14 A and B incorrectly accepted historical evidence for a current staffing request. Replaying those saved selections offline with revised checks corrected the five misses and preserved the other 55 passes. This replay is excluded from live scores.

**Run 7** cleared those five cases on fresh calls. H06 B and H09 A declined two answerable VA questions. **Run 8** restricted eligible citations when the question identifies a unique event or a specific sequence of steps. All 60 fresh decisions passed. Scores varied even at temperature zero. These runs cannot isolate the effect of each change.

**Usage.** The three new measurements used 180 live Mistral answer calls and 45 live question embeddings, estimated at **$0.01025457** combined. The final measurement alone used 76,731 input tokens, 809 output tokens and 419 query embedding tokens. Its estimated cost was $0.00272811 for chat and $0.00004190 for query embeddings. [Chat pricing](../loan-user-agentic-python-service/src/config/pricing.py) accounts for reported cache reads. [Embedding estimates](../loan-user-agentic-python-service/evaluation/compare_financial.py) use $0.10 per million tokens. These estimates exclude local CPU and earlier index preparation. Provider billing may differ.

## Protocol and limits

- **Public sources.** CFPB Regulation X [§ 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/30/), [§ 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/31/) and [§ 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/40/) with official interpretations from the 2023-04-19 snapshot, and [archived VA Manual 26-3](https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf#page=16) §§ 2.05–2.06, pages 16–20, dated 2017-06-09. Links can change. This checks evidence from the specified editions. No customer data or loan actions were involved.
- **Indexes.** The same 67 passages yielded 89 fixed and 95 semantic windows. Each kept source, authority, section and page boundaries, up to 128 body tokens and 24 tokens of overlap. Semantic cuts used the largest adjacent sentence embedding change in the latter half of the window. Only ten original passages required splitting. All retests reused the verified 111 sentence and 126 distinct index embeddings. The evaluator used isolated local indexes and left Qdrant untouched.
- **Execution.** Run 8 took place on macOS from 02:03:47 to 02:04:32 UTC on 20 December 2026, the evening of 19 December locally. Each question used a fresh mistral-embed-2312 vector shared across all four modes. Optional local MiniLM reranked the same scoped cosine pool before context recovery. Each combination made one separate mistral-small-latest call at temperature zero.
- **Scoring.** Each configuration used ten positive and five unsupported questions. Mean Recall@5 averages the proportion of required spans present in the five final passages for each positive. A positive needs all required spans covered without any wholly unrelated quote. A negative needs an explicit abstention. The [span key](../loan-user-agentic-python-service/evaluation/financial_windows.py) uses original clauses and VA character intervals independently of the splitter. The [offline verifier](../loan-user-agentic-python-service/evaluation/financial_report.py) checked all 60 rows, eligible choices, source quotes and links. Rebuilding the formatted answers from the saved selections reproduced all 60.
- **Timing.** Each configuration includes shared query and ranking time, optional reranking, clause selection, model and formatting. Nearest-rank p95 is the slowest of 15 observations per configuration. Setup, browser and HTTP service overhead are excluded.
- **Limits.** H01–H15 have informed development. These 60 checks cover 15 distinct questions. A perfect regression result does not establish accuracy on unseen documents or questions, or that a repeated live run will score identically.

### Reproduction

The live results correspond to [the run 8 implementation](https://github.com/ynvbalu/loan-user-chatbot/commit/5180044879f307005c63d4682510a2e015405bb7). See the [baseline identities](WEEK2_FINANCIAL_EVALUATION_BASELINE.md#usage-and-reproducibility) for the unchanged corpus, questions and index, and the [previous report](WEEK2_FINANCIAL_PREVIOUS.md#experiment-history) for runs 1–5.

**PR #58 review.** The stricter verifier reproduced the published CSV byte for byte with `python -B -m evaluation.financial_report --run 8` against the saved checkpoints. A separate local replay matched all 60 candidate rankings, including 30 MiniLM rerankings, and all 60 final shortlists. The review used stored selections. It did not repeat model generation or recover the model's original evidence groups. Future calls with the revised validator use run 9.

| Run 8 input | SHA-256 |
| --- | --- |
| Default prompt v6 | `929e8772bcbb8c59b04e8e02df1881ad6cb45fefb1cab47243d66a488db5ca42` |
| Procedure prompt v5 | `d31bc977ebe8e6acf9da48a712159b0414d662f4c585863d490c1333c645241b` |
| Five-label schema | `0dc8a88bac216509e2944e44f36d2d3c3d66cf1e2ba7b51a51f6422fbb58f305` |
| Additional instruction for restricted choices | `26de5f959f205f0817ed9f2a48451131ef06133182498c6cff097674b36fe5c3` |
