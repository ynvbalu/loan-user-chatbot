# Financial document intelligence | Week 2 baseline

**19 December 2026 · 60 live answer checks · 15 distinct questions · 4 configurations**

**Recommendation.** Keep MiniLM reranking off for this financial workflow. Fixed windows with cosine retrieval covered the most required evidence at 95% mean Recall@5. Fixed and semantic windows each passed 13 of 15 questions without reranking. Both fell to 12 with reranking. The existing section-aware chatbot was outside this experiment and remains unchanged.

[60 scored rows](financial-baseline/WEEK2_FINANCIAL_RESULTS.csv) · [Frozen questions and locations](../loan-user-agentic-python-service/evaluation/financial_holdout.py) · [Reproduction guide](../loan-user-agentic-python-service/README.md#financial-comparison) · [Protocol](WEEK2_EVALUATION_PLAN.md#financial-chunking-and-reranking)

## Results

A loan operations user selects a source and asks a servicing question. The answer quotes the selected passages with their editions and locations, or declines when evidence is insufficient. Each configuration faced ten answerable questions with 23 required evidence spans and five unsupported requests.

| Mode | Body boundaries | MiniLM | Mean Recall@5 | All spans retrieved | All spans cited | Exact positives | Correct refusals | Total passes |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Fixed | Off | 95% | 9/10 | 9/10 | 8/10 | 5/5 | 13/15 |
| B | Fixed | On | 85% | 8/10 | 7/10 | 7/10 | 5/5 | 12/15 |
| C | Semantic | Off | 90% | 9/10 | 9/10 | 8/10 | 5/5 | 13/15 |
| D | Semantic | On | 85% | 8/10 | 7/10 | 7/10 | 5/5 | 12/15 |

| Mode | Spans retrieved | Spans cited | Mean cited coverage | Direct citations | False refusals | Median | p95 | Mean reranker time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 22/23 | 22/23 | 95% | 22/23 | 0 | 801 ms | 1,242 ms | 0 ms |
| B | 19/23 | 18/23 | 80% | 18/19 | 1 | 1,093 ms | 1,810 ms | 354 ms |
| C | 21/23 | 21/23 | 90% | 21/22 | 1 | 775 ms | 1,343 ms | 0 ms |
| D | 19/23 | 18/23 | 80% | 18/20 | 1 | 1,108 ms | 1,859 ms | 361 ms |

**Quote fidelity and relevance.** All 84 displayed quotes matched their reviewed source text and edition-specific metadata, including the expected catalog link. Of these, 79 contained at least one complete required span. The other five include four additional mortgage-loan definitions on H05 and a partial, overlapping passage on H06. Exact text reproduction alone cannot establish a complete answer. We did not assess legal applicability or free-form generation.

## Where the configurations diverged

| Question | A | B | C | D | Diagnosis |
| --- | --- | --- | --- | --- | --- |
| H02 · Records to retrieve | Pass | Refused | Pass | Refused | Reranking pushed a required child from rank 3 to 7. With no relevant child in the protected top three, clause recovery missed all three required spans. |
| H05 · Qualified lender exemption | Extra citation | Missing + extra | Extra citation | Missing + extra | All four retrieved both required spans. Every answer added the mortgage-loan definition. B and D also dropped the qualified lender clause despite its first-place rank. |
| H06 · Archived VA backup center | Partial | Partial | Refused | Partial | The fallback procedure fell outside the five passages in every mode. D moved the primary rule from 7 to 4, but moved the fallback from 13 to 17. It returned an incomplete answer. |

H01, H03, H04 and H07–H10 passed in every configuration. H11–H15 produced 20 correct abstentions across the four modes. There were no provider errors or invalid responses. The most important next check is to retrieve adjacent VA provisions and require both parts of H06 before displaying an answer. Separately, test protection of explicit section matches for H02 and removal of unsupported extras for H05 on fresh wording.

## What ran

- **Data.** The project verified four pinned sources before embedding. The CFPB Regulation X snapshot dated 2023-04-19 covers [§ 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/30/), [§ 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/31/) and [§ 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/40/) plus official interpretations. [Archived VA Manual 26-3](https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf#page=16) covers §§ 2.05–2.06, pages 16–20, edition 2017-06-09. The links may show different editions today.
- **Splitting.** Reconstruct 67 passages from the reviewed snapshot. Keep anchors, authority, edition and PDF page boundaries. Use a 128-token body cap and up to 24 tokens of overlap with o200k_base. Fixed windows fill the budget. Semantic windows end at the largest adjacent sentence embedding cosine distance in the latter half of the window, with a fixed cut when no break fits. The smaller cap tests more boundaries than the chatbot's production setting. Ten original passages needed splitting, yielding 89 fixed and 95 semantic chunks.
- **Retrieval.** Build two isolated, in-memory cosine indexes using live mistral-embed-2312 vectors. Share identical inputs and one live query vector per question. Filter to the requested authority before ranking, defaulting unqualified CFPB requests to regulation and VA to historical. All eligible candidates fit under the depth limit of 64. B and D rerank the same pools as A and C with the pinned [MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a) on CPU before [clause recovery](../loan-user-agentic-python-service/src/rag/financial_clauses.py). The older MiniLM post-selection check was disabled.
- **Answer checks.** Rotate configuration order by question. Run one live mistral-small-latest request per configuration and question at temperature zero. Use the [v4 evidence selector](../loan-user-agentic-python-service/src/rag/financial_evidence.py), contact and dependency checks and [chat formatter](../loan-user-agentic-python-service/src/core/financial_chat.py). Reference answers remain local. No user records, loan operations, remote index updates or browser timings enter this evaluation.
- **Scoring.** Mean Recall@5 averages the fraction of required spans in the final five passages over the ten positive questions. Mean cited coverage uses the displayed evidence. A positive passes when its selected quotes together cover all required spans and no quote lies wholly outside the key. Count a direct citation only when a single quote contains a complete required span. A negative passes only on explicit abstention. The VA key uses half-open character intervals within the section and page. Page 19 uses [1811, 2019) and [2164, 2295) for H06. Page 17 uses [0, 143) for H09. This permits different window offsets to cover the same fact.
- **Timing.** Each row includes its shared query and dense ranking durations once, plus optional CPU reranking, clause recovery, model call, validation and formatting. The nearest-rank p95 is the maximum of 15 cases. These are evaluator timings on macOS, excluding corpus preparation, model loading, Qdrant, HTTP service and UI overhead.
- **Scope.** This reused regression set has informed previous work. All 50 regulation clauses fit under the body cap, so those questions offer little evidence about splitter choice. One observation per combination cannot establish statistical significance. The results are separate from the historical 15/15 evidence checks and the planned 30-question policy evaluation. Use the same protocol on more long passages and unseen questions before changing the chatbot.

## Usage and reproducibility

| Stage | Reported tokens | Estimated USD |
| --- | ---: | ---: |
| Sentence embeddings | 3,595 | 0.00035950 |
| 126 distinct index inputs | 16,358 | 0.00163580 |
| 15 shared question embeddings | 419 | 0.00004190 |
| 60 chat requests | 76,276 input + 785 output | 0.00574668 |
| **Total** | **97,433** | **0.00778388** |

Estimates use the [project's chat rates](../loan-user-agentic-python-service/src/config/pricing.py) including reported cache reads and [embedding rate](../loan-user-agentic-python-service/evaluation/compare_financial.py) of $0.10 per million tokens. Excludes local compute. Provider billing may differ. Count the shared question tokens once per question. CSV rows repeat them to show each configuration's input size.

In the CSV, the five sent locations are in final order. Dense and reranked positions correspond to those five entries. Offsets follow the anchor or PDF page. The selected list preserves evidence order before the chat formatter sorts citations for display. Missing locations refer to the original answer key.

Run time was 2026-12-19 21:31:24–21:32:12 UTC on macOS, Python 3.11.18, ONNX Runtime 1.23.2 and tokenizers 0.22.1. The evaluator was built on [PR #57 merge 0e296cb](https://github.com/ynvbalu/loan-user-chatbot/commit/0e296cbb87e3468257b8031928b50dea0eeb7604). The model alias can change over time. Reproduction requires the [comparison code](../loan-user-agentic-python-service/evaluation/financial_experiment.py) in this branch.

| SHA-256 identity | Digest |
| --- | --- |
| Reviewed corpus | `a44fd0665d7dd795db0d580b965aad684aa6b8a97b34cf89659c93ff8ca48582` |
| Question set and labels | `5734aca9acc5dc0dd9f00f362924cd0de9a0dd784ef1f7253d618f94763080f1` |
| v4 prompt | `d7f7020c23e1449188fab53817fad2bfc1aee7629dfb69385499d6dc04450d20` |
| Experimental windows | `141f52f2f34e5e281988ad8b65b6fd3990212e261fa16e14ee68f5c8d5d532fd` |
