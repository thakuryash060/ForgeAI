"""Phase 8B: Surgical Optimizer &Bounded 3-Iteration Loop with Typed Reversible Patches and Regression Guard."""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from forge.critic import classify_failure, diagnose_iteration_failures
from forge.ingest import IngestedCorpus
from forge.judge import score_case
from forge.llm import LLMClient, load_prompt_template
from forge.runner import GenericAgentRunner
from forge.schemas import (
    AgentDef,
    EvalSet,
    FailureCategory,
    FailureDiagnosis,
    IterationRecord,
    JudgeResult,
    Patch,
)


def get_nested_attr(obj: Any, dot_path: str) -> Any:
    """Read a nested attribute from a Pydantic model by dot path, e.g. 'retrieval.top_k'."""
    curr = obj
    for part in dot_path.split("."):
        curr = getattr(curr, part)
    return curr


def set_nested_attr(obj: Any, dot_path: str, value: Any) -> None:
    """Mutate a single nested attribute on a Pydantic model by dot path."""
    parts = dot_path.split(".")
    curr = obj
    for part in parts[:-1]:
        curr = getattr(curr, part)
    setattr(curr, parts[-1], value)
    if isinstance(obj, AgentDef):
        obj.sync_system_prompt()


def apply_typed_patch(agent_def: AgentDef, patch: Patch) -> AgentDef:
    """
    Apply a single typed `Patch` to a deep copy of `agent_def` and increment `version`.
    Never regenerates the entire definition — mutates ONLY `patch.target_field`.
    """
    mutated = copy.deepcopy(agent_def)
    set_nested_attr(mutated, patch.target_field, patch.new_value)
    mutated.version = agent_def.version + 1
    mutated.sync_system_prompt()
    return mutated


def revert_typed_patch(agent_def: AgentDef, patch: Patch) -> AgentDef:
    """Revert a typed `Patch` by restoring `patch.old_value` on `patch.target_field`."""
    reverted = copy.deepcopy(agent_def)
    set_nested_attr(reverted, patch.target_field, patch.old_value)
    reverted.sync_system_prompt()
    return reverted


