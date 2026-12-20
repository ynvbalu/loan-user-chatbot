# Week 2 | Financial document retrieval and answer quality

**19 December 2026 · Final run 53/60 (88.3%) · Baseline 50/60 (83.3%)**

The three targeted questions improved from **2/12 to 11/12**. All four configurations retrieved every required source span for every answerable question. H05 still failed once because the provider returned an invalid citation. The validator rejected the response before displaying any evidence.

**Recommendation.** Retain the context fixes. Keep the existing chatbot index and ranking defaults while testing additional questions. Fixed windows plus MiniLM scored 15/15 in the final run, but the winner varied between runs. Model decisions changed even when the question and five passages stayed identical.

[Final 60 rows](financial-baseline/WEEK2_FINANCIAL_PREVIOUS.csv) · [Baseline report](WEEK2_FINANCIAL_EVALUATION_BASELINE.md) · [Original 60 rows](financial-baseline/WEEK2_FINANCIAL_RESULTS.csv) · [Questions and labels](../loan-user-agentic-python-service/evaluation/financial_holdout.py) · [Reproduction](../loan-user-agentic-python-service/README.md#financial-comparison)

## Changes and results

| Question | Baseline | Final | What changed |
| --- | ---: | ---: | --- |
| H02 · Records to retrieve | 2/4 | **4/4** | An explicit nested paragraph now reserves its governing text and short list before the five slots fill. Both required categories survived reranking. |
| H05 · Qualified lender exemption | 0/4 | **3/4** | The selector prioritizes the named list. The guard checks the requested definition reference and removes unrelated definitions and sibling references. Three responses cited exactly the governing text and requested item. Configuration D returned an invalid citation. |
| H06 · Backup center during closure | 0/4 | **4/4** | Overlapping windows now use source positions to identify consecutive numbered steps within one source, edition, section and page. The selector sees their order and must support both actions. All four answers included the primary and fallback rules. |

The [retrieval logic](../loan-user-agentic-python-service/src/rag/financial_clauses.py), [evidence guard](../loan-user-agentic-python-service/src/rag/financial_guards.py) and [selector](../loan-user-agentic-python-service/src/rag/financial_evidence.py) are shared by chat and evaluation. They use the question and verified text. The scoring labels stay outside retrieval and model inputs.

## Final scorecard

| Configuration | Baseline passes | Final passes | Mean Recall@5 | All required spans cited | Exact positives | Correct abstentions | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Fixed | 13/15 | 13/15 | 100% | 10/10 | 9/10 | 4/5 | 758 ms | 949 ms |
| B · Fixed + MiniLM | 12/15 | **15/15** | 100% | 10/10 | 10/10 | 5/5 | 1,189 ms | 1,381 ms |
| C · Semantic | 13/15 | 13/15 | 100% | 10/10 | 9/10 | 4/5 | 792 ms | 1,339 ms |
| D · Semantic + MiniLM | 12/15 | 12/15 | 100% | 8/10 | 7/10 | 5/5 | 1,181 ms | 1,803 ms |

**Paired outcomes.** Nine failures became passes. Six passes became failures. One failure persisted, and 44 passes were unchanged. Only the twelve H02, H05 and H06 shortlists changed. The other six failures occurred with the same final passages and default prompt as the baseline. These single observations cannot isolate the cause of model variability.

**Quote checks.** Of 92 displayed citations, all matched the verified text and expected source URL. Of these, 87 individually contained a complete required span. H06 A and B each included one overlapping fragment in addition to the two complete steps. H09 A, C and D each included a separate, unrelated passage. Under the original scoring rule, partial overlaps do not fail an otherwise complete answer. Extra passages entirely outside the required spans do.

### Seven remaining failures

| Cases | What happened | Next check |
| --- | --- | --- |
| H03 D | The model declined despite retrieving the governing definition and both transfer categories. | Test equivalent wording and verify each requested alternative independently. |
| H05 D | The four configurations supplied identical ordered passages. One response failed citation validation. | Evaluate constrained citation labels. Continue blocking invalid output. |
| H09 A, C, D | The correct page 17 passage came with an unrelated page 16 citation. | Check whether each extra passage supplies a distinct requested fact. |
| H12 A, C | Two malformed responses were blocked. Neither counts as a correct abstention. | Validate the missing-evidence response structure before accepting an answer. |

There were 18 correct abstentions among 20 unsupported requests and zero unsupported answers on those requests. The other two ended as validation errors. H03 D was the only false abstention on a positive question.

## Experiment history

Each implementation revision received a fresh 60-case run. The final column is incremental Mistral usage estimated at the project's configured rates. The first run includes the one-time embedding preparation. Every retest reused the same verified corpus vectors and performed 15 new query embeddings and 60 live answer checks. No scores were substituted between runs.

| Measurement | A | B | C | D | Total | Targeted | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Baseline](financial-baseline/WEEK2_FINANCIAL_RESULTS.csv) | 13 | 12 | 13 | 12 | 50/60 | 2/12 | 0.00778388 |
| [Paragraph and procedure recovery](financial-baseline/WEEK2_FINANCIAL_RETEST.csv) | 13 | 13 | 14 | 12 | 52/60 | 8/12 | 0.00560792 |
| [Sibling definition check](financial-baseline/WEEK2_FINANCIAL_REFERENCE_CHECK.csv) | 15 | 14 | 14 | 12 | 55/60 | 11/12 | 0.00195632 |
| [General v5 trial](financial-baseline/WEEK2_FINANCIAL_PROMPT_CHECK.csv) | 10 | 10 | 12 | 10 | 42/60 | 12/12 | 0.00575912 |
| [Final conditional prompt](financial-baseline/WEEK2_FINANCIAL_PREVIOUS.csv) | 13 | 15 | 13 | 12 | **53/60** | **11/12** | 0.00513530 |

