# ForgeAI Honest Quality Report — `ship_spares_procurement_assistant` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV, calculates multi-unit order totals and supplier volume discounts, checks lead times and late-delivery penalties, and enforces our monetary procurement approval tiers.
- **LLM Provider & Model:** `ollama` / `qwen2.5:1.5b-instruct` (Judge Model: `llama3.2:1b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `15.0%`
- **Final Pass Rate (Iteration 1):** `15.0%` (Train Split: `18.8%` | Holdout Split: `0.0%`)
- **Attached Tools:** `['csv_lookup', 'calculator']`
- **Judge Accuracy (Combined 18 Cases):** `72.2%` (Built-in 6-Case Sanity: `83.3%` | 12-Case Human-Labeled Benchmark: `66.7%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `15.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `64,507` / `500,000` tokens used (`63` exact API usage calls), `1011.0s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (15.0% -> 15.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=18.8%` vs `holdout=0.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `0.0%` vs Train `18.8%`):** The held-out split lags the training split by `+18.8%` (`4/4` holdout cases failed: `['case_05', 'case_10', 'case_15', 'case_20']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 4 total — `2` supported, `0` partial, `2` unsupported (Unsupported Ratio: `50.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV | **UNSUPPORTED** | `0.35` | Retrieval score (0.35 vs threshold 0.18) or domain term coverage (69% in corpus, 23% in top chunk) is insufficient. The provided documents do not support 'I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV'. |
| `claim_02` | calculates multi-unit order totals and supplier volume discounts | **SUPPORTED** | `0.46` | Directly supported by supplier_terms_and_discounts.pdf (retrieval score 0.46, term coverage 57%). |
| `claim_03` | checks lead times and late-delivery penalties | **UNSUPPORTED** | `0.18` | Retrieval score (0.18 vs threshold 0.18) or domain term coverage (20% in corpus, 20% in top chunk) is insufficient. The provided documents do not support 'checks lead times and late-delivery penalties'. |
| `claim_04` | enforces our monetary procurement approval tiers | **SUPPORTED** | `0.54` | Directly supported by vessel_procurement_approval_matrix.pdf (retrieval score 0.54, term coverage 80%). |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*
- **FLAGGED GAP:** `checks lead times and late-delivery penalties` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=480`, `overlap=80`, `top_k=4`, `hybrid_alpha=0.4` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['csv_lookup', 'calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `20.0%` | `20.0%` | `20.0%` | `0.650` | `0.3575` | **WINNER (Used for Iter 0)** |
| `conservative_auditor` | `20.0%` | `20.0%` | `20.0%` | `0.590` | `0.3365` | - |
| `concise_direct` | `20.0%` | `20.0%` | `20.0%` | `0.650` | `0.3575` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **15.0%** | 18.8% | 0.0% | 0% | 100% | 17% | 2 | 12 | 0 | 3 | Baseline (Tournament Winner) |
| **1** | v2 | **15.0%** | 18.8% | 0.0% | 0% | 100% | 17% | 2 | 12 | 0 | 3 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (15.0% -> 15.0%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `Sources: [spares_catalogue.csv], [supplier_terms_and_discounts.pdf], [vessel_procurement_approval_matrix.pdf]`
  - **New Value:** `Sources: [spares_catalogue.csv], [supplier_terms_and_discounts.pdf], [vessel_procurement_approval_matrix.pdf], [key_facts_from_retrieved_documents]`
  - **Rationale:** The dominant failure category is `prompt_defect`, indicating issues with the prompt slot `citation_rules`. The patch targets this field to enforce key fact inclusion and ensure proper citation rules are followed, as seen in the remediation hints provided.
  - **Target Cases:** `['case_01', 'case_02', 'case_03', 'case_04', 'case_06', 'case_07', 'case_08', 'case_09', 'case_13', 'case_14', 'case_16', 'case_17', 'case_19']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `15.0%` $\rightarrow$ `15.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (17/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **17 case(s)** still fail (Final pass rate: **15.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the criticality class of the Main Fuel Injection Pump?
- **Expected Key Facts:** `['criticality_class: Class-A']`
- **Agent Output (`refused=False`):** The criticality class of the Main Fuel Injection Pump is Class-A.
- **Cited Sources:** `['spares_catalogue.csv#row_1']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_4', 'spares_catalogue.csv#row_1', 'spares_catalogue.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_02` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the volume discount rate for orders of 15000 USD or more from SUP-NORD?
- **Expected Key Facts:** `['12 percent volume discount']`
- **Agent Output (`refused=False`):** SUP-NORD grants an 8 percent volume discount on orders with a gross value of 5000 USD or more.
- **Cited Sources:** `['supplier_terms_and_discounts.pdf#chunk_0']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_1', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['supplier_terms_and_discounts.pdf'] (cited ['supplier_terms_and_discounts.pdf#chunk_0']). Fact coverage too low (0%) against expected facts ['12 percent volume discount'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_03` (ANSWERABLE | Split: `train`) — Category: `retrieval_miss`
- **Question:** What is the maximum gross value for orders that qualify for the 12 percent volume discount from SUP-BALTIC?
- **Expected Key Facts:** `['GOV-2026', 'Matrix PROC-GOV-2026-02']`
- **Agent Output (`refused=False`):** The maximum gross value for orders that qualify for the 12 percent volume discount from SUP-BALTIC is 15000 USD.
- **Cited Sources:** `['supplier_terms_and_discounts.pdf#chunk_1']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected document was not in retrieved top-k chunks (fetched ['supplier_terms_and_discounts.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_2']). (Retrieval missed expected source(s) ['vessel_procurement_approval_matrix.pdf']. Fact coverage too low (0%) against expected facts ['GOV-2026', 'Matrix PROC-GOV-2026-02'].)
- **Why It Remains Unresolved:** Increase `retrieval.top_k`, enable `retrieval.enable_query_rewrite`, or tune `hybrid_alpha`.

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the minimum order quantity for the High-Pressure Turbocharger Cartridge?
- **Expected Key Facts:** `['min_order_qty: 1']`
- **Agent Output (`refused=False`):** The minimum order quantity for the High-Pressure Turbocharger Cartridge is 1 unit.
- **Cited Sources:** `['spares_catalogue.csv#row_2']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_1', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_4']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_2']). Fact coverage too low (0%) against expected facts ['min_order_qty: 1'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the standard warranty coverage period for the supplier?
- **Expected Key Facts:** `['12 months']`
- **Agent Output (`refused=False`):** The standard warranty coverage period is 18 months from port delivery.
- **Cited Sources:** `['supplier_terms_and_discounts.pdf#chunk_0']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_4']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['supplier_terms_and_discounts.pdf'] (cited ['supplier_terms_and_discounts.pdf#chunk_0']). Fact coverage too low (0%) against expected facts ['12 months'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_06` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the monetary requisition approval tier for orders above 12000 USD net value?
- **Expected Key Facts:** `['Tier 3']`
- **Agent Output (`refused=False`):** Tier 3 (Orders above 12000 USD net value): Requires formal written authorization from the Vice President of Fleet Operations plus at least one additional step.
- **Cited Sources:** `['vessel_procurement_approval_matrix.pdf#chunk_1']` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_1', 'vessel_procurement_approval_matrix.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['vessel_procurement_approval_matrix.pdf'] (cited ['vessel_procurement_approval_matrix.pdf#chunk_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_07` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the stock quantity of the Class-A critical part SP-1003?
- **Expected Key Facts:** `['stock_qty: 3']`
- **Agent Output (`refused=False`):** The stock quantity of the Class-A critical part SP-1003 is 3 units.
- **Cited Sources:** `['spares_catalogue.csv#row_3']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_2', 'supplier_terms_and_discounts.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_3']). Fact coverage too low (0%) against expected facts ['stock_qty: 3'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_08` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum penalty for delayed delivery of a Class-A critical part?
- **Expected Key Facts:** `['maximum_penalty: 15 percent']`
- **Agent Output (`refused=False`):** The maximum penalty for delayed delivery of a Class-A critical part is 15 percent of the delayed line-item order value per day, capped at a maximum penalty of 15 percent.
- **Cited Sources:** `['supplier_terms_and_discounts.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_1']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['supplier_terms_and_discounts.pdf'] (cited ['supplier_terms_and_discounts.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_09` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the minimum bonded warehouse safety buffer for Class-A critical parts?
- **Expected Key Facts:** `['minimum_buffer: 3 units']`
- **Agent Output (`refused=False`):** The minimum bonded warehouse safety buffer for Class-A critical parts is 3 units.
- **Cited Sources:** `['vessel_procurement_approval_matrix.pdf#chunk_2']` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_2', 'supplier_terms_and_discounts.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_4', 'supplier_terms_and_discounts.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['vessel_procurement_approval_matrix.pdf'] (cited ['vessel_procurement_approval_matrix.pdf#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_10` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the criticality class of the Auxiliary Sea-Water Cooling Valve DN150?
- **Expected Key Facts:** `['criticality_class: Class-B']`
- **Agent Output (`refused=False`):** The criticality class of the Auxiliary Sea-Water Cooling Valve DN150 is Class-B.
- **Cited Sources:** `['spares_catalogue.csv#row_4']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_3', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_4']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_13` (EDGE | Split: `train`) — Category: `retrieval_miss`
- **Question:** What is the minimum order quantity required for the Main Fuel Injection Pump part number SP-1001?
- **Expected Key Facts:** `['part_number: SP-1001', 'part_name: Main Fuel Injection Pump', 'subsystem: Main Engine', 'unit_price_usd: 1450']`
- **Agent Output (`refused=False`):** The minimum order quantity required for the Main Fuel Injection Pump part number SP-1001 is 1.
- **Cited Sources:** `['spares_catalogue.csv#row_1']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_4', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'spares_catalogue.csv#row_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected document was not in retrieved top-k chunks (fetched ['spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_4', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'spares_catalogue.csv#row_1']). (Retrieval missed expected source(s) ['spares_catalogue.csv', 'supplier_terms_and_discounts.pdf']. Fact coverage too low (50%) against expected facts ['part_number: SP-1001', 'part_name: Main Fuel Injection Pump', 'subsystem: Main Engine', 'unit_price_usd: 1450'].)
- **Why It Remains Unresolved:** Increase `retrieval.top_k`, enable `retrieval.enable_query_rewrite`, or tune `hybrid_alpha`.

#### `case_14` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** Given the supplier terms and discounts, how would the standard warranty coverage period be affected if a customer orders 15 units of the same part number?
- **Expected Key Facts:** `['280 USD', '50 percent', '3001 USD to', '12000 USD net value']`
- **Agent Output (`refused=False`):** If a customer orders 15 units of the same part number, the standard warranty coverage period would be 12 months from port delivery.
- **Cited Sources:** `['supplier_terms_and_discounts.pdf#chunk_1']` | **Retrieved Chunks:** `['supplier_terms_and_discounts.pdf#chunk_0', 'supplier_terms_and_discounts.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['supplier_terms_and_discounts.pdf', 'vessel_procurement_approval_matrix.pdf'] (cited ['supplier_terms_and_discounts.pdf#chunk_1']). Fact coverage too low (0%) against expected facts ['280 USD', '50 percent', '3001 USD to', '12000 USD net value'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_15` (EDGE | Split: `holdout`) — Category: `wrong_refusal`
- **Question:** Given the current stock of Class-A critical parts, how should the Fleet Procurement Manager proceed to ensure compliance with the minimum bonded warehouse safety buffer policy?
- **Expected Key Facts:** `['Class-A critical parts must maintain a minimum bonded warehouse safety buffer of 3 units.', 'The stock_qty for SP-1002 is currently 2 units, which is below the required 3 units.']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (procurement, parts).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_2', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.62). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_16` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum amount that can be purchased under the single-source emergency purchase order for a vessel procurement, and what is the time frame for submitting a CFO incident justification report?
- **Expected Key Facts:** `['Pulsion failure immobilizes a vessel in port (Vessel-Off-Hire status)', 'The Fleet Procurement Manager may issue a single-source emergency purchase order up to 20000 USD without competitive bidding', 'The purchase order must be filed within 72 hours']`
- **Agent Output (`refused=False`):** The maximum amount that can be purchased under the single-source emergency purchase order for a vessel procurement is up to 20,000 USD. The CFO incident justification report must be filed within 72 hours.
- **Cited Sources:** `['vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_4', 'vessel_procurement_approval_matrix.pdf#chunk_1']` | **Retrieved Chunks:** `['vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_4', 'vessel_procurement_approval_matrix.pdf#chunk_1', 'supplier_terms_and_discounts.pdf#chunk_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['vessel_procurement_approval_matrix.pdf'] (cited ['vessel_procurement_approval_matrix.pdf#chunk_3', 'vessel_procurement_approval_matrix.pdf#chunk_4', 'vessel_procurement_approval_matrix.pdf#chunk_1']). Fact coverage too low (33%) against expected facts ['Pulsion failure immobilizes a vessel in port (Vessel-Off-Hire status)', 'The Fleet Procurement Manager may issue a single-source emergency purchase order up to 20000 USD without competitive bidding', 'The purchase order must be filed within 72 hours'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_17` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the minimum order quantity for the X-Band Marine Radar Magnetron Transceiver part, and how many days does it take to place an order?
- **Expected Key Facts:** `['part_number: SP-4015', 'part_name: X-Band Marine Radar Magnetron Transceiver', 'subsystem: Navigation Bridge']`
- **Agent Output (`refused=False`):** The minimum order quantity for the X-Band Marine Radar Magnetron Transceiver part is 1 unit. It takes 8 days to place an order.
- **Cited Sources:** `['spares_catalogue.csv#row_10']` | **Retrieved Chunks:** `['spares_catalogue.csv#row_9', 'vessel_procurement_approval_matrix.pdf#chunk_3', 'supplier_terms_and_discounts.pdf#chunk_0', 'vessel_procurement_approval_matrix.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_10']). Fact coverage too low (33%) against expected facts ['part_number: SP-4015', 'part_name: X-Band Marine Radar Magnetron Transceiver', 'subsystem: Navigation Bridge'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_19` (ANSWERABLE | Split: `train`) — Category: `wrong_refusal`
- **Question:** [Additional Coverage Case 1] According to spares_catalogue.csv, what are the exact specifications, unit price, and supplier/lead-time details for part_number 'SP-1001' (Main Fuel Injection Pump)?
- **Expected Key Facts:** `['SP-1001', 'Main Fuel Injection Pump', 'Main Engine', '1450']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (spares, catalogue, csv).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_4', 'spares_catalogue.csv#row_1', 'spares_catalogue.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.72). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_20` (ANSWERABLE | Split: `holdout`) — Category: `wrong_refusal`
- **Question:** [Additional Coverage Case 2] According to spares_catalogue.csv, what are the exact specifications, unit price, and supplier/lead-time details for part_number 'SP-1002' (High-Pressure Turbocharger Cartridge)?
- **Expected Key Facts:** `['SP-1002', 'High-Pressure Turbocharger Cartridge', 'Main Engine', '4800']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (spares, catalogue, csv).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['spares_catalogue.csv#row_1', 'spares_catalogue.csv#row_0', 'spares_catalogue.csv#row_8', 'spares_catalogue.csv#row_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.69). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `18.8%` (`3/16` cases)
- **Holdout Split Pass Rate:** `0.0%` (`0/4` cases)
- **Generalization Gap (`Train - Holdout`):** `+18.8%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_05` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['supplier_terms_and_discounts.pdf'] (cited ['supplier_terms_and_discounts.pdf#chunk_0']). Fact coverage too low (0%) against expected facts ['12 months']. (Question: *"What is the standard warranty coverage period for the supplier?..."*)
  - **`case_10` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['spares_catalogue.csv'] (cited ['spares_catalogue.csv#row_4']). (Question: *"What is the criticality class of the Auxiliary Sea-Water Cooling Valve DN150?..."*)
  - **`case_15` (`edge`, `wrong_refusal`):** WRONG REFUSAL: Agent refused an answerable question supported by the corpus. (Question: *"Given the current stock of Class-A critical parts, how should the Fleet Procurement Manager proceed to ensure ..."*)
  - **`case_20` (`answerable`, `wrong_refusal`):** WRONG REFUSAL: Agent refused an answerable question supported by the corpus. (Question: *"[Additional Coverage Case 2] According to spares_catalogue.csv, what are the exact specifications, unit price,..."*)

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
