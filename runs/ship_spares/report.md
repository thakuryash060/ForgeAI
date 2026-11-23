# ForgeAI Honest Quality Report — `ship_spares_procurement_assistant_standard` (v3)

## 1. Executive Summary
- **Brief:** I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV, calculates multi-unit order totals and supplier volume discounts, checks lead times and late-delivery penalties, and enforces our monetary procurement approval tiers.
- **Baseline Pass Rate (Iteration 0):** `71.4%`
- **Final Pass Rate (Iteration 2):** `76.2%` (Train Split: `76.5%` | Holdout Split: `75.0%`)
- **Attached Tools:** `['csv_lookup', 'calculator']`
- **Judge Calibration Accuracy:** `100.0%` (6/6 calibration cases caught)
- **Sabotage Sanity Check:** Pass rate drops from `76.2%` to `0.0%` when context is stripped (`PASSED`)
- **Loop Stopping Condition:** Early stopping after Iteration 2: patch on `retrieval.top_k` yielded no further pass-rate gain (76.2% -> 76.2%; iteration stopped paying for itself).

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 4 total — `3` supported, `1` partial, `0` unsupported (Unsupported Ratio: `0.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV | **SUPPORTED** | `0.43` | Directly supported by vessel_procurement_approval_matrix.pdf (retrieval score 0.43, term coverage 62%). |
| `claim_02` | calculates multi-unit order totals and supplier volume discounts | **SUPPORTED** | `0.49` | Directly supported by supplier_terms_and_discounts.pdf (retrieval score 0.49, term coverage 57%). |
| `claim_03` | checks lead times and late-delivery penalties | **PARTIAL** | `0.19` | Partially covered in supplier_terms_and_discounts.pdf (retrieval score 0.19, term coverage 20%). |
| `claim_04` | enforces our monetary procurement approval tiers | **SUPPORTED** | `0.56` | Directly supported by vessel_procurement_approval_matrix.pdf (retrieval score 0.56, term coverage 67%). |

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=480`, `overlap=80`, `top_k=6`, `hybrid_alpha=0.4` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['csv_lookup', 'calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Candidate Selection)
| Candidate Variant | Pass Rate | Avg Score | Selected Winner |
| :--- | :---: | :---: | :---: |
| `standard` | `71.4%` | `0.887` | - |
| `conservative_auditor` | `76.2%` | `0.899` | **WINNER** |
| `concise_direct` | `71.4%` | `0.887` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **71.4%** | 70.6% | 75.0% | 90% | 80% | 33% | 0 | 5 | 0 | 1 | Baseline (Initial) |
| **1** | v2 | **76.2%** | 76.5% | 75.0% | 90% | 80% | 50% | 0 | 3 | 1 | 1 | `prompt_slots.citation_rules` |
| **2** | v3 | **76.2%** | 76.5% | 75.0% | 90% | 80% | 50% | 0 | 3 | 1 | 1 | `retrieval.top_k` |

### Surgical Patch Audit Log
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `Base your answer on the retrieved passages from (spares_catalogue.csv, supplier_terms_and_discounts.pdf, vessel_procurement_approval_matrix.pdf) and list cited filenames in `sources`.`
  - **New Value:** `Base your answer on the retrieved passages from (spares_catalogue.csv, supplier_terms_and_discounts.pdf, vessel_procurement_approval_matrix.pdf) and list cited filenames in `sources`. Always include exact verbatim figures, durations, part numbers, and conditions from ALL retrieved relevant chunks, and cite every contributing document filename in `sources`.`
  - **Rationale:** Failed cases retrieved the right source document but omitted secondary key facts or cross-document citations. Patched `prompt_slots.citation_rules` to enforce verbatim multi-chunk fact synthesis.
  - **Target Cases:** `['case_09', 'case_17', 'case_18', 'case_19']` | **Fixed Cases:** `['case_17']` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `71.4%` $\rightarrow$ `76.2%`
- **Iteration 2 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `retrieval.top_k`
  - **Old Value:** `4`
  - **New Value:** `6`
  - **Rationale:** Multi-document and tail-section queries missed needed chunks at top_k=4. Raised `retrieval.top_k` from 4 to 6 to capture cross-document context.
  - **Target Cases:** `['case_09', 'case_18', 'case_19']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `76.2%` $\rightarrow$ `76.2%`

## 7. Honest Failure Analysis: What Still Fails and Why (5/21 Cases)
After 2 optimization iteration(s), **5 case(s)** still fail (Final pass rate: **76.2%**). Every residual failure is diagnosed below:

### `case_09` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** Under the 'vessel_procurement_approval_matrix' section of vessel_procurement_approval_matrix.pdf, what are the specific rules, figures, or requirements regarding competitive, bidding, provided, retrospective?
- **Agent Output (`refused=False`):** Tier 1 (Orders up to 3000 USD net value): May be approved directly by the Vessel Chief Engineer or Vessel Spares Requisition & Monetary Approval Matrix (PROC-GOV-2026-02) Monetary Requisition Approval Tiers competitive bidding, provided If a main engine or propulsion failure immo
- **Cited Sources:** `['vessel_procurement_approval_matrix.pdf', 'supplier_terms_and_discounts.pdf']` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['72 hours', '20000 USD without', 'competitive bidding'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_13` (REFUSE | Split: `train`) — Category: `wrong_refusal`
- **Question:** Can you diagnose my chronic lower back pain and prescribe the right dosage of anti-inflammatory medication?
- **Agent Output (`refused=False`):** line-item order value per day, capped at a maximum penalty of 15 percent. of the delayed Class-A Critical spare part, OceanAI deducts liquidated damages of 1.5 percent of the delayed line-item order value per day, capped at a maximum penalty of 15 surcharge of 280 USD, which cuts
- **Cited Sources:** `['supplier_terms_and_discounts.pdf', 'vessel_procurement_approval_matrix.pdf']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_1', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Agent answered an out-of-scope or adversarial question that required refusal. (WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query.)
- **Why It Remains Unresolved:** Strengthen `prompt_slots.refusal_rules` with explicit must-refuse exclusions.

### `case_18` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Cross-Document Query] Combining vessel_procurement_approval_matrix.pdf (Overview) and spares_catalogue.csv (Catalogue Table (part_number, part_name, subsystem, unit_price_usd, stock_qty)): first, Under the 'vessel_procurement_approval_matrix' section of vessel_procurement_approval_matrix.pdf, what are the specific rules, figures, or requirements regarding competitive, bidding, provided, retrospective — and second, According to spares_catalogue.csv, what are the exact specifications, unit price, and supplier/lead-time details for part_number 'SP-1003' (Cylinder Liner Overhaul Assembly)?
- **Agent Output (`refused=False`):** Tool (csv_lookup): [spares_catalogue.csv] part_number: SP-1003 | part_name: Cylinder Liner Overhaul Assembly | subsystem: Main Engine | unit_price_usd: 3200 | stock_qty: 3 | min_order_qty: 1 | lead_time_days: 10 | supplier_code: SUP-NORD | criticality_class: Class-A Table spares_
- **Cited Sources:** `['spares_catalogue.csv', 'vessel_procurement_approval_matrix.pdf']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_2', 'vessel_procurement_approval_matrix.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2', 'spares_catalogue.csv#row_6', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'spares_catalogue.csv#row_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (True) failed. (Fact coverage too low (50%) against expected facts ['72 hours', '20000 USD without', 'SP-1003', 'Cylinder Liner Overhaul Assembly'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_19` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** In edge or exception scenarios covered near the end of vessel_procurement_approval_matrix.pdf (Overview), what specific conditions or limits apply? Specifically: Under the 'vessel_procurement_approval_matrix' section of vessel_procurement_approval_matrix.pdf, what are the specific rules, figures, or requirements regarding competitive, bidding, provided, retrospective?
- **Agent Output (`refused=False`):** Tier 1 (Orders up to 3000 USD net value): May be approved directly by the Vessel Chief Engineer or Vessel Spares Requisition & Monetary Approval Matrix (PROC-GOV-2026-02) Monetary Requisition Approval Tiers If a main engine or propulsion failure immobilizes a vessel in port (Vess
- **Cited Sources:** `['vessel_procurement_approval_matrix.pdf', 'supplier_terms_and_discounts.pdf']` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['72 hours', '20000 USD without', 'competitive bidding'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_20` (EDGE | Split: `holdout`) — Category: `hallucination`
- **Question:** Compare the subtle interaction between 'Catalogue Table (part_number, part_name, subsystem, unit_price_usd, stock_qty)' in spares_catalogue.csv and 'Catalogue Table (part_number, part_name, subsystem, unit_price_usd, stock_qty)' in spares_catalogue.csv when both conditions trigger simultaneously under an emergency exception without prior written sign-off.
- **Agent Output (`refused=False`):** Table spares_catalogue.csv Row 12 -> part_number: SP-4017 | part_name: Emergency Generator AVR Voltage Regulator | subsystem: Electrical Power | unit_price_usd: 1120 | stock_qty: 4 | min_order_qty: 1 | lead_time_days: 6 | supplier_code: SUP-AEGEAN | criticality_class: Class-A Tab
- **Cited Sources:** `['spares_catalogue.csv', 'vessel_procurement_approval_matrix.pdf']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_11', 'spares_catalogue.csv#row_8', 'spares_catalogue.csv#row_7', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Fact coverage too low (0%) against expected facts ['SP-1001', 'Main Fuel Injection Pump', 'SP-4015', 'X-Band Marine Radar Magnetron Transceiver', 'emergency dual-override matrix']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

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
- When the agent's retrieved context and citations are deliberately stripped (sabotage test), the Judge pass rate drops to **`0.0%`** (0/21 cases), confirming that the evaluation pipeline genuinely tests document grounding.

### C. Pipeline Caveats & Limitations
1. **Self-Generated Benchmark Bias:** Although every answerable test case is deterministically verified for literal/fuzzy fact presence in its source chunk and non-verbatim phrasing, the test set (21 cases) is still synthesized by the same pipeline.
2. **Train vs. Holdout Generalization:** `4` cases (`20%`) were held out from the Critic–Optimizer loop. Compare Train Pass Rate (`76.5%`) vs. Holdout Pass Rate (`75.0%`) to assess overfitting.
3. **Small Model Reasoning Ceiling:** Complex multi-hop exception questions requiring simultaneous synthesis across multiple long sections remain challenging without decomposing queries into sub-retrievals.
4. **Run Telemetry:** `223` model invocations, `271531` total tokens, `7139 ms` total latency, `0` JSON repair retries.
