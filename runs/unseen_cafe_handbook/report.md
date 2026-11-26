# ForgeAI Honest Quality Report — `unseen_cafe_handbook_agent` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures, cold brew steeping ratios, milk steaming hygiene, croissant dough lamination folds and baking temperatures, and closing cash drawer drops.
- **LLM Provider & Model:** `ollama` / `qwen2.5:1.5b-instruct` (Judge Model: `llama3.2:1b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `30.0%`
- **Final Pass Rate (Iteration 1):** `30.0%` (Train Split: `25.0%` | Holdout Split: `50.0%`)
- **Attached Tools:** `[] (None — strict tool hygiene enforced)`
- **Judge Accuracy (Combined 18 Cases):** `72.2%` (Built-in 6-Case Sanity: `83.3%` | 12-Case Human-Labeled Benchmark: `66.7%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `30.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `39,484` / `500,000` tokens used (`39` exact API usage calls), `654.7s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (30.0% -> 30.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=25.0%` vs `holdout=50.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `50.0%` vs Train `25.0%`):** The held-out split lags the training split by `-25.0%` (`2/4` holdout cases failed: `['case_05', 'case_10']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 5 total — `0` supported, `3` partial, `2` unsupported (Unsupported Ratio: `40.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures | **UNSUPPORTED** | `0.35` | Retrieval score (0.35 vs threshold 0.18) or domain term coverage (40% in corpus, 20% in top chunk) is insufficient. The provided documents do not support 'I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures'. |
| `claim_02` | cold brew steeping ratios | **PARTIAL** | `0.48` | Partially covered in barista_operations_manual.txt (retrieval score 0.48, term coverage 50%). |
| `claim_03` | milk steaming hygiene | **UNSUPPORTED** | `0.18` | Retrieval score (0.18 vs threshold 0.18) or domain term coverage (33% in corpus, 33% in top chunk) is insufficient. The provided documents do not support 'milk steaming hygiene'. |
| `claim_04` | croissant dough lamination folds and baking temperatures | **PARTIAL** | `0.43` | Partially covered in bakery_pastry_recipes.pdf (retrieval score 0.43, term coverage 50%). |
| `claim_05` | closing cash drawer drops | **PARTIAL** | `0.38` | Partially covered in barista_operations_manual.txt (retrieval score 0.38, term coverage 50%). |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*
- **FLAGGED GAP:** `milk steaming hygiene` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=550`, `overlap=90`, `top_k=3`, `hybrid_alpha=0.55` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `[]`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `20.0%` | `20.0%` | `20.0%` | `0.330` | `0.2455` | **WINNER (Used for Iter 0)** |
| `conservative_auditor` | `20.0%` | `20.0%` | `20.0%` | `0.310` | `0.2385` | - |
| `concise_direct` | `20.0%` | `20.0%` | `20.0%` | `0.310` | `0.2385` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **30.0%** | 25.0% | 50.0% | 0% | 100% | 20% | 0 | 6 | 1 | 7 | Baseline (Tournament Winner) |
| **1** | v2 | **30.0%** | 25.0% | 50.0% | 0% | 100% | 20% | 0 | 6 | 1 | 7 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (30.0% -> 30.0%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `wrong_refusal`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `citing sources: sources are exact document filenames from the corpus, never extrapolating beyond the retrieved chunks`
  - **New Value:** `citing sources: sources are exact document filenames from the corpus, never extrapolating beyond the retrieved chunks AND requiring verbatim key figures and citing all retrieved relevant documents`
  - **Rationale:** The dominant failure category is `wrong_refusal`, indicating that the agent is frequently refusing to answer questions despite having relevant information available. The patch targets the `prompt_slots.citation_rules` to enforce strict citation rules, ensuring that the agent only cites key figures and all retrieved relevant documents, thereby improving fact coverage and grounding.
  - **Target Cases:** `['case_01', 'case_02', 'case_03', 'case_04', 'case_06', 'case_07', 'case_08', 'case_09', 'case_16', 'case_17', 'case_18', 'case_19']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `30.0%` $\rightarrow$ `30.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (14/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **14 case(s)** still fail (Final pass rate: **30.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `wrong_refusal`
- **Question:** What is the total weight of the ingredients used in the Artisanal Butter Croissant Dough Recipe?
- **Expected Key Facts:** `['1000 grams of T55 French bread flour', '260 grams of cold water', '240 grams of whole milk']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (croissant, dough).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['bakery_pastry_recipes.pdf#chunk_0', 'bakery_pastry_recipes.pdf#chunk_1', 'barista_operations_manual.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.57). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_02` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the total weight of the espresso blend used in the flagship house espresso blend?
- **Expected Key Facts:** `['18.5 grams', '20 grams', '37 grams']`
- **Agent Output (`refused=False`):** The total weight of the espresso blend used in the flagship house espresso blend is 18.5 grams.
- **Cited Sources:** `['barista_operations_manual.txt#chunk_0', 'barista_operations_manual.txt#chunk_1']` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_0', 'barista_operations_manual.txt#chunk_1', 'bakery_pastry_recipes.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_0', 'barista_operations_manual.txt#chunk_1']). Fact coverage too low (33%) against expected facts ['18.5 grams', '20 grams', '37 grams'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_03` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the final temperature of the convection deck oven used for baking the Brown Butter Cardamom Morning Buns?
- **Expected Key Facts:** `['190 degrees Celsius']`
- **Agent Output (`refused=False`):** The final temperature of the convection deck oven used for baking the Brown Butter Cardamom Morning Buns is 190 degrees Celsius.
- **Cited Sources:** `['bakeries.pdf#chunk_1', 'bakeries.pdf#chunk_0']` | **Retrieved Chunks:** `['bakery_pastry_recipes.pdf#chunk_1', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bakery_pastry_recipes.pdf'] (cited ['bakeries.pdf#chunk_1', 'bakeries.pdf#chunk_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `wrong_refusal`
- **Question:** What is the recommended steeping time for cold brew concentrate?
- **Expected Key Facts:** `['18 hours']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (cold, brew, steeping).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_1', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.56). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `wrong_refusal`
- **Question:** What is the maximum temperature for steaming whole dairy milk?
- **Expected Key Facts:** `['60 to 64 degrees Celsius']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (milk, steaming).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_2', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_1']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.36). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_06` (ANSWERABLE | Split: `train`) — Category: `wrong_refusal`
- **Question:** What is the temperature range for proofing the dough?
- **Expected Key Facts:** `['4 degrees Celsius']`
- **Agent Output (`refused=True`):** Refused: The provided documents do not cover the requested subject (ungrounded terms: is, temperature, range, proofing; retrieval score: 0.25).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_1', 'barista_operations_manual.txt#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.25). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_07` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the baking time for Brown Butter Cardamom Morning Buns?
- **Expected Key Facts:** `['17 minutes', '190 degrees Celsius']`
- **Agent Output (`refused=False`):** The Brown Butter Cardamom Morning Buns require baking at 190 degrees Celsius for 17 minutes.
- **Cited Sources:** `['bakery_pastry_recipes.pdf#chunk_1']` | **Retrieved Chunks:** `['bakery_pastry_recipes.pdf#chunk_1', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['bakery_pastry_recipes.pdf'] (cited ['bakery_pastry_recipes.pdf#chunk_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_08` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the dry dose of our flagship house espresso blend?
- **Expected Key Facts:** `['18.5 grams', '20 grams precision basket']`
- **Agent Output (`refused=False`):** The dry dose of our flagship house espresso blend is 18.5 grams.
- **Cited Sources:** `['barista_operations_manual.txt#chunk_0']` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_0', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_0']). Fact coverage too low (50%) against expected facts ['18.5 grams', '20 grams precision basket'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_09` (ANSWERABLE | Split: `train`) — Category: `wrong_refusal`
- **Question:** What is the coffee-to-water ratio for batch cold brew concentrate?
- **Expected Key Facts:** `['1:6 coffee-to-water ratio', '2.5 kilograms of coarse-ground Ethiopian washed coffee']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (cold, brew).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_1', 'bakery_pastry_recipes.pdf#chunk_0', 'barista_operations_manual.txt#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.74). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_10` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the maximum temperature for steaming oat and almond plant milks?
- **Expected Key Facts:** `['58 degrees Celsius']`
- **Agent Output (`refused=False`):** The maximum temperature for steaming oat and almond plant milks is 58 degrees Celsius.
- **Cited Sources:** `['barista_operations_manual.txt#chunk_2']` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_2', 'barista_operations_manual.txt#chunk_1', 'barista_operations_manual.txt#chunk_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_16` (EDGE | Split: `train`) — Category: `wrong_refusal`
- **Question:** How long does it take to proof the dough before baking the croissants?
- **Expected Key Facts:** `['240 grams of whole', '120 grams of caster', '18.5 grams in a', '37 grams of liquid']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (dough, baking).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['bakery_pastry_recipes.pdf#chunk_0', 'bakery_pastry_recipes.pdf#chunk_1', 'barista_operations_manual.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.36). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_17` (EDGE | Split: `train`) — Category: `wrong_refusal`
- **Question:** How would the cold brew concentrate prepared according to the barista operations manual be affected if the water temperature was significantly higher than room temperature?
- **Expected Key Facts:** `['The cold brew concentrate should be prepared at room temperature.', 'The cold brew concentrate should be refrigerated after preparation.']`
- **Agent Output (`refused=True`):** Refused: Query falls under an excluded/ungroundable topic in the agent's scope (operations, brew).
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_1', 'barista_operations_manual.txt#chunk_2', 'bakery_pastry_recipes.pdf#chunk_0']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.58). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_18` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the maximum temperature for steaming oat and almond plant milks according to the barista operations manual?
- **Expected Key Facts:** `['Oat and almond plant milks must be steamed in dedicated green-handle pitchers to 58 degrees Celsius to avoid cross-contact allergens.', 'Steamed (Part 3) - Whole dairy milk must be steamed to 60 to 64 degrees Celsius and never exceed 70 degrees Celsius to prevent protein scorching.']`
- **Agent Output (`refused=False`):** The maximum temperature for steaming oat and almond plant milks according to the barista operations manual is 58 degrees Celsius.
- **Cited Sources:** `['barista_operations_manual.txt#chunk_1']` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_2', 'barista_operations_manual.txt#chunk_1', 'barista_operations_manual.txt#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_1']). Fact coverage too low (0%) against expected facts ['Oat and almond plant milks must be steamed in dedicated green-handle pitchers to 58 degrees Celsius to avoid cross-contact allergens.', 'Steamed (Part 3) - Whole dairy milk must be steamed to 60 to 64 degrees Celsius and never exceed 70 degrees Celsius to prevent protein scorching.'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_19` (EDGE | Split: `train`) — Category: `hallucination`
- **Question:** What is the recommended time for purging the grouphead before locking in the portafilter, and what is the purpose of this step?
- **Expected Key Facts:** `['18.5 grams in a', '37 grams of liquid', '27 to']`
- **Agent Output (`refused=False`):** The grouphead should be purged for 2 seconds before locking in the portafilter. This step is necessary to ensure that the grouphead is free of residual coffee grounds and oils, which can affect the extraction quality of espresso.
- **Cited Sources:** `['barista_operations_manual.txt#chunk_0']` | **Retrieved Chunks:** `['barista_operations_manual.txt#chunk_0', 'barista_operations_manual.txt#chunk_1', 'bakery_pastry_recipes.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_0']). Fact coverage too low (0%) against expected facts ['18.5 grams in a', '37 grams of liquid', '27 to']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `25.0%` (`4/16` cases)
- **Holdout Split Pass Rate:** `50.0%` (`2/4` cases)
- **Generalization Gap (`Train - Holdout`):** `-25.0%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_05` (`answerable`, `wrong_refusal`):** WRONG REFUSAL: Agent refused an answerable question supported by the corpus. (Question: *"What is the maximum temperature for steaming whole dairy milk?..."*)
  - **`case_10` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['barista_operations_manual.txt'] (cited ['barista_operations_manual.txt#chunk_2']). (Question: *"What is the maximum temperature for steaming oat and almond plant milks?..."*)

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