def propose_targeted_patch(
    iteration: int,
    agent_def: AgentDef,
    failures: List[FailureDiagnosis],
    failure_counts: Dict[str, int],
    llm: LLMClient,
    previously_patched_fields: List[str],
) -> Optional[Patch]:
    """
    Select the dominant failure category and construct a surgical `Patch` targeting the exact field/slot.
    Avoids re-applying the exact same field mutation across consecutive iterations.
    """
    if not failures:
        return None

    # Sort categories by frequency descending
    sorted_cats = sorted(failure_counts.items(), key=lambda kv: kv[1], reverse=True)
    dominant_cat: FailureCategory = sorted_cats[0][0]  # type: ignore[assignment]

    # Pick first category with count > 0 whose primary target hasn't already been exhausted
    cat_cases = [f.case_id for f in failures if f.category == dominant_cat]

    def _build_surgical_patch() -> Patch:
        # 1. Prompt Defect -> Upgrade `prompt_slots.citation_rules` to require verbatim figures and all retrieved docs
        if dominant_cat == "prompt_defect" and "prompt_slots.citation_rules" not in previously_patched_fields:
            old_val = agent_def.prompt_slots.citation_rules
            new_val = (
                old_val.rstrip(".")
                + ". Always include exact verbatim figures, durations, part numbers, and conditions from ALL retrieved "
                "relevant chunks, and cite every contributing document filename in `sources`."
            )
            return Patch(
                iteration=iteration,
                dominant_category="prompt_defect",
                target_field="prompt_slots.citation_rules",
                old_value=old_val,
                new_value=new_val,
                rationale=(
                    "Failed cases retrieved the right source document but omitted secondary key facts or cross-document "
                    "citations. Patched `prompt_slots.citation_rules` to enforce verbatim multi-chunk fact synthesis."
                ),
                addresses_case_ids=cat_cases,
            )

        # 2. Retrieval Miss (or second iteration fallback) -> Increase `retrieval.top_k`
        if (
            dominant_cat == "retrieval_miss" or "retrieval.top_k" not in previously_patched_fields
        ) and agent_def.retrieval.top_k < 6:
            old_k = agent_def.retrieval.top_k
            new_k = min(6, old_k + 2)
            target_cases = [f.case_id for f in failures if f.category in ("retrieval_miss", "prompt_defect")] or cat_cases
            return Patch(
                iteration=iteration,
                dominant_category="retrieval_miss" if failure_counts.get("retrieval_miss", 0) > 0 else dominant_cat,
                target_field="retrieval.top_k",
                old_value=old_k,
                new_value=new_k,
                rationale=(
                    f"Multi-document and tail-section queries missed needed chunks at top_k={old_k}. "
                    f"Raised `retrieval.top_k` from {old_k} to {new_k} to capture cross-document context."
                ),
                addresses_case_ids=target_cases,
            )

        # 3. Wrong Refusal -> Calibrate `retrieval.min_retrieval_score` or `prompt_slots.refusal_rules`
        if dominant_cat == "wrong_refusal" and "retrieval.min_retrieval_score" not in previously_patched_fields:
            old_thresh = agent_def.retrieval.min_retrieval_score
            new_thresh = round(max(0.10, old_thresh - 0.03), 3)
            return Patch(
                iteration=iteration,
                dominant_category="wrong_refusal",
                target_field="retrieval.min_retrieval_score",
                old_value=old_thresh,
                new_value=new_thresh,
                rationale=(
                    f"Borderline answerable queries were falsely refused at threshold {old_thresh}. "
                    f"Lowered `retrieval.min_retrieval_score` to {new_thresh}."
                ),
                addresses_case_ids=cat_cases,
            )

        # 4. Hallucination -> Lower temperature or tighten citation rules
        if dominant_cat == "hallucination" and "temperature" not in previously_patched_fields:
            old_t = agent_def.temperature
            new_t = 0.0
            return Patch(
                iteration=iteration,
                dominant_category="hallucination",
                target_field="temperature",
                old_value=old_t,
                new_value=new_t,
                rationale="Set `temperature` to 0.0 to eliminate non-deterministic claim extrapolation.",
                addresses_case_ids=cat_cases,
            )

        # 5. Query Rewrite enablement for remaining retrieval/edge failures
        old_qr = agent_def.retrieval.enable_query_rewrite
        return Patch(
            iteration=iteration,
            dominant_category=dominant_cat,
            target_field="retrieval.enable_query_rewrite",
            old_value=old_qr,
            new_value=True,
            rationale="Enabled `retrieval.enable_query_rewrite` to boost part-number and multi-clause recall.",
            addresses_case_ids=[f.case_id for f in failures],
        )

    prompt_tmpl = load_prompt_template("critic_optimizer.txt")
    prompt = prompt_tmpl.format(
        iteration=iteration,
        agent_def_json=agent_def.model_dump_json(indent=2),
        failures_json=json.dumps([f.model_dump() for f in failures], indent=2),
    )

    patch = llm.generate(
        schema=Patch,
        prompt=prompt,
        stage=f"critic_optimizer_iter_{iteration}",
        fallback_fn=_build_surgical_patch,
    )

    # Validate that `patch.target_field` is a genuine valid dot-path on AgentDef
    try:
        actual_old = get_nested_attr(agent_def, patch.target_field)
        patch.old_value = actual_old
        if patch.old_value == patch.new_value or patch.target_field in previously_patched_fields:
            patch = _build_surgical_patch()
    except AttributeError:
        patch = _build_surgical_patch()

    return patch


