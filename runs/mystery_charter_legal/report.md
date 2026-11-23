# ForgeAI Honest Quality Report — `mystery_charter_legal_agent_standard` (v1)

## 1. Executive Summary
- **Brief:** I need a charterparty legal assistant that answers questions on laytime commencement, demurrage rates, despatch discounts, and force majeure notice deadlines from our standard voyage charter handbook.
- **Baseline Pass Rate (Iteration 0):** `100.0%`
- **Final Pass Rate (Iteration 0):** `100.0%` (Train Split: `100.0%` | Holdout Split: `100.0%`)
- **Attached Tools:** `['calculator']`
- **Judge Calibration Accuracy:** `100.0%` (6/6 calibration cases caught)
- **Sabotage Sanity Check:** Pass rate drops from `100.0%` to `0.0%` when context is stripped (`PASSED`)
- **Loop Stopping Condition:** All train evaluation cases passed at Iteration 0.

> **WARNING (High Score Alert):** The final pass rate is $\ge 95\%$. In accordance with ForgeAI's honest reporting policy, high scores on self-generated evaluations must be treated with skepticism. Inspect the holdout split and sabotage sanity check below.

## 2. Groundability Guard Audit (At Requirements Stage)
- **Claims Audited:** 4 total — `2` supported, `2` partial, `0` unsupported (Unsupported Ratio: `0.0%`)

| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need a charterparty legal assistant that answers questions on laytime commencement | **PARTIAL** | `0.35` | Partially covered in voyage_charter_rules.md (retrieval score 0.35, term coverage 33%). |
| `claim_02` | demurrage rates | **SUPPORTED** | `0.56` | Directly supported by voyage_charter_rules.md (retrieval score 0.56, term coverage 100%). |
| `claim_03` | despatch discounts | **SUPPORTED** | `0.33` | Directly supported by voyage_charter_rules.md (retrieval score 0.33, term coverage 50%). |
| `claim_04` | force majeure notice deadlines from our standard voyage charter handbook | **PARTIAL** | `0.64` | Partially covered in voyage_charter_rules.md (retrieval score 0.64, term coverage 44%). |

## 3. Final Declarative Agent Definition
- **Chunking & Retrieval:** `chunk_size=550`, `overlap=90`, `top_k=3`, `hybrid_alpha=0.55` (BM25 + Dense Vector), `min_retrieval_score=0.14`, `enable_query_rewrite=False`
- **Selected Tools:** `['calculator']`
- **Temperature:** `0.1`
- **Output Contract Fields:** `['answer', 'sources', 'refused', 'confidence', 'tool_calls']`

## 4. Prompt Tournament Comparison (Iteration 0 Candidate Selection)
| Candidate Variant | Pass Rate | Avg Score | Selected Winner |
| :--- | :---: | :---: | :---: |
| `standard` | `100.0%` | `0.957` | - |
| `conservative_auditor` | `100.0%` | `0.997` | **WINNER** |
| `concise_direct` | `100.0%` | `0.957` | - |

## 5. Per-Iteration Critic–Optimizer Scorecard
| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | v1 | **100.0%** | 100.0% | 100.0% | 100% | 100% | 100% | 0 | 0 | 0 | 0 | Baseline (Initial) |

### Surgical Patch Audit Log

## 7. Honest Failure Analysis: What Still Fails and Why (0/20 Cases)
- All evaluated cases passed in the final iteration. See caveats below regarding benchmark coverage.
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
2. **Train vs. Holdout Generalization:** `4` cases (`20%`) were held out from the Critic–Optimizer loop. Compare Train Pass Rate (`100.0%`) vs. Holdout Pass Rate (`100.0%`) to assess overfitting.
3. **Small Model Reasoning Ceiling:** Complex multi-hop exception questions requiring simultaneous synthesis across multiple long sections remain challenging without decomposing queries into sub-retrievals.
4. **Run Telemetry:** `140` model invocations, `115455` total tokens, `5598 ms` total latency, `0` JSON repair retries.