The general v5 prompt produced 12 malformed responses on unsupported requests. The final implementation reserves [v5](../loan-user-agentic-python-service/src/prompts/rag/v5/financial_check.txt) for separate passages linked by the numbered procedure check. The other 56 rows use [v4](../loan-user-agentic-python-service/src/prompts/rag/v4/financial_check.txt). The prompt column records which one ran. The earlier 55/60 revision missed H06 D. The report uses the final code's observed result, including all regressions.

**Usage.** The four retests totaled 240 live answer calls and 60 live question embeddings, estimated at **$0.01845866** combined. The final batch used 76,334 input tokens, 813 output tokens and 419 query embedding tokens. Its estimated cost was $0.00509340 for chat and $0.00004190 for query embeddings. The [chat rates](../loan-user-agentic-python-service/src/config/pricing.py) account for reported cache reads. [Embedding estimates](../loan-user-agentic-python-service/evaluation/compare_financial.py) use $0.10 per million tokens. Local CPU cost is excluded. Provider billing may differ.

## Protocol and limits

- **Data.** Four verified sources include CFPB Regulation X [§ 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/30/), [§ 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/31/) and [§ 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/40/) with official interpretations from the 2023-04-19 snapshot, plus [archived VA Manual 26-3](https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf#page=16) §§ 2.05–2.06, pages 16–20, dated 2017-06-09. Public links can change. This measures evidence from these editions. No customer data, loan operations or legal applicability decisions were involved.
- **Controlled comparison.** The 67 original passages produced 89 fixed and 95 semantic windows. Both respect source, authority, section and page boundaries, a 128-token body cap and up to 24 tokens of overlap. Semantic cuts use the largest adjacent sentence embedding change in the latter half of each window. Ten passages required splitting. Only a small portion of this corpus tests boundaries.
- **Execution.** The final run lasted from 21:48:43 to 21:49:33 UTC on 19 December 2026 on macOS. Each question used one fresh mistral-embed-2312 vector across all four modes. The optional local MiniLM scorer reranked the same scoped cosine pool before context recovery. Each answer used a separate mistral-small-latest call at temperature zero. The live classifier and chatbot formatter produced cited extracts or a refusal. A malformed result was a failure. The evaluator used isolated indexes and left Qdrant untouched.
- **Scoring.** The frozen set contains ten positive and five unsupported questions. Mean Recall@5 averages coverage of the required spans in the five passages per positive. Each run uses 23 spans per configuration. A positive requires the selected quotes to cover all expected spans and no wholly unrelated quote. A negative requires an explicit abstention. The [span key](../loan-user-agentic-python-service/evaluation/financial_windows.py) uses original clauses and VA character intervals, independent of window IDs.
- **Timing.** Include each shared query and dense ranking time once per configuration, plus reranking, clause selection, the model and formatting. Nearest-rank p95 equals the maximum of 15 observations. Excludes setup, browser and HTTP service overhead. Mean MiniLM time was 403 ms for B and 400 ms for D.
- **Reproducibility.** The [evaluator](../loan-user-agentic-python-service/evaluation/financial_experiment.py) is based on [0e296cb](https://github.com/ynvbalu/loan-user-chatbot/commit/0e296cbb87e3468257b8031928b50dea0eeb7604) with the local comparison changes. Python 3.11.18, ONNX Runtime 1.23.2 and tokenizers 0.22.1 were used. See the [baseline identities](WEEK2_FINANCIAL_EVALUATION_BASELINE.md#usage-and-reproducibility) for unchanged corpus, question, v4 and window digests. The v5 prompt digest is `d31bc977ebe8e6acf9da48a712159b0414d662f4c585863d490c1333c645241b`. These are development regressions on reused questions. Test unseen wording before changing deployment defaults.
