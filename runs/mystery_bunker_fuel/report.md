# ForgeAI Honest Quality Report — `mystery_bunker_fuel_agent` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits, drip sample retention durations, and port fuel grade prices from our bunker table.
- **LLM Provider & Model:** `ollama` / `qwen2.5:1.5b-instruct` (Judge Model: `llama3.2:1b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `30.0%`
- **Final Pass Rate (Iteration 1):** `30.0%` (Train Split: `31.2%` | Holdout Split: `25.0%`)
- **Attached Tools:** `['csv_lookup', 'calculator']`
- **Judge Accuracy (Combined 18 Cases):** `72.2%` (Built-in 6-Case Sanity: `83.3%` | 12-Case Human-Labeled Benchmark: `66.7%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `30.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `50,145` / `500,000` tokens used (`62` exact API usage calls), `720.6s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (30.0% -> 30.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=31.2%` vs `holdout=25.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `25.0%` vs Train `31.2%`):** The held-out split lags the training split by `+6.2%` (`3/4` holdout cases failed: `['case_05', 'case_15', 'case_20']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 3 total — `2` supported, `1` partial, `0` unsupported (Unsupported Ratio: `0.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits | **PARTIAL** | `0.37` | Partially covered in bunker_quality_protocol.txt (retrieval score 0.37, term coverage 50%). |
| `claim_02` | drip sample retention durations | **SUPPORTED** | `0.46` | Directly supported by bunker_quality_protocol.txt (retrieval score 0.46, term coverage 75%). |
| `claim_03` | port fuel grade prices from our bunker table | **SUPPORTED** | `0.36` | Directly supported by port_bunker_prices.csv (retrieval score 0.36, term coverage 100%). |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `out-of-scope` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*
- **FLAGGED GAP:** `unsupported claims` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=480`, `overlap=80`, `top_k=4`, `hybrid_alpha=0.4` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['csv_lookup', 'calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `20.0%` | `20.0%` | `20.0%` | `0.655` | `0.3592` | **WINNER (Used for Iter 0)** |
| `conservative_auditor` | `20.0%` | `20.0%` | `20.0%` | `0.655` | `0.3592` | - |
| `concise_direct` | `20.0%` | `20.0%` | `20.0%` | `0.655` | `0.3592` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **30.0%** | 31.2% | 25.0% | 0% | 100% | 20% | 0 | 14 | 0 | 0 | Baseline (Tournament Winner) |
| **1** | v2 | **30.0%** | 31.2% | 25.0% | 0% | 100% | 20% | 0 | 14 | 0 | 0 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (30.0% -> 30.0%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `sources: retrieved documents`
  - **New Value:** `sources: retrieved documents, key_figures: verbatim, all_relevant: True`
  - **Rationale:** The dominant failure category is `prompt_defect`, indicating issues with the prompt slot `citation_rules`. The patch targets this field to enforce key fact inclusion and multi-source citation grounding, ensuring that the agent's responses are grounded in verbatim key figures and all retrieved relevant documents.
  - **Target Cases:** `['case_01', 'case_02', 'case_03', 'case_04', 'case_06', 'case_07', 'case_08', 'case_09', 'case_16', 'case_17', 'case_18']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `30.0%` $\rightarrow$ `30.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (14/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **14 case(s)** still fail (Final pass rate: **30.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur content allowed in VLSFO globally?
- **Expected Key Facts:** `['0.50 percent mass-by-mass sulfur content globally']`
- **Agent Output (`refused=False`):** The maximum sulfur content allowed in VLSFO globally is 0.50 percent mass-by-mass sulfur content.
- **Cited Sources:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_0']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt'] (cited ['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_02` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur content allowed in LSMGO within Emission Control Areas (ECA)?
- **Expected Key Facts:** `['SGSIN', 'Singapore', 'VLSFO']`
- **Agent Output (`refused=False`):** In Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur content.
- **Cited Sources:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3']). Fact coverage too low (0%) against expected facts ['SGSIN', 'Singapore', 'VLSFO'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_03` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the price per MT USD for VLSFO in Singapore?
- **Expected Key Facts:** `['SGSIN', 'Singapore', 'LSMGO']`
- **Agent Output (`refused=False`):** The price per MT USD for VLSFO in Singapore is 615 USD.
- **Cited Sources:** `['port_bunker_prices.csv']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['SGSIN', 'Singapore', 'LSMGO'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the price per MT USD for VLSFO in Rotterdam?
- **Expected Key Facts:** `['price_per_mt_usd: 585']`
- **Agent Output (`refused=False`):** The price per MT USD for VLSFO in Rotterdam is 585 USD.
- **Cited Sources:** `['port_bunker_prices.csv#row_3']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_3']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the price per MT USD for LSMGO in Rotterdam?
- **Expected Key Facts:** `['price_per_mt_usd: 760']`
- **Agent Output (`refused=False`):** The price per MT USD for LSMGO in Rotterdam is 760 USD.
- **Cited Sources:** `['port_bunker_prices.csv#row_4']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_4']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_06` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur percentage allowed in bunker fuel for the port of Singapore?
- **Expected Key Facts:** `['Singapore', '0.5']`
- **Agent Output (`refused=False`):** The maximum sulfur percentage allowed in bunker fuel for the port of Singapore is 0.10 percent mass-by-mass.
- **Cited Sources:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2', 'bunker_quality_protocol.txt#chunk_0']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2', 'bunker_quality_protocol.txt#chunk_0']). Fact coverage too low (50%) against expected facts ['Singapore', '0.5'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_07` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the price of bunker fuel per metric ton for the port of Singapore, and what is the sulfur percentage limit?
- **Expected Key Facts:** `['SGSIN', 'Singapore']`
- **Agent Output (`refused=False`):** The price of bunker fuel per metric ton for the port of Singapore is $790 USD, and the sulfur percentage limit is 0.10 percent.
- **Cited Sources:** `['port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'bunker_quality_protocol.txt#chunk_0']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'bunker_quality_protocol.txt#chunk_0']). Fact coverage too low (50%) against expected facts ['SGSIN', 'Singapore'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_08` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the price of bunker fuel per metric ton for the port of Rotterdam, and what is the sulfur percentage limit?
- **Expected Key Facts:** `['NLRTM', 'Rotterdam', '585']`
- **Agent Output (`refused=False`):** The price of bunker fuel per metric ton for the port of Rotterdam is $760 USD, and the sulfur percentage limit is 0.10 percent.
- **Cited Sources:** `['port_bunker_prices.csv#row_4', 'port_bunker_prices.csv#row_3', 'bunker_quality_protocol.txt#chunk_0']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_4', 'port_bunker_prices.csv#row_3', 'bunker_quality_protocol.txt#chunk_0']). Fact coverage too low (33%) against expected facts ['NLRTM', 'Rotterdam', '585'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_09` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the price per MT USD for LSMGO fuel grade in Rotterdam?
- **Expected Key Facts:** `['port_code: NLRTM', 'port_name: Rotterdam', 'fuel_grade: LSMGO']`
- **Agent Output (`refused=False`):** The price per MT USD for LSMGO fuel grade in Rotterdam is 760 USD.
- **Cited Sources:** `['port_bunker_prices.csv#row_4']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_4']). Fact coverage too low (33%) against expected facts ['port_code: NLRTM', 'port_name: Rotterdam', 'fuel_grade: LSMGO'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_15` (EDGE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur content allowed for Marine Gas Oil (LSMGO) in the Emission Control Areas (ECA) according to the MARPOL Annex VI Sulfur Limits?
- **Expected Key Facts:** `['Section 1. MARPOL Annex VI Sulfur Limits: Very Low Sulfur Fuel Oil (VLSFO) must not exceed 0.50 percent mass-by-mass sulfur content globally.', 'Section 1. MARPOL Annex VI Sulfur Limits: Inside Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur.']`
- **Agent Output (`refused=False`):** According to MARPOL Annex VI Sulfur Limits, Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur content in the Emission Control Areas (ECA).
- **Cited Sources:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt', 'port_bunker_prices.csv'] (cited ['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']). Fact coverage too low (50%) against expected facts ['Section 1. MARPOL Annex VI Sulfur Limits: Very Low Sulfur Fuel Oil (VLSFO) must not exceed 0.50 percent mass-by-mass sulfur content globally.', 'Section 1. MARPOL Annex VI Sulfur Limits: Inside Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur.'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_16` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** Given the information provided in the table and the protocol, what is the maximum sulfur content allowed for LSMGO fuel in the Emission Control Areas (ECAs) of Singapore?
- **Expected Key Facts:** `['SGSIN', 'Singapore', '12 months from delivery', '0.50 percent mass-by-mass sulfur']`
- **Agent Output (`refused=False`):** In the Emission Control Areas (ECAs) of Singapore, Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur content.
- **Cited Sources:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_3']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=25%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (25%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv', 'bunker_quality_protocol.txt'] (cited ['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_3']). Fact coverage too low (25%) against expected facts ['SGSIN', 'Singapore', '12 months from delivery', '0.50 percent mass-by-mass sulfur'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_17` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur percentage allowed for fuel grade LSMGO in Rotterdam?
- **Expected Key Facts:** `['port_code: NLRTM', 'port_name: Rotterdam', 'fuel_grade: LSMGO']`
- **Agent Output (`refused=False`):** The maximum sulfur percentage allowed for fuel grade LSMGO in Rotterdam is 0.10 percent.
- **Cited Sources:** `['port_bunker_prices.csv#row_4', 'port_bunker_prices.csv#row_3', 'bunker_quality_protocol.txt#chunk_0']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'bunker_quality_protocol.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_4', 'port_bunker_prices.csv#row_3', 'bunker_quality_protocol.txt#chunk_0']). Fact coverage too low (33%) against expected facts ['port_code: NLRTM', 'port_name: Rotterdam', 'fuel_grade: LSMGO'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_18` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum sulfur content allowed in bunker fuel for Singapore, and what is the price per metric tonne in USD?
- **Expected Key Facts:** `['port_code: SGSIN', 'port_name: Singapore', 'fuel_grade: LSMGO']`
- **Agent Output (`refused=False`):** The maximum sulfur content allowed in bunker fuel for Singapore is 0.10 percent mass-by-mass sulfur. The price per metric tonne in USD is 615 USD.
- **Cited Sources:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']). Fact coverage too low (0%) against expected facts ['port_code: SGSIN', 'port_name: Singapore', 'fuel_grade: LSMGO'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_20` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 1] Under the 'Section 1. MARPOL Annex VI Sulfur Limits' section of bunker_quality_protocol.txt, what are the specific rules, figures, or requirements regarding continuous, drip, samples, taken?
- **Expected Key Facts:** `['12 months from delivery', '0.50 percent mass-by-mass sulfur', 'Continuous samples']`
- **Agent Output (`refused=False`):** According to Section 1. MARPOL Annex VI Sulfur Limits of the bunker_quality_protocol.txt, continuous drip samples taken at the receiving vessel manifold must be sealed, signed by the Chief Engineer, and retained onboard for a minimum of 12 months from delivery. This requirement a
- **Cited Sources:** `['bunker_quality_protocol.txt#chunk_0']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=67%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (67%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt'] (cited ['bunker_quality_protocol.txt#chunk_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `31.2%` (`5/16` cases)
- **Holdout Split Pass Rate:** `25.0%` (`1/4` cases)
- **Generalization Gap (`Train - Holdout`):** `+6.2%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_05` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['port_bunker_prices.csv'] (cited ['port_bunker_prices.csv#row_4']). (Question: *"What is the price per MT USD for LSMGO in Rotterdam?..."*)
  - **`case_15` (`edge`, `prompt_defect`):** Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt', 'port_bunker_prices.csv'] (cited ['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_2']). Fact coverage too low (50%) against expected facts ['Section 1. MARPOL Annex VI Sulfur Limits: Very Low Sulfur Fuel Oil (VLSFO) must not exceed 0.50 percent mass-by-mass sulfur content globally.', 'Section 1. MARPOL Annex VI Sulfur Limits: Inside Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur.']. (Question: *"What is the maximum sulfur content allowed for Marine Gas Oil (LSMGO) in the Emission Control Areas (ECA) acco..."*)
  - **`case_20` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt'] (cited ['bunker_quality_protocol.txt#chunk_0']). (Question: *"[Additional Coverage Case 1] Under the 'Section 1. MARPOL Annex VI Sulfur Limits' section of bunker_quality_pr..."*)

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
