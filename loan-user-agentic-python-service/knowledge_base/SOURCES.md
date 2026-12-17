# Financial reference register

Reviewed on 2026-12-16. The [catalog](../src/rag/financial.py) fixes the source identities, allowed local filenames, review date, edition and SHA-256 fingerprints. The separate [training manifest](manifest.json) remains the only source for training search.

| Source and edition | Local file | Selected material | Review result |
| --- | --- | --- | --- |
| [VA Manual 26-3, Revised](https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf), June 9, 2017 | `va-archive.pdf` | Chapter 2 §§ 2.05 and 2.06, PDF pages 16–20, printed pages 2-9 through 2-13 | 6 page and section excerpts. Historical Loan Guaranty procedure only. |
| [CFPB Regulation X § 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/30/) | `30.html` | Scope, exclusions, exemptions and successor provisions | 9 regulatory paragraphs and 5 interpretation paragraphs |
| [CFPB Regulation X § 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/31/) | `31.html` | Definitions used in servicing provisions | 25 regulatory paragraphs and 3 interpretation paragraphs |
| [CFPB Regulation X § 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/40/) | `40.html` | Continuity of contact | 16 regulatory paragraphs and 3 interpretation paragraphs |

## Provenance and limits

The original VA URL redirected to the KnowVA landing page during review. Use the [July 7, 2022 capture of the VA-hosted PDF](https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf). The capture date is distinct from the 2017 edition. The five selected pages were visually checked. Section 2.05 starts partway down page 16. Page 17 contains both sections. Stop before § 2.07 on page 20. Page 18 distinguishes absence length and staff roles. Preserve the discretion to request redistribution. No current VA effective period has been established.

The Bureau's version histories for [§ 1024.30](https://www.consumerfinance.gov/rules-policy/regulations/1024/versions/30/), [§ 1024.31](https://www.consumerfinance.gov/rules-policy/regulations/1024/versions/31/) and [§ 1024.40](https://www.consumerfinance.gov/rules-policy/regulations/1024/versions/40/) identified April 19, 2023 as the regulation edition at review. This is a dated reference snapshot. Confirm applicable law and effective periods before using it for a particular event. Read § 1024.40 with scope and definitions. Links to other provisions are retained where present in the paragraphs. The importer does not fetch them. Paragraph IDs identify page anchors, and interpretation headings identify their subjects. In § 1024.31 the numeric IDs for commentary on loss mitigation options and service providers do not match the adjacent definition numbers.

## Use decisions

Reviewed the [VA copyright policy](https://department.va.gov/copyright-policy/) and the [CFPB legal notices](https://www.consumerfinance.gov/privacy/website-privacy-policy/). Both distinguish agency-created material from content that may carry other rights. The review covers selected agency text. It excludes agency branding, third-party assets, navigation, scripts and linked content.

| Use | VA and CFPB decision |
| --- | --- |
| Local retention and extraction | Allowed for isolated review of the listed material. Keep files in ignored storage. |
| External embedding | Approved for the reviewed 73 inputs with Mistral. New paid runs require approval. Generation remains disabled. |
| Hosted vector database | Only vectors and citation metadata in `loan_financial_references`. No source files or passage bodies. |
| [Standalone search](../../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#search-financial-references-on-windows) | Use synthetic queries with explicit issuer scope. Live queries require approval. Resolve candidate excerpts locally. No answer generation or publication of passages. |
| [Evidence classification](../../docs/WEEK2_EVALUATION_PLAN.md#financial-retrieval-validation) | On 2026-12-17 the initial nine cases, [v2 verification, v3 M3 retest and combined nine-case run](../../docs/WEEK2_EVALUATION_PLAN.md#evidence-selection-follow-up) were separately approved for Mistral classification of up to five reviewed excerpts per question. Restrict output to evidence decisions and citation labels. MiniLM review runs locally. New live runs require separate approval. No general chat permission. |
| Redistribution in Git or public deliverables | Publish references, code and original summaries only. Keep raw files and generated passages local. |
| [Independent comparison](../../docs/WEEK2_EVALUATION_PLAN.md#independent-financial-comparison) | The 2026-12-17 approval covered a single 15-question run with up to five reviewed passages per Mistral classification. Both arms shared one search and classification per case. No new answer-generation or publication permission. |
| [Clause recovery](../../docs/WEEK2_EVALUATION_PLAN.md#financial-clause-recovery) | A separate 2026-12-17 approval covered 15 query embeddings, 15 scoped read-only searches and 15 evidence classifications with up to five reviewed passages each. Ranking replay and subsequent MiniLM review ran locally. Further live runs require approval. |
| [Live verification](../../docs/WEEK2_EVALUATION_PLAN.md#live-clause-recovery-verification) | Separately approved on 2026-12-17 for one 15-case rerun with up to five reviewed passages per classification. No new permission for answer generation, publication or repeat calls. |
| [Evidence safeguards](../../docs/WEEK2_EVALUATION_PLAN.md#financial-evidence-safeguards) | Separately approved on 2026-12-17 for one repeat of the same 15 synthetic cases. Up to 15 Mistral query embeddings, 15 read-only Qdrant searches and 15 Mistral checks of up to five reviewed passages each. No retries, answers or writes. |
| [Independent validation](../../docs/WEEK2_EVALUATION_PLAN.md#independent-financial-validation) | Approved 2026-12-17 for one run of I01–I15 with up to 15 Mistral embeddings, 15 read-only Qdrant searches and 15 Mistral evidence checks on up to five reviewed passages each. No retries, generated answers or writes. |

These are project decisions. Neither a regulatory provision nor historical VA practice establishes internal officer capacity, proves current availability or authorizes a loan transfer.

The [local intake](../../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#review-financial-sources-on-windows) and [chunking](../../docs/WEEK2_KNOWLEDGE_BASE_PLAN.md#chunk-financial-passages-on-windows) artifacts retain their local-review label. The [financial indexer](../src/rag/financial_index.py) checks a separate SHA-256 fingerprint covering the exact 12 historical VA and 61 CFPB chunks including citations. Changed material requires new review.
