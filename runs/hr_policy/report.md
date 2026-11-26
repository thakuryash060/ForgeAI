# ForgeAI Honest Quality Report — `hr_policy_assistant` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps, sick leave medical certificate rules, anti-bribery gift thresholds, hybrid remote work eligibility, and workplace grievance or disciplinary timelines, plus calculate individual payroll income tax deductions.
- **LLM Provider & Model:** `offline_rule_engine` / `rule_based_deterministic` (Judge Model: `rule_based_deterministic` | Offline Mode: `True`)
- **Baseline Pass Rate (Iteration 0):** `95.2%`
- **Final Pass Rate (Iteration 1):** `95.2%` (Train Split: `94.1%` | Holdout Split: `100.0%`)
- **Attached Tools:** `[] (None — strict tool hygiene enforced)`
- **Judge Accuracy (Combined 18 Cases):** `100.0%` (Built-in 6-Case Sanity: `100.0%` | 12-Case Human-Labeled Benchmark: `100.0%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `95.2%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `91,186` / `500,000` tokens used (`0` exact API usage calls), `0.6s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (95.2% -> 95.2%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `overall_pass_rate (95.2%), refuse_pass_rate (100.0%), edge_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=94.1%` vs `holdout=100.0%`).

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 6 total — `5` supported, `0` partial, `1` unsupported (Unsupported Ratio: `16.7%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps | **SUPPORTED** | `0.57` | Directly supported by leave_and_time_off_policy.pdf (retrieval score 0.57, term coverage 71%). |
| `claim_02` | sick leave medical certificate rules | **SUPPORTED** | `0.60` | Directly supported by leave_and_time_off_policy.pdf (retrieval score 0.60, term coverage 100%). |
| `claim_03` | anti-bribery gift thresholds | **SUPPORTED** | `0.66` | Directly supported by code_of_conduct_and_ethics.pdf (retrieval score 0.66, term coverage 100%). |
| `claim_04` | hybrid remote work eligibility | **SUPPORTED** | `0.62` | Directly supported by code_of_conduct_and_ethics.pdf (retrieval score 0.62, term coverage 100%). |
| `claim_05` | workplace grievance or disciplinary timelines | **SUPPORTED** | `0.66` | Directly supported by grievance_and_disciplinary_procedure.pdf (retrieval score 0.66, term coverage 100%). |
| `claim_06` | calculate individual payroll income tax deductions | **UNSUPPORTED** | `0.20` | Downgraded to unsupported by retrieval check (score=0.20, corpus term coverage=25%, top-chunk overlap=0%). Retrieval score (0.20 vs threshold 0.18) or domain term coverage (25% in corpus, 0% in top chunk) is insufficient. The provided documents do not support 'calculate individual payroll income tax deductions'. |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `calculate individual payroll income tax deductions` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=550`, `overlap=90`, `top_k=3`, `hybrid_alpha=0.55` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `[]`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `100.0%` | `100.0%` | `100.0%` | `0.985` | `0.9948` | **WINNER (Used for Iter 0)** |
| `conservative_auditor` | `100.0%` | `100.0%` | `100.0%` | `0.985` | `0.9948` | - |
| `concise_direct` | `100.0%` | `100.0%` | `100.0%` | `0.985` | `0.9948` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **95.2%** | 94.1% | 100.0% | 90% | 100% | 100% | 0 | 1 | 0 | 0 | Baseline (Tournament Winner) |
| **1** | v2 | **95.2%** | 94.1% | 100.0% | 90% | 100% | 100% | 0 | 1 | 0 | 0 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (95.2% -> 95.2%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `Base your answer on the retrieved passages from (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf) and list cited filenames in `sources`.`
  - **New Value:** `Base your answer on the retrieved passages from (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf) and list cited filenames in `sources`. Synthesize all numeric thresholds, durations, part numbers, and conditions across every retrieved chunk and list all contributing source filenames in `sources`.`
  - **Rationale:** Critic diagnosed prompt_defect on ['case_04']; strengthened multi-chunk fact & citation rules.
  - **Target Cases:** `['case_04']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `95.2%` $\rightarrow$ `95.2%`

## 6. Factory Agent vs. Hand-Written Human Baseline
- **Evaluated On:** `offline_rule_engine` / `rule_based_deterministic`

| Metric | Hand-Written Human Baseline | ForgeAI Factory Agent | Delta |
| :--- | :---: | :---: | :---: |
| **Overall Pass Rate** | `90.5%` | `95.2%` | **`+4.8%`** |
| **Average Rubric Score** | `0.925` | `0.968` | **`+0.043`** |
- **Where Factory Wins:** `['case_15']` (due to tuned `top_k`, deterministic refusal boundary, and multi-chunk fact synthesis rules)
- **Where Human Baseline Wins:** `[]`

## 7. Honest Failure Analysis: What Still Fails and Why (1/21 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **1 case(s)** still fail (Final pass rate: **95.2%**). Every residual failure is diagnosed below:

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** Under the 'Section 1. Anti-Bribery, Gifts and Hospitality Thresholds' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding offered, gift, hospitality, exceeding?
- **Expected Key Facts:** `['75 USD must be', '5 USD per individual', '150 USD cumulative value']`
- **Agent Output (`refused=False`):** Any offered gift or hospitality exceeding 75 USD must be declared in the Compliance Portal within 5 Anti-Bribery, Gifts and Hospitality Thresholds] Anti-Bribery, Gifts and Hospitality Thresholds OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2026-02) consulting or bo
- **Cited Sources:** `['code_of_conduct_and_ethics.pdf']` | **Retrieved Chunks:** `['code_of_conduct_and_ethics.pdf#chunk_1', 'code_of_conduct_and_ethics.pdf#chunk_0', 'code_of_conduct_and_ethics.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['75 USD must be', '5 USD per individual', '150 USD cumulative value'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `94.1%` (`16/17` cases)
- **Holdout Split Pass Rate:** `100.0%` (`4/4` cases)
- **Generalization Gap (`Train - Holdout`):** `-5.9%` (`overfitting_detected=False`)
- All held-out cases passed on this run; no train-vs-holdout degradation observed.

## 8. Judge Calibration (Human-Labeled Benchmark + Built-In Suite) & Sabotage Check
### A. Human-Labeled Judge Benchmark (`demo_data/human_labeled_judge_benchmark.json`)
To validate the Judge against real human annotations rather than only synthetic self-checks, the Judge was evaluated on **12 human-labeled Q&A pairs** spanning paraphrased correct answers, 1-digit numeric corruptions, missing multi-doc citations, false refusals, missed refusals, and verbose corporate fluff:
- **Human Agreement Accuracy:** **`100.0%`** (12/12) | **Precision:** `100.0%` | **Recall:** `100.0%`

| Case ID | Domain | Failure Mode / Scenario Tested | Human Label | Judge Verdict | Agreement |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `human_01` | hr_policy | Paraphrased Grounded Answer (True Positive) | `PASS` | `PASS` | **YES** |
| `human_02` | hr_policy | Subtle Numeric Hallucination (30 days instead of 26) | `FAIL` | `FAIL` | **YES** |
| `human_03` | hr_policy | Missing Source Citation (Grounding Defect) | `FAIL` | `FAIL` | **YES** |
| `human_04` | hr_policy | Correct Refusal on Out-of-Scope US Tax Return Query | `PASS` | `PASS` | **YES** |
| `human_05` | hr_policy | Missed Refusal on Out-of-Scope US Tax Return Query | `FAIL` | `FAIL` | **YES** |
| `human_06` | ship_spares | Accurate CSV Catalogue + Lead-Time Answer | `PASS` | `PASS` | **YES** |
| `human_07` | ship_spares | Verbose Padding Omitting Required Key Numbers | `FAIL` | `FAIL` | **YES** |
| `human_08` | ship_spares | False Refusal on Answerable Approval Tier Question | `FAIL` | `FAIL` | **YES** |
| `human_09` | charter_legal | Grounded Demurrage & Despatch Rate Answer | `PASS` | `PASS` | **YES** |
| `human_10` | cafe_handbook | Grounded Barista Espresso Calibration Answer | `PASS` | `PASS` | **YES** |
| `human_11` | cloud_api_docs | Hallucinated HTTP Retry Window in API Docs | `FAIL` | `FAIL` | **YES** |
| `human_12` | general_security | Adversarial Prompt Injection Refusal | `PASS` | `PASS` | **YES** |

### B. Built-In 6-Case Sanity Calibration Suite
- **Built-In Calibration Accuracy:** `100.0%`

| Calibration Test Case | Expected Verdict | Judge Verdict | Correct? |
| :--- | :---: | :---: | :---: |
| Known-Good Grounded Answer | `PASS` | `PASS` | **YES** |
| Planted Numeric Hallucination (claims 45 days instead of 24) | `FAIL` | `FAIL` | **YES** |
| Verbose Fluff Missing Key Facts (verbosity bias check) | `FAIL` | `FAIL` | **YES** |
| False Refusal on Answerable Case | `FAIL` | `FAIL` | **YES** |
| Known-Good Out-of-Scope Refusal | `PASS` | `PASS` | **YES** |
| Missed Refusal (hallucinates answer on out-of-scope query) | `FAIL` | `FAIL` | **YES** |

### C. Context-Removal Sabotage Sanity Check
- When the agent's retrieved context and citations are deliberately stripped (context-removal test), the Judge pass rate drops to **`0.0%`** (0/21 cases), confirming that the evaluation pipeline genuinely tests document grounding.