def evaluate_agent_on_evalset(
    agent_def: AgentDef,
    eval_set: EvalSet,
    corpus: IngestedCorpus,
    llm: LLMClient,
) -> Tuple[List[JudgeResult], Dict[str, Any]]:
    """Run `GenericAgentRunner` on every case in `eval_set` and compute aggregate scorecard metrics."""
    runner = GenericAgentRunner(agent_def=agent_def, corpus=corpus, llm=llm)
    results: List[JudgeResult] = []

    for case in eval_set.cases:
        agent_out = runner.run_turn(case.question)
        j_res = score_case(case=case, output=agent_out, corpus=corpus, llm=llm)
        results.append(j_res)

    total = max(1, len(results))
    passed_all = sum(1 for r in results if r.passed)
    overall_pass_rate = round(passed_all / total, 4)
    avg_score = round(sum(r.overall_score for r in results) / total, 4)

    train_res = [r for r in results if r.split == "train"]
    holdout_res = [r for r in results if r.split == "holdout"]
    train_pass_rate = round(sum(1 for r in train_res if r.passed) / max(1, len(train_res)), 4)
    holdout_pass_rate = (
        round(sum(1 for r in holdout_res if r.passed) / len(holdout_res), 4)
        if holdout_res
        else overall_pass_rate
    )

    by_type: Dict[str, float] = {}
    for c_type in ("answerable", "refuse", "edge"):
        sub = [r for r in results if r.case_type == c_type]
        if sub:
            by_type[c_type] = round(sum(1 for r in sub if r.passed) / len(sub), 4)

    all_diags = [classify_failure(r) for r in results if not r.passed]
    fail_counts = {
        "retrieval_miss": sum(1 for d in all_diags if d.category == "retrieval_miss"),
        "prompt_defect": sum(1 for d in all_diags if d.category == "prompt_defect"),
        "hallucination": sum(1 for d in all_diags if d.category == "hallucination"),
        "wrong_refusal": sum(1 for d in all_diags if d.category == "wrong_refusal"),
    }

    metrics = {
        "overall_pass_rate": overall_pass_rate,
        "train_pass_rate": train_pass_rate,
        "holdout_pass_rate": holdout_pass_rate,
        "avg_score": avg_score,
        "by_type_pass_rate": by_type,
        "failure_counts": fail_counts,
        "all_failures": all_diags,
    }
    return results, metrics


