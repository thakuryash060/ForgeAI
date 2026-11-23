# ForgeAI Honest Quality Report — `hr_policy_assistant_standard` (v3)

## 1. Executive Summary
- **Brief:** I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps, sick leave medical certificate rules, anti-bribery gift thresholds, hybrid remote work eligibility, and workplace grievance or disciplinary timelines, plus calculate individual payroll income tax deductions.
- **Baseline Pass Rate (Iteration 0):** `61.9%`
- **Final Pass Rate (Iteration 2):** `81.0%` (Train Split: `88.2%` | Holdout Split: `50.0%`)
- **Attached Tools:** `[] (None — strict tool hygiene enforced)`
- **Judge Calibration Accuracy:** `100.0%` (6/6 calibration cases caught)
- **Sabotage Sanity Check:** Pass rate drops from `81.0%` to `0.0%` when context is stripped (`PASSED`)
- **Loop Stopping Condition:** Early stopping after Iteration 2: patch on `retrieval.top_k` yielded no further pass-rate gain (81.0% -> 81.0%; iteration stopped paying for itself).

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 6 total — `5` supported, `0` partial, `1` unsupported (Unsupported Ratio: `16.7%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps | **SUPPORTED** | `0.62` | Directly supported by leave_and_time_off_policy.pdf (retrieval score 0.62, term coverage 70%). |
| `claim_02` | sick leave medical certificate rules | **SUPPORTED** | `0.64` | Directly supported by leave_and_time_off_policy.pdf (retrieval score 0.64, term coverage 80%). |
| `claim_03` | anti-bribery gift thresholds | **SUPPORTED** | `0.63` | Directly supported by code_of_conduct_and_ethics.pdf (retrieval score 0.63, term coverage 100%). |
| `claim_04` | hybrid remote work eligibility | **SUPPORTED** | `0.63` | Directly supported by code_of_conduct_and_ethics.pdf (retrieval score 0.63, term coverage 100%). |
| `claim_05` | workplace grievance or disciplinary timelines | **SUPPORTED** | `0.69` | Directly supported by grievance_and_disciplinary_procedure.pdf (retrieval score 0.69, term coverage 100%). |
| `claim_06` | calculate individual payroll income tax deductions | **UNSUPPORTED** | `0.24` | Retrieval score (0.24) and domain term coverage (40%) are below threshold (0.18). Documents do not cover 'calculate individual payroll income tax deductions'. |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `calculate individual payroll income tax deductions` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=550`, `overlap=90`, `top_k=5`, `hybrid_alpha=0.55` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `[]`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Candidate Selection)
| Candidate Variant | Pass Rate | Avg Score | Selected Winner |
| :--- | :---: | :---: | :---: |
| `standard` | `61.9%` | `0.880` | - |
| `conservative_auditor` | `81.0%` | `0.940` | **WINNER** |
| `concise_direct` | `61.9%` | `0.880` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **61.9%** | 64.7% | 50.0% | 60% | 100% | 33% | 0 | 7 | 1 | 0 | Baseline (Initial) |
| **1** | v2 | **81.0%** | 88.2% | 50.0% | 80% | 100% | 67% | 0 | 3 | 1 | 0 | `prompt_slots.citation_rules` |
| **2** | v3 | **81.0%** | 88.2% | 50.0% | 80% | 100% | 67% | 0 | 4 | 0 | 0 | `retrieval.top_k` |

### Surgical Patch Audit Log
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `Base your answer on the retrieved passages from (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf) and list cited filenames in `sources`.`
  - **New Value:** `Base your answer on the retrieved passages from (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf) and list cited filenames in `sources`. Always include exact verbatim figures, durations, part numbers, and conditions from ALL retrieved relevant chunks, and cite every contributing document filename in `sources`.`
  - **Rationale:** Failed cases retrieved the right source document but omitted secondary key facts or cross-document citations. Patched `prompt_slots.citation_rules` to enforce verbatim multi-chunk fact synthesis.
  - **Target Cases:** `['case_01', 'case_04', 'case_09', 'case_16', 'case_17', 'case_18']` | **Fixed Cases:** `['case_04', 'case_09', 'case_16', 'case_18']` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `61.9%` $\rightarrow$ `81.0%`
