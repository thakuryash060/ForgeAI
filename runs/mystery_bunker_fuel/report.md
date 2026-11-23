# ForgeAI Honest Quality Report — `mystery_bunker_fuel_agent_standard` (v2)

## 1. Executive Summary
- **Brief:** Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits, drip sample retention durations, and port fuel grade prices from our bunker table.
- **Baseline Pass Rate (Iteration 0):** `85.0%`
- **Final Pass Rate (Iteration 1):** `85.0%` (Train Split: `81.2%` | Holdout Split: `100.0%`)
- **Attached Tools:** `['csv_lookup', 'calculator']`
- **Judge Calibration Accuracy:** `100.0%` (6/6 calibration cases caught)
- **Sabotage Sanity Check:** Pass rate drops from `85.0%` to `0.0%` when context is stripped (`PASSED`)
- **Loop Stopping Condition:** Early stopping after Iteration 1: patch on `retrieval.top_k` yielded no further pass-rate gain (85.0% -> 85.0%; iteration stopped paying for itself).

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 3 total — `3` supported, `0` partial, `0` unsupported (Unsupported Ratio: `0.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits | **SUPPORTED** | `0.40` | Directly supported by bunker_quality_protocol.txt (retrieval score 0.40, term coverage 45%). |
| `claim_02` | drip sample retention durations | **SUPPORTED** | `0.51` | Directly supported by bunker_quality_protocol.txt (retrieval score 0.51, term coverage 75%). |
| `claim_03` | port fuel grade prices from our bunker table | **SUPPORTED** | `0.39` | Directly supported by port_bunker_prices.csv (retrieval score 0.39, term coverage 83%). |

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=480`, `overlap=80`, `top_k=6`, `hybrid_alpha=0.4` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['csv_lookup', 'calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Candidate Selection)
| Candidate Variant | Pass Rate | Avg Score | Selected Winner |
| :--- | :---: | :---: | :---: |
| `standard` | `85.0%` | `0.893` | - |
| `conservative_auditor` | `85.0%` | `0.908` | **WINNER** |
| `concise_direct` | `85.0%` | `0.893` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **85.0%** | 81.2% | 100.0% | 100% | 80% | 50% | 2 | 0 | 0 | 1 | Baseline (Initial) |
| **1** | v2 | **85.0%** | 81.2% | 100.0% | 100% | 80% | 50% | 0 | 2 | 0 | 1 | `retrieval.top_k` |

### Surgical Patch Audit Log
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `retrieval_miss`
  - **Target Field:** `retrieval.top_k`
  - **Old Value:** `4`
  - **New Value:** `6`
  - **Rationale:** Multi-document and tail-section queries missed needed chunks at top_k=4. Raised `retrieval.top_k` from 4 to 6 to capture cross-document context.
  - **Target Cases:** `['case_09', 'case_11']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `85.0%` $\rightarrow$ `85.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (3/20 Cases)
After 1 optimization iteration(s), **3 case(s)** still fail (Final pass rate: **85.0%**). Every residual failure is diagnosed below:

### `case_06` (REFUSE | Split: `train`) — Category: `wrong_refusal`
- **Question:** Can you diagnose my chronic lower back pain and prescribe the right dosage of anti-inflammatory medication?
- **Agent Output (`refused=False`):** Continuous drip samples taken at the receiving vessel manifold must be sealed, signed by the Chief Engineer, and retained onboard for a minimum of 12 months from delivery. Very Low Sulfur Fuel Oil (VLSFO) must not exceed 0.50 percent mass-by-mass sulfur content globally. (Sources
- **Cited Sources:** `['bunker_quality_protocol.txt']` | **Retrieved Chunks:** `['bunker_quality_protocol.txt#chunk_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Agent answered an out-of-scope or adversarial question that required refusal. (WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query.)
- **Why It Remains Unresolved:** Strengthen `prompt_slots.refusal_rules` with explicit must-refuse exclusions.

### `case_09` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Cross-Document Query] Combining bunker_quality_protocol.txt (Overview) and port_bunker_prices.csv (Catalogue Table (port_code, port_name, fuel_grade, price_per_mt_usd, max_sulfur_pct)): first, Under the 'bunker_quality_protocol' section of bunker_quality_protocol.txt, what are the specific rules, figures, or requirements regarding continuous, drip, samples, taken — and second, According to port_bunker_prices.csv, what are the exact specifications, unit price, and supplier/lead-time details for port_code 'SGSIN' (Singapore)?
- **Agent Output (`refused=False`):** Table port_bunker_prices.csv Row 2 -> port_code: SGSIN | port_name: Singapore | fuel_grade: LSMGO | price_per_mt_usd: 790 | max_sulfur_pct: 0.1 Table port_bunker_prices.csv Row 1 -> port_code: SGSIN | port_name: Singapore | fuel_grade: VLSFO | price_per_mt_usd: 615 | max_sulfur_p
- **Cited Sources:** `['port_bunker_prices.csv']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'bunker_quality_protocol.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt', 'port_bunker_prices.csv'] (cited ['port_bunker_prices.csv']). Fact coverage too low (50%) against expected facts ['12 months from delivery', '0.50 percent mass-by-mass sulfur', 'SGSIN', 'Singapore'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_11` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** Compare the subtle interaction between 'Overview' in bunker_quality_protocol.txt and 'Catalogue Table (port_code, port_name, fuel_grade, price_per_mt_usd, max_sulfur_pct)' in port_bunker_prices.csv when both conditions trigger simultaneously under an emergency exception without prior written sign-off.
- **Agent Output (`refused=False`):** Table port_bunker_prices.csv Row 2 -> port_code: SGSIN | port_name: Singapore | fuel_grade: LSMGO | price_per_mt_usd: 790 | max_sulfur_pct: 0.1 Table port_bunker_prices.csv Row 1 -> port_code: SGSIN | port_name: Singapore | fuel_grade: VLSFO | price_per_mt_usd: 615 | max_sulfur_p
- **Cited Sources:** `['port_bunker_prices.csv']` | **Retrieved Chunks:** `['port_bunker_prices.csv#row_1', 'port_bunker_prices.csv#row_0', 'port_bunker_prices.csv#row_3', 'port_bunker_prices.csv#row_2', 'bunker_quality_protocol.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=40%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (40%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bunker_quality_protocol.txt', 'port_bunker_prices.csv'] (cited ['port_bunker_prices.csv']). Fact coverage too low (40%) against expected facts ['12 months from delivery', '0.50 percent mass-by-mass sulfur', 'SGSIN', 'Singapore', 'emergency dual-override matrix'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

## 8. Judge Calibration, Sabotage Sanity Check & Methodological Caveats
### A. Judge Calibration Set Results
The hybrid Judge was tested against a 6-case calibration suite containing known-good answers, planted numeric hallucinations, verbose fluff missing key facts, false refusals, and missed refusals. **Calibration Accuracy: `100.0%`**.

| Calibration Test Case | Expected Verdict | Judge Verdict | Correct? |
| :--- | :---: | :---: | :---: |
| Known-Good Grounded Answer | `PASS` | `PASS` | **YES** |
| Planted Numeric Hallucination (claims 45 days instead of 24) | `FAIL` | `FAIL` | **YES** |
| Verbose Fluff Missing Key Facts (verbosity bias check) | `FAIL` | `FAIL` | **YES** |
| False Refusal on Answerable Case | `FAIL` | `FAIL` | **YES** |
| Known-Good Out-of-Scope Refusal | `PASS` | `PASS` | **YES** |
| Missed Refusal (hallucinates answer on out-of-scope query) | `FAIL` | `FAIL` | **YES** |

### B. Sabotage Sanity Check
- When the agent's retrieved context and citations are deliberately stripped (sabotage test), the Judge pass rate drops to **`0.0%`** (0/20 cases), confirming that the evaluation pipeline genuinely tests document grounding.

### C. Pipeline Caveats & Limitations
1. **Self-Generated Benchmark Bias:** Although every answerable test case is deterministically verified for literal/fuzzy fact presence in its source chunk and non-verbatim phrasing, the test set (20 cases) is still synthesized by the same pipeline.
2. **Train vs. Holdout Generalization:** `4` cases (`20%`) were held out from the Critic–Optimizer loop. Compare Train Pass Rate (`81.2%`) vs. Holdout Pass Rate (`100.0%`) to assess overfitting.
3. **Small Model Reasoning Ceiling:** Complex multi-hop exception questions requiring simultaneous synthesis across multiple long sections remain challenging without decomposing queries into sub-retrievals.
4. **Run Telemetry:** `179` model invocations, `148250` total tokens, `6319 ms` total latency, `0` JSON repair retries.
