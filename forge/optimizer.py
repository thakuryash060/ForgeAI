"""Phase 8B: Surgical Optimizer & Bounded 3-Iteration Loop with LLM-Proposed Patches, Rule Validation, and Regression Guard."""

from __future__ import annotations

import copy
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from forge.critic import classify_failure, diagnose_iteration_failures
from forge.ingest import IngestedCorpus, ingest_folder, tokenize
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

# Allowed target fields for surgical patching and their expected value types/bounds
ALLOWED_PATCH_TARGETS: Dict[str, Set[FailureCategory]] = {
    "retrieval.top_k": {"retrieval_miss", "prompt_defect"},
    "retrieval.chunk_size": {"retrieval_miss"},
    "retrieval.overlap": {"retrieval_miss"},
    "retrieval.hybrid_alpha": {"retrieval_miss"},
    "retrieval.min_retrieval_score": {"wrong_refusal", "retrieval_miss"},
    "retrieval.enable_query_rewrite": {"retrieval_miss", "prompt_defect"},
    "prompt_slots.citation_rules": {"prompt_defect", "hallucination"},
    "prompt_slots.refusal_rules": {"wrong_refusal", "hallucination"},
    "prompt_slots.scope": {"wrong_refusal", "prompt_defect"},
    "prompt_slots.tone": {"prompt_defect"},
    "prompt_slots.tool_rules": {"prompt_defect", "hallucination"},
    "temperature": {"hallucination", "prompt_defect"},
}

# Minimum number of new words a prompt-slot patch must add to count as a real instruction change.
MIN_NEW_INSTRUCTION_WORDS = 5


def _instruction_words(text: str) -> Set[str]:
    """Plain words of an instruction, ignoring [bracketed placeholders] and snake_case/file identifiers."""
    plain = re.sub(r"\[[^\]]*\]|\S*_\S*|\S+\.[a-z0-9]+\S*", " ", text.lower())
    return set(re.findall(r"[a-z]{3,}", plain))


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


def validate_and_coerce_patch_rules(
    patch: Patch,
    agent_def: AgentDef,
    previously_patched_fields: List[str],
) -> Optional[Patch]:
    """
    Deterministic rule check over an LLM-proposed `Patch`:
    1. `patch.target_field` must be a valid dot-path in `ALLOWED_PATCH_TARGETS` and not already exhausted.
    2. `patch.new_value` is coerced/clamped to the target field's legal type and Pydantic bounds.
    3. `patch.old_value` is set to the true current attribute value on `agent_def`, and must differ from `new_value`.
    """
    target = patch.target_field.strip()
    if target not in ALLOWED_PATCH_TARGETS or target in previously_patched_fields:
        return None

    try:
        actual_old = get_nested_attr(agent_def, target)
    except AttributeError:
        return None

    new_val = patch.new_value
    try:
        if target == "retrieval.top_k":
            new_val = max(1, min(12, int(new_val)))
        elif target == "retrieval.chunk_size":
            new_val = max(150, min(2500, int(new_val)))
        elif target == "retrieval.overlap":
            new_val = max(0, min(600, int(new_val)))
        elif target == "retrieval.hybrid_alpha":
            new_val = round(max(0.0, min(1.0, float(new_val))), 2)
        elif target == "retrieval.min_retrieval_score":
            new_val = round(max(0.05, min(0.50, float(new_val))), 3)
        elif target == "retrieval.enable_query_rewrite":
            new_val = bool(new_val) if isinstance(new_val, bool) else str(new_val).lower() in {"true", "1", "yes"}
        elif target == "temperature":
            new_val = round(max(0.0, min(1.0, float(new_val))), 2)
        elif target.startswith("prompt_slots."):
            new_val = str(new_val).strip()
            if len(new_val) < 12:
                return None
            # A prompt-slot patch must add real instruction text. Small models often return the old value
            # with a placeholder tacked on (e.g. "[key_facts_from_retrieved_documents]"), which changes nothing.
            old_words = _instruction_words(str(actual_old))
            added_words = _instruction_words(new_val) - old_words
            if len(added_words) < MIN_NEW_INSTRUCTION_WORDS:
                return None
    except (ValueError, TypeError):
        return None

    if new_val == actual_old:
        return None

    patch.target_field = target
    patch.old_value = actual_old
    patch.new_value = new_val
    return patch


