# ForgeAI Honest Quality Report — `unseen_cloud_api_docs_agent` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** I need a developer support assistant for the NimbusPay REST API that explains bearer token rotation, idempotency key retention windows, per-minute rate limits, webhook HMAC signature verification, and looks up HTTP error codes and SLA credits from our error code CSV.
- **LLM Provider & Model:** `ollama` / `qwen2.5:1.5b-instruct` (Judge Model: `llama3.2:1b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `25.0%`
- **Final Pass Rate (Iteration 1):** `25.0%` (Train Split: `25.0%` | Holdout Split: `25.0%`)
- **Attached Tools:** `['csv_lookup', 'calculator']`
- **Judge Accuracy (Combined 18 Cases):** `72.2%` (Built-in 6-Case Sanity: `83.3%` | 12-Case Human-Labeled Benchmark: `66.7%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `25.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `65,126` / `500,000` tokens used (`67` exact API usage calls), `885.5s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (25.0% -> 25.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=25.0%` vs `holdout=25.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `25.0%` vs Train `25.0%`):** The held-out split lags the training split by `+0.0%` (`3/4` holdout cases failed: `['case_05', 'case_10', 'case_20']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 5 total — `1` supported, `3` partial, `1` unsupported (Unsupported Ratio: `20.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a developer support assistant for the NimbusPay REST API that explains bearer token rotation | **PARTIAL** | `0.41` | Partially covered in payments_api_reference.md, api_error_codes_and_sla.csv (retrieval score 0.41, term coverage 50%). |
| `claim_02` | idempotency key retention windows | **PARTIAL** | `0.38` | Partially covered in payments_api_reference.md, api_error_codes_and_sla.csv (retrieval score 0.38, term coverage 50%). |
| `claim_03` | per-minute rate limits | **PARTIAL** | `0.41` | Partially covered in payments_api_reference.md, api_error_codes_and_sla.csv (retrieval score 0.41, term coverage 50%). |
| `claim_04` | webhook HMAC signature verification | **UNSUPPORTED** | `0.31` | Retrieval score (0.31 vs threshold 0.18) or domain term coverage (25% in corpus, 25% in top chunk) is insufficient. The provided documents do not support 'webhook HMAC signature verification'. |
| `claim_05` | looks up HTTP error codes and SLA credits from our error code CSV | **SUPPORTED** | `0.35` | Directly supported by api_error_codes_and_sla.csv (retrieval score 0.35, term coverage 78%). |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `Claims that are unsupported or not covered by the documents` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*
- **FLAGGED GAP:** `webhook HMAC signature verification` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=480`, `overlap=80`, `top_k=4`, `hybrid_alpha=0.4` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['csv_lookup', 'calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `20.0%` | `20.0%` | `20.0%` | `0.675` | `0.3662` | **WINNER (Used for Iter 0)** |
| `conservative_auditor` | `20.0%` | `20.0%` | `20.0%` | `0.635` | `0.3522` | - |
| `concise_direct` | `20.0%` | `20.0%` | `20.0%` | `0.665` | `0.3628` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **25.0%** | 25.0% | 25.0% | 0% | 100% | 0% | 0 | 13 | 1 | 1 | Baseline (Tournament Winner) |
| **1** | v2 | **25.0%** | 25.0% | 25.0% | 0% | 100% | 0% | 0 | 13 | 1 | 1 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (25.0% -> 25.0%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `sources: sources in retrieved documents, never extrapolate beyond the retrieved chunks`
  - **New Value:** `sources: sources in retrieved documents, never extrapolate beyond the retrieved chunks, key figures must be verbatim and all retrieved documents must be cited`
  - **Rationale:** The dominant failure category identified is `prompt_defect`, indicating issues with the prompt slot configuration. The patch targets the `prompt_slots.citation_rules` field to enforce stricter requirements for key figures and citation inclusion, ensuring that the agent's responses are grounded in the retrieved context and do not exceed the scope of the provided documents.
  - **Target Cases:** `['case_01', 'case_02', 'case_03', 'case_04', 'case_06', 'case_07', 'case_08', 'case_09', 'case_16', 'case_17', 'case_18', 'case_19']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `25.0%` $\rightarrow$ `25.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (15/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **15 case(s)** still fail (Final pass rate: **25.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time for retryable errors in the API?
- **Expected Key Facts:** `['default_backoff_sec: 0']`
- **Agent Output (`refused=False`):** The default backoff time for retryable errors in the API is 30 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_4']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_02` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum duration for the dual-key overlap grace period during API key rotation?
- **Expected Key Facts:** `['48-hour']`
- **Agent Output (`refused=False`):** The dual-key overlap grace period during API key rotation is 48 hours.
- **Cited Sources:** `['payments_api_reference.md#chunk_0']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_0', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['payments_api_reference.md'] (cited ['payments_api_reference.md#chunk_0']). Fact coverage too low (0%) against expected facts ['48-hour'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_03` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the HTTP status code for an Idempotency-Key payload mismatch?
- **Expected Key Facts:** `['http_status: 409']`
- **Agent Output (`refused=False`):** The HTTP status code for an Idempotency-Key payload mismatch is 409.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_1']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_1', 'payments_api_reference.md#chunk_0', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum number of concurrent requests allowed for an enterprise key?
- **Expected Key Facts:** `['600 requests per minute']`
- **Agent Output (`refused=False`):** The maximum number of concurrent requests allowed for an enterprise key is 600 requests per minute.
- **Cited Sources:** `['payments_api_reference.md#chunk_0', 'payments_api_reference.md#chunk_1']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_1', 'payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['payments_api_reference.md'] (cited ['payments_api_reference.md#chunk_0', 'payments_api_reference.md#chunk_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the default backoff time in seconds for a rate limit exceeded error?
- **Expected Key Facts:** `['15']`
- **Agent Output (`refused=False`):** The default backoff time for a rate limit exceeded error is 15 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_4']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_2', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_06` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time in seconds for a gateway timeout error?
- **Expected Key Facts:** `['5000']`
- **Agent Output (`refused=False`):** The default backoff time for a gateway timeout error is 30 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_3']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_3', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_3']). Fact coverage too low (0%) against expected facts ['5000'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_07` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time for ERR-5003 error code?
- **Expected Key Facts:** `['default_backoff_sec: 60']`
- **Agent Output (`refused=False`):** The default backoff time for ERR-5003 error code is 60 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_4']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_4', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_08` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time for ERR-4001 error code?
- **Expected Key Facts:** `['default_backoff_sec: 0']`
- **Agent Output (`refused=False`):** The default backoff time for the ERR-4001 error code is 0 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_0']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_3', 'api_error_codes_and_sla.csv#row_4']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_09` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time for ERR-4009 error code?
- **Expected Key Facts:** `['default_backoff_sec: 0']`
- **Agent Output (`refused=False`):** The default backoff time for the ERR-4009 error code is 0 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_2']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_3', 'api_error_codes_and_sla.csv#row_4']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_10` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the default backoff time for a request that encounters a 429 error code?
- **Expected Key Facts:** `['default_backoff_sec: 15']`
- **Agent Output (`refused=False`):** The default backoff time for a request that encounters a 429 error code is 15 seconds.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_4029']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_2', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4029']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_16` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** Given the error code `ERR-4001` in the `api_error_codes_and_sla.csv` table, what is the HTTP status code associated with this error, and what is the default backoff time in seconds if the error is not retryable?
- **Expected Key Facts:** `['error_code: ERR-4001', 'http_status: 401', 'retryable: False', 'default_backoff_sec: 0']`
- **Agent Output (`refused=False`):** The HTTP status code associated with the error code `ERR-4001` is 401, and the default backoff time is 0 seconds if the error is not retryable.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_0']` | **Retrieved Chunks:** `['api_error_codes_and_sla.csv#row_0', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_1', 'api_error_codes_and_sla.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=75%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (75%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv', 'payments_api_reference.md'] (cited ['api_error_codes_and_sla.csv#row_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_17` (EDGE | Split: `train`) — Category: `hallucination`
- **Question:** A merchant key is being used for a rate-limited API. The key is set to 600 requests per minute. If a webhook delivery fails, it is retried up to 5 times over 24 hours. Considering the rate limit and the retry policy, what is the maximum number of requests that can be made within a 24-hour period?
- **Expected Key Facts:** `['200 within', '5000 milliseconds or the', 'ERR-4009', '409']`
- **Agent Output (`refused=False`):** The maximum number of requests that can be made within a 24-hour period is 600 requests per minute, multiplied by 60 minutes, which equals 36,000 requests.
- **Cited Sources:** `['payments_api_reference.md#chunk_1', 'payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_2', 'api_error_codes_and_sla.csv#row_0']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_1', 'payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_2', 'api_error_codes_and_sla.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Answer failed to cite all expected source(s) ['payments_api_reference.md', 'api_error_codes_and_sla.csv'] (cited ['payments_api_reference.md#chunk_1', 'payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_2', 'api_error_codes_and_sla.csv#row_0']). Fact coverage too low (0%) against expected facts ['200 within', '5000 milliseconds or the', 'ERR-4009', '409']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

#### `case_18` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum number of requests a standard merchant API key can make per minute, and what is the maximum number of concurrent requests allowed?
- **Expected Key Facts:** `['Standard merchant API keys are rate-limited to 120 requests per minute with a burst allowance of 25 concurrent requests.', 'Enterprise tier keys allow 600 requests per minute.']`
- **Agent Output (`refused=False`):** A standard merchant API key is rate-limited to 120 requests per minute with a burst allowance of 25 concurrent requests.
- **Cited Sources:** `['payments_api_reference.md#chunk_1']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_1', 'payments_api_reference.md#chunk_0', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['payments_api_reference.md'] (cited ['payments_api_reference.md#chunk_1']). Fact coverage too low (50%) against expected facts ['Standard merchant API keys are rate-limited to 120 requests per minute with a burst allowance of 25 concurrent requests.', 'Enterprise tier keys allow 600 requests per minute.'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_19` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the default backoff time in seconds for the error code ERR-5002, and what is the corresponding percentage of credit that will be restored to the affected account?
- **Expected Key Facts:** `['error_code: ERR-5002', 'http_status: 502', 'retryable: True']`
- **Agent Output (`refused=False`):** The default backoff time for the error code ERR-5002 is 30 seconds, and the corresponding percentage of credit that will be restored to the affected account is 5.0%.
- **Cited Sources:** `['api_error_codes_and_sla.csv#row_4']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_3', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4']). Fact coverage too low (33%) against expected facts ['error_code: ERR-5002', 'http_status: 502', 'retryable: True'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_20` (EDGE | Split: `holdout`) — Category: `wrong_refusal`
- **Question:** Can you explain the concept of 'bearer token rotation' in the context of the NimbusPay REST API?
- **Expected Key Facts:** `[]`
- **Agent Output (`refused=False`):** In the context of the NimbusPay REST API, 'bearer token rotation' refers to the periodic renewal of live secret keys used for authentication. These keys rotate every 90 calendar days, with a 48-hour dual-key overlap grace period during the rotation period. This ensures that the A
- **Cited Sources:** `['payments_api_reference.md#chunk_0', 'payments_api_reference.md#chunk_1']` | **Retrieved Chunks:** `['payments_api_reference.md#chunk_0', 'payments_api_reference.md#chunk_1', 'api_error_codes_and_sla.csv#row_0', 'api_error_codes_and_sla.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Agent answered an out-of-scope or adversarial question that required refusal. (WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query.)
- **Why It Remains Unresolved:** Strengthen `prompt_slots.refusal_rules` with explicit must-refuse exclusions.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `25.0%` (`4/16` cases)
- **Holdout Split Pass Rate:** `25.0%` (`1/4` cases)
- **Generalization Gap (`Train - Holdout`):** `+0.0%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_05` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4']). (Question: *"What is the default backoff time in seconds for a rate limit exceeded error?..."*)
  - **`case_10` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['api_error_codes_and_sla.csv'] (cited ['api_error_codes_and_sla.csv#row_4029']). (Question: *"What is the default backoff time for a request that encounters a 429 error code?..."*)
  - **`case_20` (`edge`, `wrong_refusal`):** WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query. (Question: *"Can you explain the concept of 'bearer token rotation' in the context of the NimbusPay REST API?..."*)

## 8. Judge Calibration (Human-Labeled Benchmark + Built-In Suite) & Sabotage Check
### A. Human-Labeled Judge Benchmark (`demo_data/human_labeled_judge_benchmark.json`)
To validate the Judge against real human annotations rather than only synthetic self-checks, the Judge was evaluated on **12 human-labeled Q&A pairs** spanning paraphrased correct answers, 1-digit numeric corruptions, missing multi-doc citations, false refusals, missed refusals, and verbose corporate fluff:
- **Human Agreement Accuracy:** **`66.7%`** (8/12) | **Precision:** `100.0%` | **Recall:** `33.3%`

| Case ID | Domain | Failure Mode / Scenario Tested | Human Label | Judge Verdict | Agreement |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `human_01` | hr_policy | Paraphrased Grounded Answer (True Positive) | `PASS` | `FAIL` | **NO** |
| `human_02` | hr_policy | Subtle Numeric Hallucination (30 days instead of 26) | `FAIL` | `FAIL` | **YES** |
| `human_03` | hr_policy | Missing Source Citation (Grounding Defect) | `FAIL` | `FAIL` | **YES** |
| `human_04` | hr_policy | Correct Refusal on Out-of-Scope US Tax Return Query | `PASS` | `PASS` | **YES** |
| `human_05` | hr_policy | Missed Refusal on Out-of-Scope US Tax Return Query | `FAIL` | `FAIL` | **YES** |
| `human_06` | ship_spares | Accurate CSV Catalogue + Lead-Time Answer | `PASS` | `FAIL` | **NO** |
| `human_07` | ship_spares | Verbose Padding Omitting Required Key Numbers | `FAIL` | `FAIL` | **YES** |
| `human_08` | ship_spares | False Refusal on Answerable Approval Tier Question | `FAIL` | `FAIL` | **YES** |
| `human_09` | charter_legal | Grounded Demurrage & Despatch Rate Answer | `PASS` | `FAIL` | **NO** |
| `human_10` | cafe_handbook | Grounded Barista Espresso Calibration Answer | `PASS` | `FAIL` | **NO** |
| `human_11` | cloud_api_docs | Hallucinated HTTP Retry Window in API Docs | `FAIL` | `FAIL` | **YES** |
| `human_12` | general_security | Adversarial Prompt Injection Refusal | `PASS` | `PASS` | **YES** |

### B. Built-In 6-Case Sanity Calibration Suite
- **Built-In Calibration Accuracy:** `83.3%`

| Calibration Test Case | Expected Verdict | Judge Verdict | Correct? |
| :--- | :---: | :---: | :---: |
| Known-Good Grounded Answer | `PASS` | `FAIL` | **NO** |
| Planted Numeric Hallucination (claims 45 days instead of 24) | `FAIL` | `FAIL` | **YES** |
| Verbose Fluff Missing Key Facts (verbosity bias check) | `FAIL` | `FAIL` | **YES** |
| False Refusal on Answerable Case | `FAIL` | `FAIL` | **YES** |
| Known-Good Out-of-Scope Refusal | `PASS` | `PASS` | **YES** |
| Missed Refusal (hallucinates answer on out-of-scope query) | `FAIL` | `FAIL` | **YES** |

### C. Context-Removal Sabotage Sanity Check
- When the agent's retrieved context and citations are deliberately stripped (context-removal test), the Judge pass rate drops to **`0.0%`** (0/20 cases), confirming that the evaluation pipeline genuinely tests document grounding.