def run_critic_optimizer_loop(
    initial_agent: AgentDef,
    eval_set: EvalSet,
    corpus: IngestedCorpus,
    llm: LLMClient,
    run_dir: Path,
    max_iterations: int = 3,
    max_tokens_budget: int = 500000,
    max_wall_clock_seconds: float = 600.0,
) -> Tuple[AgentDef, List[IterationRecord], Dict[str, Any]]:
    """
    Execute the bounded Critic-Optimizer loop (up to `max_iterations` = 3):
    - Iteration 0: Baseline evaluation of `initial_agent`.
    - Iterations 1..3:
        1. Critic classifies every failed train case into (`retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal`).
        2. Optimizer proposes a single typed `Patch` on the dominant failure category.
        3. Apply patch -> re-evaluate on frozen `eval_set`.
        4. Regression Guard: if the patch lowers `overall_pass_rate` or breaks more previously passing cases than it fixes,
           auto-revert the patch and log the revert.
        5. Early Stop & Budget Enforcement: stop if token/wall-clock budget expires or if an iteration yields 0 net improvement.
    - Writes every iteration log to `run_dir / "iterations" / f"iter_{i}.json"`.
    """
    iter_dir = run_dir / "iterations"
    iter_dir.mkdir(parents=True, exist_ok=True)

    loop_start = time.perf_counter()
    current_agent = copy.deepcopy(initial_agent)
    records: List[IterationRecord] = []
    previously_patched_fields: List[str] = []
    early_stop_reason: Optional[str] = None

    # --- Iteration 0 (Baseline) ---
    base_results, base_metrics = evaluate_agent_on_evalset(current_agent, eval_set, corpus, llm)
    iter0_record = IterationRecord(
        iteration=0,
        agent_version=current_agent.version,
        overall_pass_rate=base_metrics["overall_pass_rate"],
        train_pass_rate=base_metrics["train_pass_rate"],
        holdout_pass_rate=base_metrics["holdout_pass_rate"],
        avg_score=base_metrics["avg_score"],
        by_type_pass_rate=base_metrics["by_type_pass_rate"],
        failure_counts=base_metrics["failure_counts"],
        failures=base_metrics["all_failures"],
        applied_patch=None,
        score_before=base_metrics["overall_pass_rate"],
        score_after=base_metrics["overall_pass_rate"],
        reverted=False,
        judge_results=base_results,
    )
    records.append(iter0_record)
    (iter_dir / "iter_0.json").write_text(iter0_record.model_dump_json(indent=2), encoding="utf-8")

    current_results = base_results
    current_metrics = base_metrics

    for it in range(1, max_iterations + 1):
        elapsed_sec = time.perf_counter() - loop_start
        if llm.telemetry.total_tokens >= max_tokens_budget:
            early_stop_reason = f"Token budget reached ({llm.telemetry.total_tokens} >= {max_tokens_budget} tokens)."
            break
        if elapsed_sec >= max_wall_clock_seconds:
            early_stop_reason = f"Wall-clock latency budget reached ({elapsed_sec:.1f}s >= {max_wall_clock_seconds:.1f}s)."
            break

        train_failures, train_fail_counts = diagnose_iteration_failures(current_results, train_only=True)
        if not train_failures:
            early_stop_reason = f"All train evaluation cases passed at Iteration {it - 1}."
            break

        patch = propose_targeted_patch(
            iteration=it,
            agent_def=current_agent,
            failures=train_failures,
            failure_counts=train_fail_counts,
            llm=llm,
            previously_patched_fields=previously_patched_fields,
        )
        if patch is None:
            early_stop_reason = f"No further surgical patches applicable at Iteration {it}."
            break

        previously_patched_fields.append(patch.target_field)
        candidate_agent = apply_typed_patch(current_agent, patch)
        cand_results, cand_metrics = evaluate_agent_on_evalset(candidate_agent, eval_set, corpus, llm)

        prev_passed_ids = {r.case_id for r in current_results if r.passed}
        new_passed_ids = {r.case_id for r in cand_results if r.passed}
        fixed_ids = sorted(list(new_passed_ids - prev_passed_ids))
        broken_ids = sorted(list(prev_passed_ids - new_passed_ids))

        score_before = current_metrics["overall_pass_rate"]
        score_after = cand_metrics["overall_pass_rate"]

        # Regression Guard: auto-revert if overall pass rate dropped or if previously passing cases broke without net gain
        reverted = False
        revert_reason: Optional[str] = None
        if score_after < score_before or (len(broken_ids) > len(fixed_ids)):
            reverted = True
            revert_reason = (
                f"REGRESSION GUARD TRIGGERED: Patch on `{patch.target_field}` changed pass rate from "
                f"{score_before:.1%} to {score_after:.1%} (broke {broken_ids}, fixed {fixed_ids}). "
                f"Auto-reverted `{patch.target_field}` back to `{patch.old_value}`."
            )
            # Keep current_agent and current_results unchanged
        else:
            current_agent = candidate_agent
            current_results = cand_results
            current_metrics = cand_metrics

        iter_rec = IterationRecord(
            iteration=it,
            agent_version=current_agent.version,
            overall_pass_rate=current_metrics["overall_pass_rate"],
            train_pass_rate=current_metrics["train_pass_rate"],
            holdout_pass_rate=current_metrics["holdout_pass_rate"],
            avg_score=current_metrics["avg_score"],
            by_type_pass_rate=current_metrics["by_type_pass_rate"],
            failure_counts=current_metrics["failure_counts"],
            failures=current_metrics["all_failures"],
            applied_patch=patch,
            score_before=score_before,
            score_after=score_after,
            reverted=reverted,
            revert_reason=revert_reason,
            newly_broken_case_ids=broken_ids,
            fixed_case_ids=fixed_ids,
            judge_results=current_results,
        )
        records.append(iter_rec)
        (iter_dir / f"iter_{it}.json").write_text(iter_rec.model_dump_json(indent=2), encoding="utf-8")

        # Budget enforcement early-stop: if this iteration produced 0 improvement (or reverted), stop paying for more iterations
        if score_after <= score_before:
            early_stop_reason = (
                f"Early stopping after Iteration {it}: patch on `{patch.target_field}` yielded no further pass-rate gain "
                f"({score_before:.1%} -> {score_after:.1%}; iteration stopped paying for itself)."
            )
            break

    loop_summary = {
        "initial_pass_rate": records[0].overall_pass_rate,
        "final_pass_rate": records[-1].overall_pass_rate,
        "total_iterations_run": len(records) - 1,
        "early_stop_reason": early_stop_reason or "Completed maximum configured iterations.",
        "total_tokens_used": llm.telemetry.total_tokens,
        "total_latency_ms": round(llm.telemetry.total_latency_ms, 2),
    }
    return current_agent, records, loop_summary