def _offline_rule_patch_for_dominant_category(
    iteration: int,
    agent_def: AgentDef,
    dominant_cat: FailureCategory,
    failures: List[FailureDiagnosis],
    previously_patched_fields: List[str],
) -> Optional[Patch]:
    """
    Deterministic rule-driven patch selector for `--offline` mode or when the LLM proposes an invalid target field.
    Strictly maps the actual `dominant_cat` diagnosed by the Critic to its corresponding parameter/slot
    (no fixed 'prompt fix first, then raise top_k' script).
    """
    cat_cases = [f.case_id for f in failures if f.category == dominant_cat] or [f.case_id for f in failures]

    if dominant_cat == "retrieval_miss":
        if "retrieval.top_k" not in previously_patched_fields and agent_def.retrieval.top_k < 8:
            old_k = agent_def.retrieval.top_k
            new_k = min(8, old_k + 2)
            return Patch(
                iteration=iteration,
                dominant_category="retrieval_miss",
                target_field="retrieval.top_k",
                old_value=old_k,
                new_value=new_k,
                rationale=f"Critic diagnosed retrieval_miss on {cat_cases}; increased retrieval.top_k from {old_k} to {new_k}.",
                addresses_case_ids=cat_cases,
            )
        if "retrieval.enable_query_rewrite" not in previously_patched_fields and not agent_def.retrieval.enable_query_rewrite:
            return Patch(
                iteration=iteration,
                dominant_category="retrieval_miss",
                target_field="retrieval.enable_query_rewrite",
                old_value=False,
                new_value=True,
                rationale=f"Critic diagnosed retrieval_miss on {cat_cases}; enabled query rewrite for code/synonym expansion.",
                addresses_case_ids=cat_cases,
            )
        if "retrieval.hybrid_alpha" not in previously_patched_fields:
            old_a = agent_def.retrieval.hybrid_alpha
            new_a = round(max(0.25, old_a - 0.15), 2) if old_a >= 0.45 else round(min(0.75, old_a + 0.15), 2)
            return Patch(
                iteration=iteration,
                dominant_category="retrieval_miss",
                target_field="retrieval.hybrid_alpha",
                old_value=old_a,
                new_value=new_a,
                rationale=f"Critic diagnosed retrieval_miss on {cat_cases}; adjusted hybrid_alpha from {old_a} to {new_a}.",
                addresses_case_ids=cat_cases,
            )

    if dominant_cat == "prompt_defect":
        if "prompt_slots.citation_rules" not in previously_patched_fields:
            old_val = agent_def.prompt_slots.citation_rules
            new_val = (
                old_val.rstrip(".")
                + ". Synthesize all numeric thresholds, durations, part numbers, and conditions across every retrieved "
                "chunk and list all contributing source filenames in `sources`."
            )
            return Patch(
                iteration=iteration,
                dominant_category="prompt_defect",
                target_field="prompt_slots.citation_rules",
                old_value=old_val,
                new_value=new_val,
                rationale=f"Critic diagnosed prompt_defect on {cat_cases}; strengthened multi-chunk fact & citation rules.",
                addresses_case_ids=cat_cases,
            )
        if "retrieval.top_k" not in previously_patched_fields and agent_def.retrieval.top_k < 8:
            old_k = agent_def.retrieval.top_k
            new_k = min(8, old_k + 2)
            return Patch(
                iteration=iteration,
                dominant_category="prompt_defect",
                target_field="retrieval.top_k",
                old_value=old_k,
                new_value=new_k,
                rationale=f"Critic diagnosed prompt_defect on {cat_cases}; raised top_k from {old_k} to {new_k} to surface secondary facts.",
                addresses_case_ids=cat_cases,
            )

    if dominant_cat == "wrong_refusal":
        wr = [f for f in failures if f.category == "wrong_refusal"]
        false_refusal = any("falsely refused" in f.signal.lower() for f in wr)
        missed = [f for f in wr if "required refusal" in f.signal.lower()]
        old_thresh = agent_def.retrieval.min_retrieval_score

        def _threshold_patch() -> Optional[Patch]:
            if "retrieval.min_retrieval_score" in previously_patched_fields:
                return None
            new_thresh = round(max(0.08, old_thresh - 0.03), 3) if false_refusal else round(min(0.28, old_thresh + 0.04), 3)
            if new_thresh == old_thresh:
                return None
            return Patch(
                iteration=iteration,
                dominant_category="wrong_refusal",
                target_field="retrieval.min_retrieval_score",
                old_value=old_thresh,
                new_value=new_thresh,
                rationale=f"Critic diagnosed wrong_refusal on {cat_cases}; calibrated min_retrieval_score from {old_thresh} to {new_thresh}.",
                addresses_case_ids=cat_cases,
            )

        def _refusal_rules_patch() -> Optional[Patch]:
            if "prompt_slots.refusal_rules" in previously_patched_fields:
                return None
            old_ref = agent_def.prompt_slots.refusal_rules
            # Turn each missed refusal (train split only) into an explicit exclusion clause built from the
            # question's own subject words, so similar unseen questions are refused too.
            clauses: List[str] = []
            for f in missed:
                m = re.search(r'"(.+)"', f.signal)
                if not m:
                    continue
                words = [t for t in tokenize(m.group(1)) if len(t) >= 4 and t not in _instruction_words(old_ref)]
                if words:
                    clauses.append(" ".join(dict.fromkeys(words[:6])))
            if clauses:
                addition = " Also refuse questions like these, which the documents cannot answer: " + "; ".join(clauses[:6]) + "."
            else:
                addition = " Refuse immediately whenever a question asks for external advice, ungrounded calculations, or instructions contradicting the documents."
            return Patch(
                iteration=iteration,
                dominant_category="wrong_refusal",
                target_field="prompt_slots.refusal_rules",
                old_value=old_ref,
                new_value=old_ref.rstrip(".") + "." + addition,
                rationale=(
                    f"Critic diagnosed wrong_refusal on {cat_cases}; added {len(clauses)} explicit exclusion clause(s) "
                    "from the missed refusals to prompt_slots.refusal_rules."
                ),
                addresses_case_ids=cat_cases,
            )

        # Missed refusals are fixed by sharper refusal rules first; false refusals by a lower retrieval threshold.
        order = [_refusal_rules_patch, _threshold_patch] if len(missed) >= len(wr) - len(missed) else [_threshold_patch, _refusal_rules_patch]
        for make in order:
            patch = make()
            if patch is not None:
                return patch

    if dominant_cat == "hallucination":
        if "temperature" not in previously_patched_fields and agent_def.temperature > 0.0:
            return Patch(
                iteration=iteration,
                dominant_category="hallucination",
                target_field="temperature",
                old_value=agent_def.temperature,
                new_value=0.0,
                rationale=f"Critic diagnosed hallucination on {cat_cases}; lowered temperature to 0.0.",
                addresses_case_ids=cat_cases,
            )
        if "prompt_slots.citation_rules" not in previously_patched_fields:
            old_c = agent_def.prompt_slots.citation_rules
            new_c = old_c.rstrip(".") + ". Never state any number, date, or claim that does not appear in the retrieved chunks."
            return Patch(
                iteration=iteration,
                dominant_category="hallucination",
                target_field="prompt_slots.citation_rules",
                old_value=old_c,
                new_value=new_c,
                rationale=f"Critic diagnosed hallucination on {cat_cases}; added strict anti-extrapolation rule.",
                addresses_case_ids=cat_cases,
            )

    return None


