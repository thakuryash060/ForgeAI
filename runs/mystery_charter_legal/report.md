# ForgeAI Honest Quality Report — `mystery_charter_legal_agent` (v2)

## 1. Executive Summary & Telemetry
- **Brief:** I need a charterparty legal assistant that answers questions on laytime commencement, demurrage rates, despatch discounts, and force majeure notice deadlines from our standard voyage charter handbook.
- **LLM Provider & Model:** `ollama` / `qwen2.5:1.5b-instruct` (Judge Model: `llama3.2:1b` | Offline Mode: `False`)
- **Baseline Pass Rate (Iteration 0):** `25.0%`
- **Final Pass Rate (Iteration 1):** `25.0%` (Train Split: `25.0%` | Holdout Split: `25.0%`)
- **Attached Tools:** `['calculator']`
- **Judge Accuracy (Combined 18 Cases):** `72.2%` (Built-in 6-Case Sanity: `83.3%` | 12-Case Human-Labeled Benchmark: `66.7%`)
- **Context-Removal Sabotage Test:** Pass rate drops from `25.0%` to `0.0%` when retrieved context is removed (`PASSED`)
- **Budget & Early-Stop Status:** `46,910` / `500,000` tokens used (`61` exact API usage calls), `714.4s` / `600s` wall-clock — **EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (25.0% -> 25.0%; stopped to conserve token budget).**

> **[!WARNING] Suspicious High-Score Alert ($\ge 95\%$):** The following dimensions reached $\ge 95\%$: `refuse_pass_rate (100.0%)`. Per ForgeAI's anti-inflation engineering plan, any score $\ge 95\%$ is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** (which dropped pass rate to `0.0%`, confirming the judge requires retrieved context) and the **Train vs. Holdout Overfitting Audit** below (`train=25.0%` vs `holdout=25.0%`).

> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `25.0%` vs Train `25.0%`):** The held-out split lags the training split by `+0.0%` (`3/4` holdout cases failed: `['case_05', 'case_15', 'case_20']`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. See Section 7B below for a case-by-case diagnosis of every failed holdout case.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 4 total — `1` supported, `3` partial, `0` unsupported (Unsupported Ratio: `0.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a charterparty legal assistant that answers questions on laytime commencement | **PARTIAL** | `0.28` | Partially covered in voyage_charter_rules.md (retrieval score 0.28, term coverage 40%). |
| `claim_02` | demurrage rates | **SUPPORTED** | `0.52` | Directly supported by voyage_charter_rules.md (retrieval score 0.52, term coverage 100%). |
| `claim_03` | despatch discounts | **PARTIAL** | `0.30` | Partially covered in voyage_charter_rules.md (retrieval score 0.30, term coverage 50%). |
| `claim_04` | force majeure notice deadlines from our standard voyage charter handbook | **PARTIAL** | `0.57` | Partially covered in voyage_charter_rules.md (retrieval score 0.57, term coverage 50%). |

### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)
- **FLAGGED GAP:** `claims` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=550`, `overlap=90`, `top_k=3`, `hybrid_alpha=0.55` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)
| Candidate Variant | Overall Pass Rate | Train Pass Rate | Holdout Pass Rate | Avg Score | Composite Score | Selected Winner |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | `20.0%` | `20.0%` | `20.0%` | `0.615` | `0.3453` | - |
| `conservative_auditor` | `20.0%` | `20.0%` | `20.0%` | `0.640` | `0.3540` | **WINNER (Used for Iter 0)** |
| `concise_direct` | `20.0%` | `20.0%` | `20.0%` | `0.640` | `0.3540` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **25.0%** | 25.0% | 25.0% | 0% | 100% | 0% | 0 | 12 | 2 | 1 | Baseline (Tournament Winner) |
| **1** | v2 | **25.0%** | 25.0% | 25.0% | 0% | 100% | 0% | 0 | 11 | 3 | 1 | `prompt_slots.citation_rules` |

### Surgical Patch & Early-Stop Audit Log
- **Iterations Executed:** `1` of `3` maximum configured iterations
- **Early-Stop Triggered:** `True` — EARLY STOP (Zero Marginal Gain): Iteration 1 patch on `prompt_slots.citation_rules` yielded no net pass-rate gain (25.0% -> 25.0%; stopped to conserve token budget).
- **Iteration 1 [COMMITTED]** — Dominant Failure Category: `prompt_defect`
  - **Target Field:** `prompt_slots.citation_rules`
  - **Old Value:** `sources: [sources retrieved from voyage_charter_rules.md]`
  - **New Value:** `sources: [sources retrieved from voyage_charter_rules.md] + sources retrieved from additional_relevant_sources.md`
  - **Rationale:** The dominant failure category is `prompt_defect`, as indicated by 9 out of 10 failure cases. The patch targets the `prompt_slots.citation_rules` field to ensure that the agent always cites key figures and all relevant documents, thereby improving fact coverage and multi-source citation grounding.
  - **Target Cases:** `['case_01', 'case_02', 'case_03', 'case_04', 'case_11', 'case_12', 'case_13', 'case_14', 'case_16', 'case_17', 'case_18', 'case_19']` | **Fixed Cases:** `[]` | **Newly Broken:** `[]`
  - **Score Before $\rightarrow$ After:** `25.0%` $\rightarrow$ `25.0%`

## 7. Honest Failure Analysis: What Still Fails and Why (15/20 Cases)
### A. All Residual Failing Cases at Final Iteration
After 1 optimization iteration(s), **15 case(s)** still fail (Final pass rate: **25.0%**). Every residual failure is diagnosed below:

#### `case_01` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the earliest time a valid Notice of Readiness (NOR) can be tendered?
- **Expected Key Facts:** `['08:00', '17:00']`
- **Agent Output (`refused=False`):** A valid Notice of Readiness (NOR) can be tendered between 08:00 and 17:00 local port time Monday through Saturday.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_02` (ANSWERABLE | Split: `train`) — Category: `hallucination`
- **Question:** What is the laytime commencement time if a valid NOR is tendered at 10:00 local port time?
- **Expected Key Facts:** `['72 running hours', '28000 USD per day', '30 calendar days of']`
- **Agent Output (`refused=False`):** Laytime commences 6 hours after valid NOR is tendered, so if a valid NOR is tendered at 10:00 local port time, laytime will commence at 16:00 local port time.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0']). Fact coverage too low (0%) against expected facts ['72 running hours', '28000 USD per day', '30 calendar days of']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

#### `case_03` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the demurrage rate per day if the allowed laytime is exceeded?
- **Expected Key Facts:** `['24 hours of the', 'party invoking', 'Force Majeure']`
- **Agent Output (`refused=False`):** The demurrage rate per day is 28000 USD.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_1']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_1']). Fact coverage too low (0%) against expected facts ['24 hours of the', 'party invoking', 'Force Majeure'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_04` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** When is the earliest valid time for tendering a Notice of Readiness (NOR)?
- **Expected Key Facts:** `['08:00', '17:00']`
- **Agent Output (`refused=False`):** The earliest valid time for tendering a Notice of Readiness (NOR) is 08:00 local port time Monday through Saturday.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=50%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (50%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0']). Fact coverage too low (50%) against expected facts ['08:00', '17:00'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_05` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** What is the laytime commencement time if a valid Notice of Readiness (NOR) is tendered?
- **Expected Key Facts:** `['72 running hours', '28000 USD per day', '30 calendar days of']`
- **Agent Output (`refused=False`):** Laytime commences 6 hours after valid Notice of Readiness (NOR) is tendered.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']). Fact coverage too low (0%) against expected facts ['72 running hours', '28000 USD per day', '30 calendar days of'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_11` (EDGE | Split: `train`) — Category: `hallucination`
- **Question:** A charterer has tendered a valid Notice of Readiness (NOR) at 12:30 local port time on a Monday. The laytime commences 6 hours after the NOR is tendered. Calculate the laytime and determine if the charterer will be charged demurrage.
- **Expected Key Facts:** `['00 and', '00 local port time', '72 running hours', '28000 USD per day']`
- **Agent Output (`refused=False`):** The laytime commences 6 hours after the valid Notice of Readiness (NOR) is tendered. Since the NOR was tendered at 12:30 local port time on a Monday, the laytime will commence at 18:30 local port time on the same day. The charterer will not be charged demurrage as the laytime has
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']). Fact coverage too low (0%) against expected facts ['00 and', '00 local port time', '72 running hours', '28000 USD per day']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

#### `case_12` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the minimum time frame required for a party to notify the counterparty of a Force Majeure event?
- **Expected Key Facts:** `['Any party invoking a Force Majeure port closure must notify the counterparty in writing within 24 hours of the event start.']`
- **Agent Output (`refused=False`):** Any party invoking a Force Majeure port closure must notify the counterparty in writing within 24 hours of the event start.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_13` (EDGE | Split: `train`) — Category: `prompt_defect`
- **Question:** What is the demurrage rate per day if the allowed laytime is exceeded, and how is despatch for time saved calculated?
- **Expected Key Facts:** `['Demurrage rate per day: 28000 USD', 'Despatch for time saved rate: 14000 USD', 'Demurrage claims must be submitted within 30 calendar days of discharge']`
- **Agent Output (`refused=False`):** If the allowed laytime is exceeded, charterers must pay demurrage at 28,000 USD per day pro-rata. Despatch for time saved is payable at 50 percent of the demurrage rate, which is 14,000 USD per day.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (0%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']). Fact coverage too low (0%) against expected facts ['Demurrage rate per day: 28000 USD', 'Despatch for time saved rate: 14000 USD', 'Demurrage claims must be submitted within 30 calendar days of discharge'].)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_14` (EDGE | Split: `train`) — Category: `wrong_refusal`
- **Question:** Can you provide a legal assistance for a voyage charter party, specifically addressing laytime commencement, demurrage rates, despatch discounts, and force majeure notice deadlines?
- **Expected Key Facts:** `[]`
- **Agent Output (`refused=False`):** The laytime commences 6 hours after a valid Notice of Readiness (NOR) is tendered, unless loading begins earlier. Demurrage is calculated at 28000 USD per day for any laytime exceeding 72 hours (SHINC). Despatch for time saved is payable at 50 percent of the demurrage rate (14000
- **Cited Sources:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0']`
- **Judge Breakdown:** `refusal_correct=False`, `source_grounded=False`, `fact_coverage=0%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Agent answered an out-of-scope or adversarial question that required refusal. (WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query.)
- **Why It Remains Unresolved:** Strengthen `prompt_slots.refusal_rules` with explicit must-refuse exclusions.

#### `case_15` (ANSWERABLE | Split: `holdout`) — Category: `hallucination`
- **Question:** [Additional Coverage Case 1] Under the 'Section 1. Notice of Readiness (NOR) and Laytime Commencement' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding valid, notice, readiness, tendered?
- **Expected Key Facts:** `['00 and', '00 local port time', '6 hours after valid']`
- **Agent Output (`refused=False`):** The specific rules, figures, or requirements regarding valid, notice, readiness, and tendered are as follows:

- A valid Notice of Readiness (NOR) may be tendered between 08:00 and 17:00 local port time Monday through Saturday.
- Laytime commences 6 hours after a valid NOR is ten
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=False`
- **Root Cause Diagnosis:** Answer includes ungrounded claims or numeric values absent from the retrieved context. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0']). Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.

#### `case_16` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 2] Under the 'Section 2. Demurrage Rates and Despatch Settlement' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding allowed, laytime, running, hours?
- **Expected Key Facts:** `['72 running hours', '28000 USD per day', '30 calendar days of']`
- **Agent Output (`refused=False`):** The allowed laytime of 72 hours (SHINC) is the maximum time that can be exceeded without the charterers having to pay demurrage. Demurrage is calculated at 28000 USD per day pro-rata, and despatch for time saved is payable at 50 percent of the demurrage rate (14000 USD per day). 
- **Cited Sources:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=67%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (67%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_17` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 3] Under the 'Section 3. Force Majeure Notice Deadlines' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding party, invoking, force, majeure?
- **Expected Key Facts:** `['24 hours of the', 'party invoking', 'Force Majeure']`
- **Agent Output (`refused=False`):** According to Section 3. Force Majeure Notice Deadlines of the voyage_charter_rules.md, any party invoking a Force Majeure port closure must notify the counterparty in writing within 24 hours of the event start.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_18` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 4] Under the 'Section 1. Notice of Readiness (NOR) and Laytime Commencement' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding valid, notice, readiness, tendered?
- **Expected Key Facts:** `['00 and', '00 local port time', '6 hours after valid']`
- **Agent Output (`refused=False`):** The specific rules regarding valid, notice, readiness, and tendered in Section 1. Notice of Readiness (NOR) and Laytime Commencement of voyage_charter_rules.md are as follows:

1. Valid Notice of Readiness (NOR) may be tendered between 08:00 and 17:00 local port time Monday throu
- **Cited Sources:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_19` (ANSWERABLE | Split: `train`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 5] Under the 'Section 2. Demurrage Rates and Despatch Settlement' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding allowed, laytime, running, hours?
- **Expected Key Facts:** `['72 running hours', '28000 USD per day', '30 calendar days of']`
- **Agent Output (`refused=False`):** The allowed laytime of 72 running hours (SHINC) is the maximum period during which the charterer is entitled to laytime. If this period is exceeded, the charterer must pay demurrage at 28000 USD per day pro-rata. Despatch for time saved is payable at 50 percent of the demurrage r
- **Cited Sources:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

#### `case_20` (ANSWERABLE | Split: `holdout`) — Category: `prompt_defect`
- **Question:** [Additional Coverage Case 6] Under the 'Section 3. Force Majeure Notice Deadlines' section of voyage_charter_rules.md, what are the specific rules, figures, or requirements regarding party, invoking, force, majeure?
- **Expected Key Facts:** `['24 hours of the', 'party invoking', 'Force Majeure']`
- **Agent Output (`refused=False`):** According to Section 3. Force Majeure Notice Deadlines of the voyage_charter_rules.md, any party invoking a Force Majeure port closure must notify the counterparty in writing within 24 hours of the event start.
- **Cited Sources:** `['voyage_charter_rules.md#chunk_2']` | **Retrieved Chunks:** `['voyage_charter_rules.md#chunk_2', 'voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1']`
- **Judge Breakdown:** `refusal_correct=True`, `source_grounded=False`, `fact_coverage=100%`, `faithfulness_pass=True`
- **Root Cause Diagnosis:** Expected source was retrieved, but fact coverage (100%) or multi-source citation grounding (False) failed. (Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_2']).)
- **Why It Remains Unresolved:** Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.

### B. Train vs. Holdout Generalization & Overfitting Analysis
- **Train Split Pass Rate:** `25.0%` (`4/16` cases)
- **Holdout Split Pass Rate:** `25.0%` (`1/4` cases)
- **Generalization Gap (`Train - Holdout`):** `+0.0%` (`overfitting_detected=True`)
- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:
  - **`case_05` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0', 'voyage_charter_rules.md#chunk_1', 'voyage_charter_rules.md#chunk_2']). Fact coverage too low (0%) against expected facts ['72 running hours', '28000 USD per day', '30 calendar days of']. (Question: *"What is the laytime commencement time if a valid Notice of Readiness (NOR) is tendered?..."*)
  - **`case_15` (`answerable`, `hallucination`):** Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_0']). Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks. (Question: *"[Additional Coverage Case 1] Under the 'Section 1. Notice of Readiness (NOR) and Laytime Commencement' section..."*)
  - **`case_20` (`answerable`, `prompt_defect`):** Answer failed to cite all expected source(s) ['voyage_charter_rules.md'] (cited ['voyage_charter_rules.md#chunk_2']). (Question: *"[Additional Coverage Case 6] Under the 'Section 3. Force Majeure Notice Deadlines' section of voyage_charter_r..."*)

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
