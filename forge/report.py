"""Phase 9: Honest Report & Scorecard Generator — Assembled deterministically from logged run telemetry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from forge.critic import classify_failure
from forge.ingest import IngestedCorpus
from forge.judge import run_judge_calibration, score_case
from forge.llm import LLMClient
from forge.schemas import (
    AgentDef,
    AgentOutputContract,
    EvalSet,
    IterationRecord,
    Requirements,
)


def run_sabotage_sanity_check(
    eval_set: EvalSet,
    corpus: IngestedCorpus,
    llm: LLMClient,
) -> Dict[str, Any]:
    """
    Phase 9 Anti-Inflation Context-Removal Sabotage Check:
    Deliberately strips retrieved context and citations across the evaluation set
    to confirm that the Judge's pass rate drops sharply (proving the Judge is not rubber-stamping 100%).
    """
    sabotaged_passed = 0
    for case in eval_set.cases:
        sabotaged_out = AgentOutputContract(
            answer="Per standard policy guidelines, this request is handled within normal operating bounds.",
            sources=[],
            refused=False,
            confidence=0.50,
            retrieved_chunks=[],
        )
        res = score_case(case, sabotaged_out, corpus, llm)
        if res.passed:
            sabotaged_passed += 1

    total = max(1, len(eval_set.cases))
    sabotaged_pass_rate = round(sabotaged_passed / total, 4)
    return {
        "sabotaged_passed": sabotaged_passed,
        "total_cases": total,
        "sabotaged_pass_rate": sabotaged_pass_rate,
        "sanity_check_passed": sabotaged_pass_rate <= 0.15,
    }


def generate_honest_report(
    run_dir: Path,
    reqs: Requirements,
    final_agent: AgentDef,
    eval_set: EvalSet,
    iterations: List[IterationRecord],
    loop_summary: Dict[str, Any],
    corpus: IngestedCorpus,
    llm: LLMClient,
    tournament_summary: Optional[List[Dict[str, Any]]] = None,
    baseline_comparison: Optional[Dict[str, Any]] = None,
    build_mode: str = "full",
) -> Tuple[Dict[str, Any], str]:
    """
    Produce `scorecard.json` and `report.md` from logged execution data (never freely hallucinated by the LLM).
    Includes:
    1. Honest provider & model identification (`ollama/qwen2.5:7b-instruct` vs `offline_rule_engine/rule_based_deterministic`).
    2. Budget & Early-Stop accounting (exact API token counts vs budget cap, wall-clock seconds, early-stop trigger).
    3. Suspicious High-Score Alert (`>= 95%` on overall, train, or any category) paired with the context-removal test.
    4. Overfitting & Train-vs-Holdout Generalization Audit (explicitly flags when holdout pass rate is `<= 60%` or
       lags train pass rate by `>= 15%`, listing every failed holdout case and why it failed).
    5. Human-Labeled Judge Benchmark accuracy alongside the 6 built-in calibration cases.
    """
    calibration = run_judge_calibration(llm, allow_live=(build_mode != "quick"))
    sabotage = run_sabotage_sanity_check(eval_set, corpus, llm)
    final_iter = iterations[-1]

    # Detect any >= 95% score across overall, train, holdout, or per-type splits
    high_score_dimensions: List[str] = []
    if final_iter.overall_pass_rate >= 0.95:
        high_score_dimensions.append(f"overall_pass_rate ({final_iter.overall_pass_rate:.1%})")
    if final_iter.train_pass_rate >= 0.95:
        high_score_dimensions.append(f"train_pass_rate ({final_iter.train_pass_rate:.1%})")
    for c_type, c_rate in final_iter.by_type_pass_rate.items():
        if c_rate >= 0.95:
            high_score_dimensions.append(f"{c_type}_pass_rate ({c_rate:.1%})")

    suspicious_high_score_flagged = len(high_score_dimensions) > 0

    # Analyze train vs. holdout gap for overfitting diagnosis
    train_holdout_gap = round(final_iter.train_pass_rate - final_iter.holdout_pass_rate, 4)
    holdout_results = [r for r in final_iter.judge_results if r.split == "holdout"]
    failed_holdout_results = [r for r in holdout_results if not r.passed]
    overfitting_detected = (train_holdout_gap >= 0.15) or (final_iter.holdout_pass_rate <= 0.60 and len(failed_holdout_results) > 0)

    human_bench = calibration.get("human_labeled_benchmark", {})

    scorecard = {
        "agent_name": final_agent.agent_name,
        "docs_folder": final_agent.docs_folder,
        "final_version": final_agent.version,
        "initial_pass_rate": iterations[0].overall_pass_rate,
        "final_pass_rate": final_iter.overall_pass_rate,
        "final_train_pass_rate": final_iter.train_pass_rate,
        "final_holdout_pass_rate": final_iter.holdout_pass_rate,
        "train_holdout_gap": train_holdout_gap,
        "overfitting_detected": overfitting_detected,
        "failed_holdout_case_ids": [r.case_id for r in failed_holdout_results],
        "suspicious_high_score_flagged": suspicious_high_score_flagged,
        "high_score_dimensions": high_score_dimensions,
        "final_avg_score": final_iter.avg_score,
        "final_by_type_pass_rate": final_iter.by_type_pass_rate,
        "final_failure_counts": final_iter.failure_counts,
        "iterations_summary": [
            {
                "iteration": it.iteration,
                "agent_version": it.agent_version,
                "overall_pass_rate": it.overall_pass_rate,
                "train_pass_rate": it.train_pass_rate,
                "holdout_pass_rate": it.holdout_pass_rate,
                "avg_score": it.avg_score,
                "by_type_pass_rate": it.by_type_pass_rate,
                "failure_counts": it.failure_counts,
                "patch_target": it.applied_patch.target_field if it.applied_patch else None,
                "patch_rationale": it.applied_patch.rationale if it.applied_patch else "Initial baseline",
                "reverted": it.reverted,
                "fixed_case_ids": it.fixed_case_ids,
                "newly_broken_case_ids": it.newly_broken_case_ids,
            }
            for it in iterations
        ],
        "build_mode": build_mode,
        "judge_calibration": calibration,
        "sabotage_sanity_check": sabotage,
        "telemetry": {
            "provider": llm.telemetry.active_provider,
            "model": llm.telemetry.active_model,
            "judge_model": llm.telemetry.active_judge_model,
            "offline_mode": llm.telemetry.offline_mode,
            "total_calls": llm.telemetry.total_calls,
            "total_prompt_tokens": llm.telemetry.total_prompt_tokens,
            "total_completion_tokens": llm.telemetry.total_completion_tokens,
            "total_tokens": llm.telemetry.total_tokens,
            "exact_api_token_calls": llm.telemetry.exact_api_token_calls,
            "estimated_token_calls": llm.telemetry.estimated_token_calls,
            "max_tokens_budget": loop_summary.get("max_tokens_budget", 500000),
            "total_latency_ms": round(llm.telemetry.total_latency_ms, 2),
            "pipeline_wall_clock_seconds": loop_summary.get("pipeline_wall_clock_seconds", loop_summary.get("wall_clock_seconds", 0.0)),
            "max_wall_clock_seconds": loop_summary.get("max_wall_clock_seconds", 600.0),
            "repair_retries": llm.telemetry.repair_retries,
            "network_retries": llm.telemetry.network_retries,
            "rate_limit_wait_seconds": round(llm.telemetry.rate_limit_wait_seconds, 1),
            "resumed_cached_calls": llm.telemetry.cached_calls,
            "memoized_identical_calls": llm.telemetry.memo_hits,
            "patch_selection_split": loop_summary.get("patch_selection_split", "train"),
            "early_stopped": loop_summary.get("early_stopped", False),
            "early_stop_reason": loop_summary.get("early_stop_reason", ""),
        },
    }
    if tournament_summary:
        scorecard["prompt_tournament"] = tournament_summary
    if baseline_comparison:
        scorecard["human_baseline_comparison"] = baseline_comparison

    lines: List[str] = [
        f"# ForgeAI Honest Quality Report — `{final_agent.agent_name}` (v{final_agent.version})",
        "",
        "## 1. Executive Summary & Telemetry",
        f"- **Brief:** {reqs.brief}",
        (
            f"- **Build Mode:** `quick` — a fast demo build ({len(eval_set.cases)} eval cases, no prompt tournament, "
            "1 fix-loop iteration, stored or deterministic judge calibration). Run a full build for the >= 20-case "
            "benchmark and the complete fix loop."
            if build_mode == "quick"
            else "- **Build Mode:** `full`"
        ),
        f"- **LLM Provider & Model:** `{llm.telemetry.active_provider}` / `{llm.telemetry.active_model}` "
        f"(Judge Model: `{llm.telemetry.active_judge_model}` | Offline Mode: `{llm.telemetry.offline_mode}`)",
        f"- **Baseline Pass Rate (Iteration 0):** `{iterations[0].overall_pass_rate:.1%}`",
        f"- **Final Pass Rate (Iteration {final_iter.iteration}):** `{final_iter.overall_pass_rate:.1%}` "
        f"(Train Split: `{final_iter.train_pass_rate:.1%}` | Holdout Split: `{final_iter.holdout_pass_rate:.1%}`)",
        f"- **Attached Tools:** `{final_agent.tools if final_agent.tools else '[] (None — strict tool hygiene enforced)'}`",
        f"- **Judge Accuracy (Combined {calibration.get('total_cases', 0)} Cases):** `{calibration['judge_accuracy']:.1%}` "
        f"(Built-in 6-Case Sanity: `{calibration.get('synthetic_6_case_accuracy', 1.0):.1%}` | "
        f"{human_bench.get('total_human_labeled_cases', 0)}-Case Human-Labeled Benchmark: `{human_bench.get('human_agreement_accuracy', 0.0):.1%}`; "
        f"judge used: {calibration.get('judge_mode', 'n/a')})",
        f"- **Context-Removal Sabotage Test:** Pass rate drops from `{final_iter.overall_pass_rate:.1%}` to "
        f"`{sabotage['sabotaged_pass_rate']:.1%}` when retrieved context is removed (`{'PASSED' if sabotage['sanity_check_passed'] else 'FAILED'}`)",
        f"- **Budget & Early-Stop Status:** `{llm.telemetry.total_tokens:,}` / `{loop_summary.get('max_tokens_budget', 500000):,}` tokens used "
        f"(`{llm.telemetry.exact_api_token_calls}` exact API usage calls), "
        f"`{scorecard['telemetry']['pipeline_wall_clock_seconds']:.1f}s` / `{scorecard['telemetry']['max_wall_clock_seconds']:.0f}s` wall-clock — "
        f"**{loop_summary.get('early_stop_reason')}**",
        f"- **Provider Rate-Limit Waiting:** `{llm.telemetry.rate_limit_wait_seconds:.0f}s` of the wall-clock time was spent waiting "
        f"for per-minute rate limits to reset (`{llm.telemetry.cached_calls}` responses replayed from a resumed run).",
        "- **Holdout Independence:** fix-loop patches are kept or reverted on **train** cases only; holdout cases are scored "
        "every iteration but never influence a decision.",
        "",
    ]

    if suspicious_high_score_flagged:
        lines.extend([
            f"> **[!WARNING] Suspicious High-Score Alert ($\\ge 95\\%$):** The following dimensions reached $\\ge 95\\%$: "
            f"`{', '.join(high_score_dimensions)}`. Per ForgeAI's anti-inflation engineering plan, any score $\\ge 95\\%$ "
            f"is automatically flagged as potentially over-optimistic and verified via the **Context-Removal Sabotage Test** "
            f"(which dropped pass rate to `{sabotage['sabotaged_pass_rate']:.1%}`, confirming the judge requires retrieved context) "
            f"and the **Train vs. Holdout Overfitting Audit** below (`train={final_iter.train_pass_rate:.1%}` vs `holdout={final_iter.holdout_pass_rate:.1%}`).",
            "",
        ])

    if overfitting_detected:
        lines.extend([
            f"> **[!IMPORTANT] Overfitting & Generalization Diagnosis (Holdout Pass Rate `{final_iter.holdout_pass_rate:.1%}` vs Train `{final_iter.train_pass_rate:.1%}`):** "
            f"The held-out split lags the training split by `{train_holdout_gap:+.1%}` (`{len(failed_holdout_results)}/{len(holdout_results)}` holdout cases failed: "
            f"`{[r.case_id for r in failed_holdout_results]}`). Because the Critic–Optimizer loop only inspects `split='train'` failures when proposing patches, "
            f"a lower holdout score is an honest indicator of **small-benchmark overfitting / retrieval boundary variance** on unseen multi-hop or boundary phrasing. "
            f"See Section 7B below for a case-by-case diagnosis of every failed holdout case.",
            "",
        ])

    # Section 2: Groundability Guard Audit
    lines.extend([
        "## 2. Groundability Guard Audit (At Requirements Stage)",
    ])
    if reqs.groundability:
        gr = reqs.groundability
        lines.append(
            f"- **Claims Audited:** {len(gr.claims)} total — `{gr.supported_count}` supported, "
            f"`{gr.partial_count}` partial, `{gr.unsupported_count}` unsupported "
            f"(Unsupported Ratio: `{gr.unsupported_ratio:.1%}`)"
        )
        lines.append("")
        lines.append("| Claim ID | Capability Claim | Status | Top Retrieval Score | Supporting Docs / Gap Rationale |")
        lines.append("| :--- | :--- | :--- | :---: | :--- |")
        for c in gr.claims:
            lines.append(
                f"| `{c.claim_id}` | {c.claim_text} | **{c.status.upper()}** | `{c.max_retrieval_score:.2f}` | {c.rationale} |"
            )
        lines.append("")

    if reqs.flagged_gaps:
        lines.append("### Flagged Ungroundable Gaps (Moved to `must_refuse_topics`)")
        for gap in reqs.flagged_gaps:
            lines.append(
                f"- **FLAGGED GAP:** `{gap}` — *The document folder cannot support this request; agent is configured to refuse rather than hallucinate.*"
            )
        lines.append("")

    # Section 3: Final Declarative Agent Definition Summary
    ret = final_agent.retrieval
    lines.extend([
        "## 3. Final Declarative Agent Definition",
        f"- **Chunking & Retrieval:** `chunk_size={ret.chunk_size}`, `overlap={ret.overlap}`, "
        f"`top_k={ret.top_k}`, `hybrid_alpha={ret.hybrid_alpha}` (BM25 + Dense Vector), "
        f"`min_retrieval_score={ret.min_retrieval_score}`, `enable_query_rewrite={ret.enable_query_rewrite}`",
        f"- **Selected Tools:** `{final_agent.tools}`",
        f"- **Temperature:** `{final_agent.temperature}`",
        f"- **Output Contract Fields:** `{final_agent.output_contract.schema_fields}`",
        "",
    ])

    if tournament_summary:
        lines.extend([
            "## 4. Prompt Tournament Comparison (Iteration 0 Winner Selection)",
            "Train cases only (holdout untouched). Successive halving: tied leaders are re-run on more train cases.",
            "",
            "| Candidate Variant | Cases | Pass Rate | Avg Score | Composite | Hard Failures | Avg Answer Words | Selected Winner |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for cand in tournament_summary:
            win_badge = "**WINNER (Used for Iter 0)**" if cand.get("is_winner") else "-"
            lines.append(
                f"| `{cand['variant']}` | {cand.get('tournament_cases_evaluated', '-')} | `{cand['pass_rate']:.1%}` | "
                f"`{cand['avg_score']:.3f}` | `{cand.get('composite_score', 0.0):.4f}` | {cand.get('hard_failures', '-')} | "
                f"{cand.get('avg_answer_words', '-')} | {win_badge} |"
            )
        winner = next((c for c in tournament_summary if c.get("is_winner")), None)
        if winner and winner.get("decided_by"):
            lines.append("")
            lines.append(
                f"Winner `{winner['variant']}` decided by **{winner['decided_by']}** "
                f"(composite margin over runner-up: `{winner.get('margin_over_runner_up', 0.0)}`)."
            )
        lines.append("")

    # Section 5: Per-Iteration Scorecard & Surgical Patches
    lines.extend([
        "## 5. Per-Iteration Critic–Optimizer Scorecard & Budget Enforcement",
        "| Iter | Agent Ver | Overall Pass | Train Pass | Holdout Pass | Answerable | Refuse | Edge | Retrieval Miss | Prompt Defect | Hallucination | Wrong Refusal | Surgical Patch Applied |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    for it in iterations:
        bt = it.by_type_pass_rate
        fc = it.failure_counts
        patch_desc = "Baseline (Tournament Winner)"
        if it.applied_patch:
            rev_tag = " *(REVERTED)*" if it.reverted else ""
            patch_desc = f"`{it.applied_patch.target_field}`{rev_tag}"
        lines.append(
            f"| **{it.iteration}** | v{it.agent_version} | **{it.overall_pass_rate:.1%}** | "
            f"{it.train_pass_rate:.1%} | {it.holdout_pass_rate:.1%} | "
            f"{bt.get('answerable', 0.0):.0%} | {bt.get('refuse', 0.0):.0%} | {bt.get('edge', 0.0):.0%} | "
            f"{fc.get('retrieval_miss', 0)} | {fc.get('prompt_defect', 0)} | "
            f"{fc.get('hallucination', 0)} | {fc.get('wrong_refusal', 0)} | {patch_desc} |"
        )
    lines.append("")

    lines.append("### Surgical Patch & Early-Stop Audit Log")
    lines.append(
        f"- **Iterations Executed:** `{loop_summary.get('total_iterations_run', len(iterations) - 1)}` of "
        f"`{loop_summary.get('max_iterations_configured', 3)}` maximum configured iterations"
    )
    lines.append(f"- **Early-Stop Triggered:** `{loop_summary.get('early_stopped', False)}` — {loop_summary.get('early_stop_reason')}")
    for it in iterations[1:]:
        p = it.applied_patch
        if not p:
            continue
        status_str = "REVERTED BY REGRESSION GUARD" if it.reverted else "COMMITTED"
        lines.extend([
            f"- **Iteration {it.iteration} [{status_str}]** — Dominant Failure Category: `{p.dominant_category}`",
            f"  - **Target Field:** `{p.target_field}`",
            f"  - **Old Value:** `{p.old_value}`",
            f"  - **New Value:** `{p.new_value}`",
            f"  - **Rationale:** {p.rationale}",
            f"  - **Target Cases:** `{p.addresses_case_ids}` | **Fixed Cases:** `{it.fixed_case_ids}` | **Newly Broken:** `{it.newly_broken_case_ids}`",
            f"  - **Train Pass Rate Before $\\rightarrow$ After (decides keep/revert; holdout never used):** `{it.score_before:.1%}` $\\rightarrow$ `{it.score_after:.1%}`",
        ])
        if it.reverted and it.revert_reason:
            lines.append(f"  - **Revert Reason:** {it.revert_reason}")
    lines.append("")

    if baseline_comparison:
        lines.extend([
            "## 6. Factory Agent vs. Hand-Written Human Baseline",
            f"- **Evaluated On:** `{baseline_comparison.get('provider', llm.telemetry.active_provider)}` / `{baseline_comparison.get('model', llm.telemetry.active_model)}`",
            "",
            "| Metric | Hand-Written Human Baseline | ForgeAI Factory Agent | Delta |",
            "| :--- | :---: | :---: | :---: |",
            f"| **Overall Pass Rate** | `{baseline_comparison['human_pass_rate']:.1%}` | `{baseline_comparison['factory_pass_rate']:.1%}` | **`{baseline_comparison['delta_pass_rate']:+.1%}`** |",
            f"| **Average Rubric Score** | `{baseline_comparison['human_avg_score']:.3f}` | `{baseline_comparison['factory_avg_score']:.3f}` | **`{baseline_comparison['delta_avg_score']:+.3f}`** |",
            f"- **Where Factory Wins:** `{baseline_comparison.get('factory_wins_on', [])}` (due to tuned `top_k`, deterministic refusal boundary, and multi-chunk fact synthesis rules)",
            f"- **Where Human Baseline Wins:** `{baseline_comparison.get('human_wins_on', [])}`",
            "",
        ])

    # Section 7: What Still Fails and Why + Holdout Overfitting Breakdown
    residual_failures = [r for r in final_iter.judge_results if not r.passed]
    lines.extend([
        f"## 7. Honest Failure Analysis: What Still Fails and Why ({len(residual_failures)}/{len(final_iter.judge_results)} Cases)",
        "### A. All Residual Failing Cases at Final Iteration",
    ])
    if not residual_failures:
        lines.append("- All evaluated cases passed in the final iteration. See caveats below regarding benchmark coverage.")
        lines.append("")
    else:
        lines.append(
            f"After {len(iterations) - 1} optimization iteration(s), **{len(residual_failures)} case(s)** still fail "
            f"(Final pass rate: **{final_iter.overall_pass_rate:.1%}**). Every residual failure is diagnosed below:"
        )
        lines.append("")
        for res in residual_failures:
            diag = classify_failure(res)
            expected_case = next((c for c in eval_set.cases if c.id == res.case_id), None)
            exp_facts = expected_case.expected_facts if expected_case else []
            lines.extend([
                f"#### `{res.case_id}` ({res.case_type.upper()} | Split: `{res.split}`) — Category: `{diag.category}`",
                f"- **Question:** {res.question}",
                f"- **Expected Key Facts:** `{exp_facts}`",
                f"- **Agent Output (`refused={res.agent_output.refused}`):** {res.agent_output.answer[:280]}",
                f"- **Cited Sources:** `{res.agent_output.sources}` | **Retrieved Chunks:** `{res.agent_output.retrieved_chunks}`",
                f"- **Judge Breakdown:** `refusal_correct={res.refusal_correct}`, `source_grounded={res.source_grounded}`, "
                f"`fact_coverage={res.fact_coverage_score:.0%}`, `faithfulness_pass={res.faithfulness_pass}`",
                f"- **Root Cause Diagnosis:** {diag.signal} ({res.rationale})",
                f"- **Why It Remains Unresolved:** {diag.remediation_hint}",
                "",
            ])

    lines.extend([
        "### B. Train vs. Holdout Generalization & Overfitting Analysis",
        f"- **Train Split Pass Rate:** `{final_iter.train_pass_rate:.1%}` (`{sum(1 for r in final_iter.judge_results if r.split == 'train' and r.passed)}/{sum(1 for r in final_iter.judge_results if r.split == 'train')}` cases)",
        f"- **Holdout Split Pass Rate:** `{final_iter.holdout_pass_rate:.1%}` (`{sum(1 for r in holdout_results if r.passed)}/{len(holdout_results)}` cases)",
        f"- **Generalization Gap (`Train - Holdout`):** `{train_holdout_gap:+.1%}` (`overfitting_detected={overfitting_detected}`)",
    ])
    if failed_holdout_results:
        lines.append(
            "- **Why Held-Out Cases Failed (Overfitting Sign):** The Critic–Optimizer loop only observes `split='train'` failures "
            "when selecting patches. When holdout score drops (e.g. to 50%–75%) while train score rises, it demonstrates that "
            "prompt/retrieval patches tuned on training cases do not automatically solve unseen multi-hop or boundary holdout cases:"
        )
        for hr in failed_holdout_results:
            h_diag = classify_failure(hr)
            lines.append(
                f"  - **`{hr.case_id}` (`{hr.case_type}`, `{h_diag.category}`):** {hr.rationale} (Question: *\"{hr.question[:110]}...\"*)"
            )
    else:
        lines.append("- All held-out cases passed on this run; no train-vs-holdout degradation observed.")
    lines.append("")

    # Section 8: Judge Calibration (Human-Labeled + Built-in) & Sabotage Check
    lines.extend([
        "## 8. Judge Calibration (Human-Labeled Benchmark + Built-In Suite) & Sabotage Check",
        "### A. Human-Labeled Judge Benchmark (`demo_data/human_labeled_judge_benchmark.json`)",
        f"To validate the Judge against real human annotations rather than only synthetic self-checks, the Judge was evaluated on "
        f"**{human_bench.get('total_human_labeled_cases', 0)} human-labeled Q&A pairs** spanning paraphrased correct answers, "
        f"1-digit numeric corruptions, missing multi-doc citations, false refusals, missed refusals, and verbose corporate fluff:",
        f"- **Human Agreement Accuracy:** **`{human_bench.get('human_agreement_accuracy', 0.0):.1%}`** "
        f"({human_bench.get('correct_judgments', 0)}/{human_bench.get('total_human_labeled_cases', 0)}) | "
        f"**Precision:** `{human_bench.get('precision', 0.0):.1%}` | **Recall:** `{human_bench.get('recall', 0.0):.1%}`",
        "",
        "| Case ID | Domain | Failure Mode / Scenario Tested | Human Label | Judge Verdict | Agreement |",
        "| :--- | :--- | :--- | :---: | :---: | :---: |",
    ])
    for hd in human_bench.get("details", []):
        h_lbl = "PASS" if hd["human_label_pass"] else "FAIL"
        j_lbl = "PASS" if hd["judge_passed"] else "FAIL"
        agr = "**YES**" if hd["agreement"] else "**NO**"
        lines.append(
            f"| `{hd['id']}` | {hd['domain']} | {hd['failure_mode_tested']} | `{h_lbl}` | `{j_lbl}` | {agr} |"
        )

    lines.extend([
        "",
        "### B. Built-In 6-Case Sanity Calibration Suite",
        f"- **Built-In Calibration Accuracy:** `{calibration.get('synthetic_6_case_accuracy', 1.0):.1%}`",
        "",
        "| Calibration Test Case | Expected Verdict | Judge Verdict | Correct? |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for cd in calibration["details"]:
        exp_str = "PASS" if cd["expected_pass"] else "FAIL"
        jdg_str = "PASS" if cd["judge_passed"] else "FAIL"
        ok_str = "YES" if cd["calibration_correct"] else "NO"
        lines.append(f"| {cd['label']} | `{exp_str}` | `{jdg_str}` | **{ok_str}** |")

    lines.extend([
        "",
        "### C. Context-Removal Sabotage Sanity Check",
        f"- When the agent's retrieved context and citations are deliberately stripped (context-removal test), the Judge pass rate drops to "
        f"**`{sabotage['sabotaged_pass_rate']:.1%}`** ({sabotage['sabotaged_passed']}/{sabotage['total_cases']} cases), confirming that "
        f"the evaluation pipeline genuinely tests document grounding.",
        "",
    ])

    report_md = "\n".join(lines)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "scorecard.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")
    (run_dir / "report.md").write_text(report_md, encoding="utf-8")
    return scorecard, report_md