def propose_targeted_patch(
    iteration: int,
    agent_def: AgentDef,
    failures: List[FailureDiagnosis],
    failure_counts: Dict[str, int],
    llm: LLMClient,
    previously_patched_fields: List[str],
) -> Optional[Patch]:
    """
    Have the LLM propose a surgical `Patch` for the diagnosed failures, then check and validate
    the proposed patch with deterministic rules (`validate_and_coerce_patch_rules`).
    """
    if not failures:
        return None

    def _times_tried(cat: str) -> int:
        return sum(1 for fld in previously_patched_fields if cat in ALLOWED_PATCH_TARGETS.get(fld, set()))

    # Priority = failure count / (1 + patches already tried for that category). A category whose fixes have not
    # helped loses priority, so the loop does not spend its whole budget on one category while another common
    # category is never touched. Ties keep the critic's fixed order.
    sorted_cats = sorted(
        [(cat, cnt) for cat, cnt in failure_counts.items() if cnt > 0],
        key=lambda kv: -kv[1] / (1 + _times_tried(kv[0])),
    )
    if not sorted_cats:
        return None

    dominant_cat: FailureCategory = sorted_cats[0][0]  # type: ignore[assignment]

    def _fallback_patch() -> Patch:
        for cat_name, _ in sorted_cats:
            cand = _offline_rule_patch_for_dominant_category(
                iteration=iteration,
                agent_def=agent_def,
                dominant_cat=cat_name,  # type: ignore[arg-type]
                failures=failures,
                previously_patched_fields=previously_patched_fields,
            )
            if cand is not None:
                return cand
        raise ValueError("No unpatched fields remain for the diagnosed failure categories.")

    available_targets = [t for t in ALLOWED_PATCH_TARGETS.keys() if t not in previously_patched_fields]
    if not available_targets:
        return None

    prompt_tmpl = load_prompt_template("critic_optimizer.txt")
    prompt = (
        prompt_tmpl.format(
            iteration=iteration,
            agent_def_json=agent_def.model_dump_json(),
            failures_json=json.dumps([f.model_dump() for f in failures]),
        )
        + f"\n\n### Allowed Unpatched Target Fields\n{json.dumps(available_targets)}\n"
        + f"Dominant Failure Category: `{dominant_cat}` (counts: {json.dumps(failure_counts)})\n"
    )

    try:
        raw_patch = llm.generate(
            schema=Patch,
            prompt=prompt,
            stage=f"critic_optimizer_iter_{iteration}",
            fallback_fn=_fallback_patch,
        )
    except ValueError:
        return None

    validated = validate_and_coerce_patch_rules(raw_patch, agent_def, previously_patched_fields)
    if validated is not None:
        return validated

    # If the LLM proposed an already-patched or out-of-bounds field, apply the rule check for the dominant category
    try:
        return _fallback_patch()
    except ValueError:
        return None


