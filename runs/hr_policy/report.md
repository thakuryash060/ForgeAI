# ForgeAI Honest Quality Report — `hr_policy_assistant` (v1)

## 1. Executive Summary & Telemetry
- **Brief:** I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps, sick leave medical certificate rules, anti-bribery gift thresholds, hybrid remote work eligibility, and workplace grievance or disciplinary timelines, plus calculate individual payroll income tax deductions.
- **LLM Provider & Model:** `openai_compatible` / `qwen/qwen3.8-27b` (Judge Model: `openai/gpt-oss-20b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `75.0%`
- **Final Pass Rate (Iteration 1):** `75.0%` (Train Split: `81.2%` | Holdout Split: `50.0%`)
- **Attached Tools:** `[] (None — strict tool hygiene enforced)`
- **Judge Accuracy (Combined 18 Cases):** `100.0%` (Built-in 6-Case Sanity: `100.0%` | 12-Case Human-Labeled Benchmark: `100.0%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `75.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `152,708` / `500,000` tokens used (`116` exact API usage calls), `513.2s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `retrieval.enable_query_rewrite` yielded no net pass-rate gain (75.0% -> 65.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=81.2%` vs `holdout=50.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `50.0%` vs Train `81.2%`):** The held-out split lags the training split by `+31.2%` (`2/4` holdout cases failed: `['case_15', 'case_20']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 6 total — `5` supported, `0` partial, `1` unsupported (Unsupported Ratio: `16.7%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps | **SUPPORTED** | `0.57` | The leave policy document explicitly details annual paid leave entitlement and carry‑over limits for shore staff, directly covering the requested capability. |
| `claim_02` | sick leave medical certificate rules | **SUPPORTED** | `0.60` | The same leave policy includes a section on sick leave and the requirement for medical certificates, satisfying the claim. |
| `claim_03` | anti-bribery gift thresholds | **SUPPORTED** | `0.66` | The Code of Conduct document defines anti‑bribery and gift thresholds for shore staff, directly addressing the request. |
| `claim_04` | hybrid remote work eligibility | **SUPPORTED** | `0.62` | The remote‑work section of the Code of Conduct outlines eligibility criteria for hybrid remote work for shore staff. |
| `claim_05` | workplace grievance or disciplinary timelines | **SUPPORTED** | `0.66` | The grievance and disciplinary procedure document provides the SLA timelines for filing and resolving workplace grievances. |
| `claim_06` | calculate individual payroll income tax deductions | **UNSUPPORTED** | `0.20` | Downgraded to unsupported by retrieval check (score=0.20, corpus term coverage=25%, top-chunk overlap=0%). No payroll or tax calculation guidance is present in any of the HR policy documents; this capability requires external information. |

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
| `standard` | `40.0%` | `40.0%` | `40.0%` | `0.650` | `0.4875` | - |
| `conservative_auditor` | `40.0%` | `40.0%` | `40.0%` | `0.665` | `0.4928` | **WINNER (Used for Iter 0)** |
| `concise_direct` | `40.0%` | `40.0%` | `40.0%` | `0.665` | `0.4928` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **75.0%** | 81.2% | 50.0% | 82% | 100% | 50% | 1 | 2 | 1 | 1 | Baseline (Tournament Winner) |
| **1** | v1 | **75.0%** | 81.2% | 50.0% | 82% | 100% | 50% | 1 | 2 | 1 | 1 | `retrieval.enable_query_rewrite` *(REVERTED)* |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `retrieval.enable_query_rewrite` yielded no net pass-rate gain (75.0% -> 65.0%; stopped to conserve token budget).
- **Iteration 1 [REVERTED BY REGRESSION GUARD]** — Dominant Failure Category: `retrieval_miss`
  - **Target Field:** `retrieval.enable_query_rewrite`
  - **Old Value:** `False`
  - **New Value:** `True`
  - **Rationale:** Enabling query rewrite expands the search query to better match relevant document passages, addressing the retrieval miss observed in case_16 where the expected document was omitted from the top‑k results.
  - **Target Cases:** `['case_16']` | **Fixed Cases:** `[]` | **Newly Broken:** `['case_04', 'case_10']`
  - **Score Before $\rightarrow$ After:** `75.0%` $\rightarrow$ `65.0%`
  - **Revert Reason:** REGRESSION GUARD TRIGGERED: Patch on `retrieval.enable_query_rewrite` changed pass rate from 75.0% to 65.0% (broke ['case_04', 'case_10'], fixed []). Auto-reverted `retrieval.enable_query_rewrite` back to `False`.

## 6. Factory Agent vs. Hand-Written Human Baseline
- **Evaluated On:** `openai_compatible` / `qwen/qwen3.8-27b`

| Metric | Hand-Written Human Baseline | ForgeAI Factory Agent | Delta |
| :--- | :---: | :---: | :---: |
| **Overall Pass Rate** | `65.0%` | `75.0%` | **`+10.0%`** |
| **Average Rubric Score** | `0.844` | `0.851` | **`+0.007`** |
- **Where Factory Wins:** `['case_04', 'case_10']` (due to tuned `top_k`, deterministic refusal boundary, and multi-chunk fact synthesis rules)
- **Where Human Baseline Wins:** `[]`

## 7. Honest Failure Analysis: What Still Fails and Why (5/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **5 case(s)** still fail (Final pass rate: **75.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the policy identifier for the OceanAI Code of Conduct section covering Gifts and Remote Work?
- **Expected Key Facts:** `['OceanAI Code of Conduct', 'Gifts & Remote Work', 'Policy (HR-POL-2026-02)']`
- **Agent Output (`refused=False`):** The policy identifier is HR-POL-2026-02.
- **Cited Sources:** `['code_of_conduct_and_ethics.pdf']` | **Retrieved Chunks:** `['code_of_conduct_and_ethics.pdf#chunk_0', 'code_of_conduct_and_ethics.pdf#chunk_3', 'code_of_conduct_and_ethics.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['OceanAI Code of Conduct', 'Gifts & Remote Work', 'Policy (HR-POL-2026-02)'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_14` (EDGE | Split: `train`) — Category: `wrong_refusal`
- **Question:** Combining code_of_conduct_and_ethics.pdf (OceanAI Code of Conduct, Gifts & Remote Work) and grievance_and_disciplinary_procedure.pdf (OceanAI Workplace Grievance & Disciplinary): first, Under the 'OceanAI Code of Conduct, Gifts & Remote Work' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding hr-pol-2026-02 — and second, Under the 'OceanAI Workplace Grievance & Disciplinary' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding procedure, hr-pol-2026-03?
- **Expected Key Facts:** `['POL-2026', 'Policy HR-POL-2026-02', 'Procedure HR-POL-2026-03']`
- **Agent Output (`refused=True`):** I’m sorry, but the provided documents do not contain the specific details required to answer your question about the requirements for HR-POL-2026-02 and HR-POL-2026-03.
- **Cited Sources:** `[]` | **Retrieved Chunks:** `['code_of_conduct_and_ethics.pdf#chunk_0', 'grievance_and_disciplinary_procedure.pdf#chunk_0', 'code_of_conduct_and_ethics.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Agent falsely refused an answerable question (top_retrieval_score=0.76). (WRONG REFUSAL: Agent refused an answerable question supported by the corpus.)
- **Why It Remains Unresolved:** Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary.

#### `case_15` (EDGE | Split: `holdout`) — Category: `hallucination`
- **Question:** An employee in Band B1 files a formal Stage-1 grievance on the 14th working day after the incident. By what date must the HR team acknowledge the grievance, and how many days of paid annual leave can the employee carry over if they have already used 20 days this year?
- **Expected Key Facts:** `['A formal Stage-1 grievance must be submitted within 15 working days of the triggering incident.', 'The HR Employee Relations team must issue a written acknowledgement within 3 working days of filing.', 'Band B1 (Senior and Managerial Shore Staff) are entitled to 26 working days of paid annual leave per calendar year.', 'Employees may carry over a maximum of 5 unused annual leave days into the next calendar year.']`
- **Agent Output (`refused=False`):** The HR Employee Relations team must issue a written acknowledgement within 3 working days of the grievance filing, i.e., by the 17th working day after the incident.  An employee who has used 20 of their 26 annual leave days has 2 unused days, so they may carry over those 2 days (
- **Cited Sources:** `['grievance_and_disciplinary_procedure.pdf', 'leave_and_time_off_policy.pdf']` | **Retrieved Chunks:** `['grievance_and_disciplinary_procedure.pdf#chunk_1', 'leave_and_time_off_policy.pdf#chunk_1', 'grievance_and_disciplinary_procedure.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=25%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Fact coverage too low (25%) against expected facts ['A formal Stage-1 grievance must be submitted within 15 working days of the triggering incident.', 'The HR Employee Relations team must issue a written acknowledgement within 3 working days of filing.', 'Band B1 (Senior and Managerial Shore Staff) are entitled to 26 working days of paid annual leave per calendar year.', 'Employees may carry over a maximum of 5 unused annual leave days into the next calendar year.']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

#### `case_16` (EDGE | Split: `train`) — Category: `retrieval_miss`
- **Question:** A full‑time shore staff member who is a primary caregiver and has already taken 12 weeks of parental leave wants to take a sick leave of 4 consecutive working days. According to the policies, does the staff member need to provide a signed medical certificate?
- **Expected Key Facts:** `['Any sick leave absence exceeding 3 consecutive working days requires a signed medical certificate from a licensed physician uploaded within 48 hours of returning to duty.', 'Primary caregivers are eligible for 16 weeks of fully paid parental leave following birth or adoption.']`
- **Agent Output (`refused=False`):** Yes. The policy states that any sick‑leave absence exceeding three consecutive working days requires a signed medical certificate, so a four‑day sick leave must be supported by a physician’s certificate.
- **Cited Sources:** `['leave_and_time_off_policy.pdf']` | **Retrieved Chunks:** `['leave_and_time_off_policy.pdf#chunk_2', 'leave_and_time_off_policy.pdf#chunk_3', 'leave_and_time_off_policy.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected document was not in retrieved top-k chunks (fetched ['leave_and_time_off_policy.pdf#chunk_2', 'leave_and_time_off_policy.pdf#chunk_3', 'leave_and_time_off_policy.pdf#chunk_1']). (Retrieval missed expected source(s) ['leave_and_time_off_policy.pdf', 'code_of_conduct_and_ethics.pdf']. Fact coverage too low (0%) against expected facts ['Any sick leave absence exceeding 3 consecutive working days requires a signed medical certificate from a licensed physician uploaded within 48 hours of returning to duty.', 'Primary caregivers are eligible for 16 weeks of fully paid parental leave following birth or adoption.'].)
- **Why It Remains Unresolved:** Increase `retrieval.top_k`, enable `retrieval.enable_query_rewrite`, or tune `hybrid_alpha`.

#### `case_20` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 1] Under the 'OceanAI Code of Conduct, Gifts & Remote Work' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding hr-pol-2026-02?
- **Expected Key Facts:** `['POL-2026', 'Policy HR-POL-2026-02']`
- **Agent Output (`refused=False`):** The OceanAI Code of Conduct, Gifts & Remote Work (HR‑POL‑2026‑02) sets the following key requirements:
- Shore staff may work remotely up to **2 days per week** after completing a **90‑day probationary period**.
- Remote staff must be reachable during core hours **09:30–16:00 loc
- **Cited Sources:** `['code_of_conduct_and_ethics.pdf']` | **Retrieved Chunks:** `['code_of_conduct_and_ethics.pdf#chunk_0', 'code_of_conduct_and_ethics.pdf#chunk_2', 'code_of_conduct_and_ethics.pdf#chunk_3']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (True) failed. (Fact coverage too low (0%) against expected facts ['POL-2026', 'Policy HR-POL-2026-02'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `81.2%` (`13/16` cases)
- **Holdout Split Pass Rate:** `50.0%` (`2/4` cases)
- **Generalization Gap (`Train - Holdout`):** `+31.2%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_15` (`edge`, `hallucination`):** Fact coverage too low (25%) against expected facts ['A formal Stage-1 grievance must be submitted within 15 working days of the triggering incident.', 'The HR Employee Relations team must issue a written acknowledgement within 3 working days of filing.', 'Band B1 (Senior and Managerial Shore Staff) are entitled to 26 working days of paid annual leave per calendar year.', 'Employees may carry over a maximum of 5 unused annual leave days into the next calendar year.']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks. (Question: *"An employee in Band B1 files a formal Stage-1 grievance on the 14th working day after the incident. By what da..."*)
  - **`case_20` (`answerable`, `prompt_defect`):** Fact coverage too low (0%) against expected facts ['POL-2026', 'Policy HR-POL-2026-02']. (Question: *"[Additional Coverage Case 1] Under the 'OceanAI Code of Conduct, Gifts & Remote Work' section of code_of_condu..."*)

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
- When the agent's retrieved context and citations are deliberately stripped (context-removal test), the Judge pass rate drops to **`0.0%`** (0/20 cases), confirming that the evaluation pipeline genuinely tests document grounding.