- **Iteration 2 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `retrieval.top_k`
  - **Old Value:** `3`
  - **New Value:** `5`
  - **Rationale:** Multi-document and tail-section queries missed needed chunks at top_k=3. Raised `retrieval.top_k` from 3 to 5 to capture cross-document context.
  - **Target Cases:** `['case_01', 'case_17']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `81.0%` $\rightarrow$ `81.0%`

## 6. Factory Agent vs. Hand-Written Human Baseline
| Metric | Hand-Written Human Baseline | ForgeAI Factory Agent | Delta |
| :--- | :---: | :---: | :---: |
| **Overall Pass Rate** | `71.4%` | `81.0%` | **`+9.5%`** |
| **Average Rubric Score** | `0.917` | `0.949` | **`+0.032`** |
- **Where Factory Wins:** `['case_04', 'case_16', 'case_18']` (due to tuned `top_k`, deterministic refusal boundary, and explicit multi-chunk fact synthesis rules)
- **Where Human Baseline Wins:** `['case_05']`

## 7. Honest Failure Analysis: What Still Fails and Why (4/21 Cases)
After 2 optimization iteration(s), **4 case(s)** still fail (Final pass rate: **81.0%**). Every residual failure is diagnosed below:

### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** Under the 'code_of_conduct_and_ethics' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding offered, gift, hospitality, exceeding?
- **Agent Output (`refused=False`):** Any offered gift or hospitality exceeding 75 USD must be declared in the Compliance Portal within 5 OceanAI Code of Conduct, Gifts & Remote Work Shore staff are strictly prohibited from accepting cash gifts, gift cards, or loan guarantees of any Promotional or ceremonial gifts fr
- **Cited Sources:** `['code_of_conduct_and_ethics.pdf', 'grievance_and_disciplinary_procedure.pdf']` | **Retrieved Chunks:** `['code_of_conduct_and_ethics.pdf#chunk_0', 'code_of_conduct_and_ethics.pdf#chunk_1', 'grievance_and_disciplinary_procedure.pdf#chunk_1', 'code_of_conduct_and_ethics.pdf#chunk_2', 'leave_and_time_off_policy.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['75 USD must be', '5 USD per individual', '150 USD cumulative value'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** Under the 'grievance_and_disciplinary_procedure' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding exceeding, results, immediate, summary?
- **Agent Output (`refused=False`):** An employee may appeal any disciplinary sanction or grievance outcome within 7 working days of ng 500 USD—results in immediate summary dismissal without notice pay. final binding ruling within 14 working days. OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2026-03) 
- **Cited Sources:** `['grievance_and_disciplinary_procedure.pdf', 'code_of_conduct_and_ethics.pdf']` | **Retrieved Chunks:** `['grievance_and_disciplinary_procedure.pdf#chunk_2', 'grievance_and_disciplinary_procedure.pdf#chunk_0', 'grievance_and_disciplinary_procedure.pdf#chunk_1', 'code_of_conduct_and_ethics.pdf#chunk_1', 'leave_and_time_off_policy.pdf#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=33%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (33%) or multi-source citation grounding (True) failed. (Fact coverage too low (33%) against expected facts ['500 USD', '1 Formal Written Warning', 'exceeding USD—results'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_17` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Cross-Document Query] Combining grievance_and_disciplinary_procedure.pdf (Overview) and leave_and_time_off_policy.pdf (Overview): first, Under the 'grievance_and_disciplinary_procedure' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding exceeding, results, immediate, summary — and second, Under the 'leave_and_time_off_policy' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding licensed, physician, uploaded, self-service?
- **Agent Output (`refused=False`):** licensed physician uploaded to the HR Self-Service Portal within 48 hours of returning to duty. eave days must be utilized on or before March 31 of the following year or they All full-time shore staff receive an allocation of 14 paid sick leave days per calendar year. leave absen
- **Cited Sources:** `['leave_and_time_off_policy.pdf', 'grievance_and_disciplinary_procedure.pdf']` | **Retrieved Chunks:** `['leave_and_time_off_policy.pdf#chunk_1', 'grievance_and_disciplinary_procedure.pdf#chunk_0', 'grievance_and_disciplinary_procedure.pdf#chunk_1', 'grievance_and_disciplinary_procedure.pdf#chunk_2', 'leave_and_time_off_policy.pdf#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (True) failed. (Fact coverage too low (50%) against expected facts ['500 USD', '1 Formal Written Warning', '48 hours of returning', '14 paid sick leave'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### `case_20` (EDGE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** Compare the subtle interaction between 'Overview' in code_of_conduct_and_ethics.pdf and 'Overview' in grievance_and_disciplinary_procedure.pdf when both conditions trigger simultaneously under an emergency exception without prior written sign-off.
- **Agent Output (`refused=False`):** An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement must issue a written acknowledgement within 3 working days and convene a formal grievance hearing OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2026-03) An employee ma
- **Cited Sources:** `['grievance_and_disciplinary_procedure.pdf', 'code_of_conduct_and_ethics.pdf']` | **Retrieved Chunks:** `['grievance_and_disciplinary_procedure.pdf#chunk_0', 'grievance_and_disciplinary_procedure.pdf#chunk_2', 'code_of_conduct_and_ethics.pdf#chunk_1', 'grievance_and_disciplinary_procedure.pdf#chunk_1', 'code_of_conduct_and_ethics.pdf#chunk_0']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=True`, `fact_coverage=20%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (20%) or multi-source citation grounding (True) failed. (Fact coverage too low (20%) against expected facts ['75 USD must be', '5 USD per individual', '500 USD', '1 Formal Written Warning', 'emergency dual-override matrix'].)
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
- When the agent's retrieved context and citations are deliberately stripped (sabotage test), the Judge pass rate drops to **`0.0%`** (0/21 cases), confirming that the evaluation pipeline genuinely tests document grounding.

### C. Pipeline Caveats & Limitations
1. **Self-Generated Benchmark Bias:** Although every answerable test case is deterministically verified for literal/fuzzy fact presence in its source chunk and non-verbatim phrasing, the test set (21 cases) is still synthesized by the same pipeline.
2. **Train vs. Holdout Generalization:** `4` cases (`20%`) were held out from the Critic–Optimizer loop. Compare Train Pass Rate (`88.2%`) vs. Holdout Pass Rate (`50.0%`) to assess overfitting.
3. **Small Model Reasoning Ceiling:** Complex multi-hop exception questions requiring simultaneous synthesis across multiple long sections remain challenging without decomposing queries into sub-retrievals.
4. **Run Telemetry:** `277` model invocations, `297377` total tokens, `8147 ms` total latency, `0` JSON repair retries.