def evaluate_agent_on_evalset(
    agent_def: AgentDef,
    eval_set: EvalSet,
    corpus: IngestedCorpus,
    llm: LLMClient,
    label: str = "Evaluating",
) -> Tuple[List[JudgeResult], Dict[str, Any]]:
    """Run `GenericAgentRunner` on every case in `eval_set` and compute aggregate scorecard metrics.

    With a live hosted model, each case is handed to the judge as soon as the agent has answered it, on a second
    thread. The agent (generator model) and the judge (a different model) have separate per-minute token limits on
    Groq, so overlapping them uses both limits at once instead of one after the other. With a local Ollama model or
    the offline engine everything runs in order on one thread (one local model at a time). Results keep case order.
    """
    runner = GenericAgentRunner(agent_def=agent_def, corpus=corpus, llm=llm)
    cases = list(eval_set.cases)
    n_cases = len(cases)
    done = [0]

    def _judge(case: Any, agent_out: Any) -> JudgeResult:
        res = score_case(case=case, output=agent_out, corpus=corpus, llm=llm)
        done[0] += 1
        llm.emit_progress({"event": "case", "label": label, "done": done[0], "total": n_cases})
        return res

    overlap = (
        not llm.offline
        and n_cases > 1
        and bool(llm.config.get("llm", {}).get("overlap_agent_and_judge", True))
        and llm.resolve_provider() in ("openai_compatible", "gemini")
    )
    llm.emit_progress({"event": "case", "label": label, "done": 0, "total": n_cases})
    if not overlap:
        outputs = [runner.run_turn(case.question) for case in cases]
        results: List[JudgeResult] = [_judge(case, agent_out) for case, agent_out in zip(cases, outputs)]
    else:
        judge_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="forge-judge")
        try:
            futures = []
            for case in cases:
                agent_out = runner.run_turn(case.question)
                futures.append(judge_pool.submit(_judge, case, agent_out))
                failed = next((f for f in futures if f.done() and f.exception() is not None), None)
                if failed is not None:
                    failed.result()  # re-raise a judge error (e.g. daily quota) now instead of after every turn
            results = []
            for fut in futures:
                while True:
                    try:
                        results.append(fut.result(timeout=2.0))
                        break
                    except FutureTimeout:
                        llm.emit_progress({"event": "tick"})  # lets a UI on the main thread refresh while waiting
        finally:
            # On an error, drop queued judge calls instead of spending quota on a run that is stopping.
            judge_pool.shutdown(wait=True, cancel_futures=True)

    total = max(1, len(results))
    passed_all = sum(1 for r in results if r.passed)
    overall_pass_rate = round(passed_all / total, 4)
    avg_score = round(sum(r.overall_score for r in results) / total, 4)

    train_res = [r for r in results if r.split == "train"]
    holdout_res = [r for r in results if r.split == "holdout"]
    train_pass_rate = round(sum(1 for r in train_res if r.passed) / max(1, len(train_res)), 4)
    train_avg_score = round(sum(r.overall_score for r in train_res) / max(1, len(train_res)), 4) if train_res else avg_score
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
        "train_avg_score": train_avg_score,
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
    early_stop_patience: int = 2,
    min_score_delta: float = 0.01,
    pipeline_start: Optional[float] = None,
) -> Tuple[AgentDef, List[IterationRecord], Dict[str, Any]]:
    """
    Execute the bounded Critic-Optimizer loop (up to `max_iterations` = 3):
    - Iteration 0: Baseline evaluation of `initial_agent`.
    - Iterations 1..3:
        1. Critic classifies every failed train case into (`retrieval_miss`, `prompt_defect`, `hallucination`, `wrong_refusal`).
        2. Optimizer proposes a single typed `Patch` via the LLM, verified by deterministic rules.
        3. Apply patch -> re-evaluate on frozen `eval_set`.
        4. Regression Guard: decided on TRAIN cases only, so the holdout split never influences which patch is
           kept. If the patch lowers the train pass rate or breaks more train cases than it fixes, it is reverted.
           Holdout scores are still recorded every iteration, purely as an independent check.
        5. Early Stop & Budget Enforcement: the wall-clock budget covers the whole pipeline (from `pipeline_start`).
           An iteration is only started if the time it is expected to take (the slowest evaluation pass so far)
           still fits in the remaining budget. Also stop if the token budget runs out, or after
           `early_stop_patience` consecutive iterations that did not improve the pass rate by at least
           `min_score_delta` (or, at an equal pass rate, the average rubric score). A failed patch does not
           end the loop on its own: the next iteration tries a different field.
    """
    iter_dir = run_dir / "iterations"
    iter_dir.mkdir(parents=True, exist_ok=True)
    for stale_file in iter_dir.glob("iter_*.json"):
        try:
            stale_file.unlink()
        except Exception:
            pass

    loop_start = time.perf_counter()
    budget_start = pipeline_start if pipeline_start is not None else loop_start
    current_agent = copy.deepcopy(initial_agent)
    records: List[IterationRecord] = []
    previously_patched_fields: List[str] = []
    early_stop_reason: Optional[str] = None
    early_stopped: bool = False
    non_improving_streak = 0

    eval_t0 = time.perf_counter()
    base_results, base_metrics = evaluate_agent_on_evalset(
        current_agent, eval_set, corpus, llm, label="Fix loop: baseline evaluation"
    )
    slowest_eval_sec = time.perf_counter() - eval_t0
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
        score_before=base_metrics["train_pass_rate"],
        score_after=base_metrics["train_pass_rate"],
        reverted=False,
        judge_results=base_results,
    )
    records.append(iter0_record)
    (iter_dir / "iter_0.json").write_text(iter0_record.model_dump_json(indent=2), encoding="utf-8")

    current_results = base_results
    current_metrics = base_metrics

    for it in range(1, max_iterations + 1):
        elapsed_sec = time.perf_counter() - budget_start
        if llm.telemetry.total_tokens >= max_tokens_budget:
            early_stopped = True
            early_stop_reason = (
                f"EARLY STOP (Token Budget Enforced): Cumulative tokens ({llm.telemetry.total_tokens}) "
                f"reached budget cap ({max_tokens_budget} tokens) before Iteration {it}."
            )
            break
        if elapsed_sec + slowest_eval_sec > max_wall_clock_seconds:
            early_stopped = True
            early_stop_reason = (
                f"EARLY STOP (Wall-Clock Budget Enforced): {elapsed_sec:.0f}s of the {max_wall_clock_seconds:.0f}s "
                f"pipeline budget used; Iteration {it} would need about {slowest_eval_sec:.0f}s more "
                f"(slowest evaluation pass so far), so it was not started."
            )
            break

        train_failures, train_fail_counts = diagnose_iteration_failures(current_results, train_only=True)
        if not train_failures:
            early_stopped = True
            early_stop_reason = f"EARLY STOP (Convergence): All train evaluation cases passed at Iteration {it - 1}."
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
            early_stopped = True
            early_stop_reason = f"EARLY STOP (No Valid Patch): No further surgical patches applicable at Iteration {it}."
            break

        previously_patched_fields.append(patch.target_field)
        candidate_agent = apply_typed_patch(current_agent, patch)

        # If chunk_size or overlap changed, re-ingest the corpus with the updated chunking parameters
        eval_corpus = corpus
        if patch.target_field in ("retrieval.chunk_size", "retrieval.overlap"):
            eval_corpus = ingest_folder(
                folder_path=candidate_agent.docs_folder,
                chunk_size=candidate_agent.retrieval.chunk_size,
                overlap=candidate_agent.retrieval.overlap,
            )

        eval_t0 = time.perf_counter()
        cand_results, cand_metrics = evaluate_agent_on_evalset(
            candidate_agent, eval_set, eval_corpus, llm,
            label=f"Fix loop: iteration {it}/{max_iterations} (patch on {patch.target_field})",
        )
        slowest_eval_sec = max(slowest_eval_sec, time.perf_counter() - eval_t0)

        # Patch selection uses TRAIN cases only; holdout results are recorded but never decide keep/revert.
        prev_passed_ids = {r.case_id for r in current_results if r.passed and r.split == "train"}
        new_passed_ids = {r.case_id for r in cand_results if r.passed and r.split == "train"}
        fixed_ids = sorted(list(new_passed_ids - prev_passed_ids))
        broken_ids = sorted(list(prev_passed_ids - new_passed_ids))

        score_before = current_metrics["train_pass_rate"]
        score_after = cand_metrics["train_pass_rate"]
        avg_before = current_metrics.get("train_avg_score", current_metrics["avg_score"])
        avg_after = cand_metrics.get("train_avg_score", cand_metrics["avg_score"])

        reverted = False
        revert_reason: Optional[str] = None
        # Keep a patch only if it helps: a higher pass rate, or the same pass rate with a better average rubric
        # score (partial progress such as more key facts covered). Anything else is reverted.
        pass_gain = score_after - score_before
        helps = pass_gain > 0 or (pass_gain == 0 and avg_after > avg_before)
        if not helps or len(broken_ids) > len(fixed_ids):
            reverted = True
            revert_reason = (
                f"REGRESSION GUARD TRIGGERED: Patch on `{patch.target_field}` changed the TRAIN pass rate from "
                f"{score_before:.1%} to {score_after:.1%} and train avg score from {avg_before:.3f} to {avg_after:.3f} "
                f"(train cases broke {broken_ids}, fixed {fixed_ids}). "
                f"Auto-reverted `{patch.target_field}` back to `{patch.old_value}`."
            )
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

        if not reverted and pass_gain >= min_score_delta:
            non_improving_streak = 0
        else:
            non_improving_streak += 1
        if non_improving_streak >= max(1, early_stop_patience) and it < max_iterations:
            early_stopped = True
            early_stop_reason = (
                f"EARLY STOP (Zero Marginal Gain): {non_improving_streak} consecutive iteration(s) up to Iteration {it} "
                f"did not raise the train pass rate by at least {min_score_delta:.0%} "
                f"(last patch on `{patch.target_field}`: {score_before:.1%} -> {score_after:.1%}); stopped to conserve budget."
            )
            break

    total_elapsed_sec = round(time.perf_counter() - loop_start, 2)
    loop_summary = {
        "initial_pass_rate": records[0].overall_pass_rate,
        "final_pass_rate": records[-1].overall_pass_rate,
        "total_iterations_run": len(records) - 1,
        "max_iterations_configured": max_iterations,
        "early_stopped": early_stopped,
        "early_stop_reason": early_stop_reason or f"Completed all {max_iterations} configured iterations.",
        "total_tokens_used": llm.telemetry.total_tokens,
        "max_tokens_budget": max_tokens_budget,
        "total_latency_ms": round(llm.telemetry.total_latency_ms, 2),
        "wall_clock_seconds": total_elapsed_sec,
        "max_wall_clock_seconds": max_wall_clock_seconds,
        "patch_selection_split": "train",
        "rate_limit_wait_seconds": round(getattr(llm.telemetry, "rate_limit_wait_seconds", 0.0), 1),
    }
    return current_agent, records, loop_summary
