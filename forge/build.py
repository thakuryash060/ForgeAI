"""ForgeAI End-to-End Orchestrator (`python -m forge.build --brief ... --docs ... --auto`) + Stretch Modes (Tournament, Baseline, Regression, Human Checkpoint)."""

from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from forge.evalgen import generate_eval_set
from forge.generator import generate_agent_definition, generate_candidate_prompts
from forge.groundability import run_groundability_guard
from forge.ingest import IngestedCorpus, ingest_folder
from forge.intake import format_requirements_markdown, run_intake_interviewer, save_requirements_artifacts
from forge.llm import LLMClient, load_config
from forge.optimizer import evaluate_agent_on_evalset, run_critic_optimizer_loop
from forge.report import generate_honest_report
from forge.schemas import AgentDef, EvalSet, GroundabilityReport, PromptSlots, Requirements, RetrievalConfig


def _tournament_entry(var_name: str, cand: AgentDef, results: List[Any], n_cases: int) -> Dict[str, Any]:
    total = max(1, len(results))
    passed = sum(1 for r in results if r.passed)
    avg = round(sum(r.overall_score for r in results) / total, 4)
    pass_rate = round(passed / total, 4)
    hard_fails = sum(1 for r in results if not r.refusal_correct or not r.faithfulness_pass)
    answer_words = [len(r.agent_output.answer.split()) for r in results if not r.agent_output.refused]
    return {
        "variant": var_name,
        "agent_name": cand.agent_name,
        "tournament_cases_evaluated": n_cases,
        "pass_rate": pass_rate,
        "train_pass_rate": pass_rate,
        "holdout_pass_rate": None,
        "avg_score": avg,
        "composite_score": round(0.65 * pass_rate + 0.35 * avg, 4),
        "hard_failures": hard_fails,
        "avg_answer_words": round(sum(answer_words) / len(answer_words), 1) if answer_words else 0.0,
        "prompt_chars": len(cand.system_prompt),
        "retrieval": {"top_k": cand.retrieval.top_k, "min_retrieval_score": cand.retrieval.min_retrieval_score},
        "is_winner": False,
    }


def _tournament_rank_key(entry: Dict[str, Any]) -> Tuple[float, int, float, int]:
    """Composite score, then fewer hard failures (hallucinations/wrong refusals), then shorter answers, then shorter prompt."""
    return (-entry["composite_score"], entry["hard_failures"], entry["avg_answer_words"], entry["prompt_chars"])


def run_prompt_tournament(
    reqs: Requirements,
    corpus: IngestedCorpus,
    eval_set: EvalSet,
    llm: LLMClient,
    agent_name: Optional[str] = None,
    round1_size: int = 6,
    tie_margin: float = 0.01,
) -> Tuple[AgentDef, List[Dict[str, Any]]]:
    """
    Stretch Goal 1: Prompt Tournament with successive halving (train cases only; holdout never touched).
    Candidates: `standard`, `conservative_auditor` (stricter refusal threshold) and `concise_direct` (fewer chunks).
    Round 1: all candidates on a stratified train subset. If the top two are within `tie_margin`, Round 2 runs only
    the tied leaders on the remaining train cases and ranks them on all cases seen. If they are still level, the
    tie is broken by fewer hard failures (hallucinations or wrong refusals), then shorter answers, then a shorter
    system prompt (cheaper per call). The summary records which rule decided the winner and by what margin.
    """
    candidates = generate_candidate_prompts(reqs=reqs, corpus=corpus, llm=llm, agent_name=agent_name)
    variants = ["standard", "conservative_auditor", "concise_direct"]

    train_cases = [c for c in eval_set.cases if c.split == "train"] or list(eval_set.cases)
    by_type = {t: [c for c in train_cases if c.type == t] for t in ("answerable", "refuse", "edge")}
    quota = {"answerable": 2, "refuse": 2, "edge": 2}
    round1 = [c for t in ("answerable", "refuse", "edge") for c in by_type[t][: quota[t]]][:round1_size] or train_cases[:round1_size]
    round1_ids = {c.id for c in round1}
    round2 = [c for c in train_cases if c.id not in round1_ids][:round1_size]

    results_by_var: Dict[str, List[Any]] = {}
    summary: List[Dict[str, Any]] = []
    for var_name, cand in zip(variants, candidates):
        res, _ = evaluate_agent_on_evalset(
            cand, EvalSet(cases=round1), corpus, llm, label=f"Tournament round 1: {var_name}"
        )
        results_by_var[var_name] = list(res)
        entry = _tournament_entry(var_name, cand, res, len(round1))
        entry["rounds"] = 1
        summary.append(entry)

    ranked = sorted(summary, key=_tournament_rank_key)
    decided_by = "round 1 composite score"
    if len(ranked) > 1 and ranked[0]["composite_score"] - ranked[1]["composite_score"] < tie_margin and round2:
        leaders = [e for e in ranked if ranked[0]["composite_score"] - e["composite_score"] < tie_margin]
        for entry in leaders:
            cand = candidates[variants.index(entry["variant"])]
            res, _ = evaluate_agent_on_evalset(
                cand, EvalSet(cases=round2), corpus, llm, label=f"Tournament round 2: {entry['variant']}"
            )
            results_by_var[entry["variant"]].extend(res)
            updated = _tournament_entry(entry["variant"], cand, results_by_var[entry["variant"]], len(round1) + len(round2))
            updated["rounds"] = 2
            entry.update(updated)
        ranked = sorted(summary, key=_tournament_rank_key)
        decided_by = "round 2 composite score (tied leaders re-run on the remaining train cases)"

    if len(ranked) > 1:
        a, b = ranked[0], ranked[1]
        if a["composite_score"] - b["composite_score"] < 1e-9:
            if a["hard_failures"] != b["hard_failures"]:
                decided_by = "tie-break: fewer hallucinations / wrong refusals"
            elif a["avg_answer_words"] != b["avg_answer_words"]:
                decided_by = "tie-break: shorter answers at equal quality"
            else:
                decided_by = "tie-break: shorter system prompt at equal quality (cheaper per call)"
        margin = round(a["composite_score"] - b["composite_score"], 4)
    else:
        margin = 0.0

    winner = ranked[0]
    winner["is_winner"] = True
    for e in summary:
        e["decided_by"] = decided_by if e["is_winner"] else ""
        e["margin_over_runner_up"] = margin if e["is_winner"] else None
    winning_candidate = copy.deepcopy(candidates[variants.index(winner["variant"])])
    if agent_name:
        winning_candidate.agent_name = agent_name
    return winning_candidate, summary


def evaluate_human_baseline(
    human_agent_def: AgentDef,
    factory_agent_def: AgentDef,
    eval_set: EvalSet,
    corpus: IngestedCorpus,
    llm: LLMClient,
    factory_results: Optional[List[Any]] = None,
    factory_pass_rate: Optional[float] = None,
    factory_avg_score: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Stretch Goal 4: Factory vs. Hand-Written Human Baseline.
    Evaluates a hand-crafted baseline agent definition on the exact same frozen `EvalSet` and reports
    where the factory beats the human baseline and where it loses.
    """
    h_results, h_metrics = evaluate_agent_on_evalset(human_agent_def, eval_set, corpus, llm)
    if factory_results is not None and factory_pass_rate is not None and factory_avg_score is not None:
        f_results = factory_results
        f_pass_rate = factory_pass_rate
        f_avg_score = factory_avg_score
    else:
        f_results, f_metrics = evaluate_agent_on_evalset(factory_agent_def, eval_set, corpus, llm)
        f_pass_rate = f_metrics["overall_pass_rate"]
        f_avg_score = f_metrics["avg_score"]

    h_pass_ids = {r.case_id for r in h_results if r.passed}
    f_pass_ids = {r.case_id for r in f_results if r.passed}

    factory_wins = sorted(list(f_pass_ids - h_pass_ids))
    human_wins = sorted(list(h_pass_ids - f_pass_ids))

    return {
        "human_agent_name": human_agent_def.agent_name,
        "factory_agent_name": factory_agent_def.agent_name,
        "provider": llm.telemetry.active_provider,
        "model": llm.telemetry.active_model,
        "human_pass_rate": h_metrics["overall_pass_rate"],
        "factory_pass_rate": f_pass_rate,
        "delta_pass_rate": round(f_pass_rate - h_metrics["overall_pass_rate"], 4),
        "human_avg_score": h_metrics["avg_score"],
        "factory_avg_score": f_avg_score,
        "delta_avg_score": round(f_avg_score - h_metrics["avg_score"], 4),
        "factory_wins_on": factory_wins,
        "human_wins_on": human_wins,
    }


def run_regression_mode(
    old_evalset_path: str | Path,
    old_scorecard_path: str | Path,
    new_docs_folder: str | Path,
    agent_def_path: str | Path,
    output_report_path: Optional[str | Path] = None,
    output_markdown_path: Optional[str | Path] = None,
    offline: Optional[bool] = None,
    provider: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Stretch Goal 5: Regression Mode.
    When documents change, re-runs the frozen old `evalset.json` against the agent
    over `new_docs_folder` and reports exactly which previously passing test cases broke and why.
    """
    llm = LLMClient(offline=offline, provider=provider)
    eval_set = EvalSet.model_validate_json(Path(old_evalset_path).read_text(encoding="utf-8"))
    agent_def = AgentDef.model_validate_json(Path(agent_def_path).read_text(encoding="utf-8"))
    agent_def.docs_folder = str(Path(new_docs_folder).resolve())

    old_scorecard = json.loads(Path(old_scorecard_path).read_text(encoding="utf-8"))
    old_pass_rate = old_scorecard.get("final_pass_rate", 0.0)

    iter_dir = Path(old_scorecard_path).parent / "iterations"
    old_passed_ids = set()
    old_answers_by_id: Dict[str, str] = {}
    if iter_dir.exists():
        iter_files = sorted(iter_dir.glob("iter_*.json"))
        if iter_files:
            last_iter = json.loads(iter_files[-1].read_text(encoding="utf-8"))
            for jr in last_iter.get("judge_results", []):
                cid = jr.get("case_id")
                if cid:
                    old_answers_by_id[cid] = jr.get("agent_output", {}).get("answer", "")
                if jr.get("passed"):
                    old_passed_ids.add(cid)

    new_corpus = ingest_folder(
        folder_path=new_docs_folder,
        chunk_size=agent_def.retrieval.chunk_size,
        overlap=agent_def.retrieval.overlap,
    )
    new_results, new_metrics = evaluate_agent_on_evalset(agent_def, eval_set, new_corpus, llm)
    new_passed_ids = {r.case_id for r in new_results if r.passed}

    newly_broken = sorted(list(old_passed_ids - new_passed_ids)) if old_passed_ids else [
        r.case_id for r in new_results if not r.passed
    ]
    newly_fixed = sorted(list(new_passed_ids - old_passed_ids)) if old_passed_ids else []

    broken_details = [
        {
            "case_id": r.case_id,
            "case_type": r.case_type,
            "question": r.question,
            "expected_facts": next((c.expected_facts for c in eval_set.cases if c.id == r.case_id), []),
            "expected_sources": next((c.expected_sources for c in eval_set.cases if c.id == r.case_id), []),
            "old_answer": old_answers_by_id.get(r.case_id, ""),
            "new_answer": r.agent_output.answer,
            "fact_coverage_score": r.fact_coverage_score,
            "failure_rationale": r.rationale,
        }
        for r in new_results
        if r.case_id in newly_broken
    ]

    reg_report = {
        "mode": "regression_check",
        "agent_name": agent_def.agent_name,
        "provider": llm.telemetry.active_provider,
        "model": llm.telemetry.active_model,
        "old_docs_folder": old_scorecard.get("docs_folder", "demo_data/hr_policy/docs"),
        "new_docs_folder": str(Path(new_docs_folder).as_posix()),
        "old_pass_rate": old_pass_rate,
        "new_pass_rate": new_metrics["overall_pass_rate"],
        "pass_rate_delta": round(new_metrics["overall_pass_rate"] - old_pass_rate, 4),
        "previously_passing_count": len(old_passed_ids),
        "currently_passing_count": len(new_passed_ids),
        "newly_broken_count": len(newly_broken),
        "newly_broken_case_ids": newly_broken,
        "newly_fixed_case_ids": newly_fixed,
        "broken_details": broken_details,
    }

    if output_report_path:
        out_p = Path(output_report_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(reg_report, indent=2), encoding="utf-8")

    if output_markdown_path or output_report_path:
        md_path = (
            Path(output_markdown_path)
            if output_markdown_path
            else Path(output_report_path).with_name("what_broke_report.md")  # type: ignore[arg-type]
        )
        md_lines = [
            f"# ForgeAI Regression Mode — \"What Broke\" Report (`{agent_def.agent_name}`)",
            "",
            "## 1. Regression Summary",
            f"- **Provider / Model:** `{reg_report['provider']}` / `{reg_report['model']}`",
            f"- **Modified Document Folder:** `{reg_report['new_docs_folder']}`",
            f"- **Previous Pass Rate (Before Doc Change):** `{old_pass_rate:.1%}` ({len(old_passed_ids)}/{len(eval_set.cases)} passing)",
            f"- **New Pass Rate (After Doc Change):** `{new_metrics['overall_pass_rate']:.1%}` ({len(new_passed_ids)}/{len(eval_set.cases)} passing)",
            f"- **Pass Rate Delta:** `{reg_report['pass_rate_delta']:+.1%}`",
            f"- **Newly Broken Test Cases ({len(newly_broken)}):** `{newly_broken}`",
            "",
            "## 2. Case-by-Case Diagnosis of Newly Broken Cases",
            "",
        ]
        if not broken_details:
            md_lines.append("No previously passing test cases broke after the document update.")
        else:
            for bd in broken_details:
                md_lines.extend([
                    f"### `{bd['case_id']}` ({bd['case_type'].upper()}) — Expected Sources: `{bd['expected_sources']}`",
                    f"- **Question:** {bd['question']}",
                    f"- **Frozen Expected Facts (from Old Policy):** `{bd['expected_facts']}`",
                    f"- **Previous Passing Answer:** {bd['old_answer'][:260]}",
                    f"- **New Answer on Modified Docs:** {bd['new_answer'][:260]}",
                    f"- **Why It Broke:** {bd['failure_rationale']}",
                    "",
                ])
        md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return reg_report


def prepare_intake_and_requirements(
    brief: str,
    docs_folder: str | Path,
    run_dir: str | Path,
    mode: str = "auto",
    config_path: str | Path = "config.yaml",
    offline: Optional[bool] = None,
    provider: Optional[str] = None,
    input_fn: Callable[[str], str] = input,
) -> Tuple[IngestedCorpus, GroundabilityReport, Requirements, LLMClient, Dict[str, Any]]:
    """
    Phase 0-2 helper used by both `run_forge_pipeline` and the Streamlit UI Human Checkpoint workflow:
    runs ingestion, Groundability Guard, and Intake Interviewer, writing `requirements.json` and `requirements.md`.
    """
    cfg = load_config(config_path)
    llm = LLMClient(cfg, offline=offline, provider=provider)
    out_dir = Path(run_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    ing_cfg = cfg.get("ingestion", {})
    corpus = ingest_folder(
        folder_path=docs_folder,
        chunk_size=int(ing_cfg.get("default_chunk_size", 600)),
        overlap=int(ing_cfg.get("default_chunk_overlap", 100)),
        cache_dir=ing_cfg.get("cache_dir", ".forge_cache"),
    )
    (out_dir / "corpus_profile.json").write_text(corpus.profile.model_dump_json(indent=2), encoding="utf-8")

    gr_cfg = cfg.get("groundability", {})
    groundability = run_groundability_guard(
        brief=brief,
        corpus=corpus,
        llm=llm,
        min_score_threshold=float(gr_cfg.get("min_claim_retrieval_score", 0.18)),
        halt_unsupported_ratio=float(gr_cfg.get("halt_unsupported_ratio", 0.65)),
    )
    (out_dir / "groundability_report.json").write_text(groundability.model_dump_json(indent=2), encoding="utf-8")

    reqs = run_intake_interviewer(
        brief=brief,
        corpus=corpus,
        groundability=groundability,
        llm=llm,
        mode=mode,
        max_questions=int(cfg.get("intake", {}).get("max_questions", 5)),
        input_fn=input_fn,
    )
    save_requirements_artifacts(reqs, out_dir)
    return corpus, groundability, reqs, llm, cfg


def run_forge_pipeline(
    brief: str,
    docs_folder: str | Path,
    run_dir: str | Path,
    mode: str = "auto",
    agent_name: Optional[str] = None,
    enable_tournament: bool = True,
    human_checkpoint: bool = False,
    human_baseline_def: Optional[AgentDef] = None,
    approved_requirements: Optional[Requirements] = None,
    config_path: str | Path = "config.yaml",
    offline: Optional[bool] = None,
    provider: Optional[str] = None,
    input_fn: Callable[[str], str] = input,
    resume: bool = False,
    build_mode: str = "full",
    progress: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Execute the complete ForgeAI factory pipeline end-to-end.
    `resume=True` continues an interrupted run (e.g. stopped by a provider's daily quota): every model response
    from the earlier attempt is replayed from `.forge_cache/llm/<run dir name>` and only unfinished calls hit the model.
    Stages:
    0. Ingestion & Corpus Profiling
    1. Groundability Guard (halts if brief is overwhelmingly ungroundable)
    2. Intake Interviewer (<= 5 questions, `--auto` or `--interactive`) + Optional Human Checkpoint
       (or accepts pre-edited `approved_requirements` directly from the Streamlit UI Human Checkpoint editor)
    3. Eval Generator (>= 20 validated cases with train/holdout split)
    4. Agent Generator (+ Optional Prompt Tournament that returns the winning candidate)
    5. Critic-Optimizer Loop (max 3 iterations, LLM-proposed + rule-checked surgical patches, regression guard, budget enforcement)
    6. Honest Report & Scorecard Generation (+ Human-Labeled Judge Calibration & Sabotage/High-Score Checks)

    `build_mode="quick"` is a fast demo build (settings under `quick_build` in config.yaml): a smaller eval set,
    no prompt tournament, one fix-loop iteration and a stored (or deterministic) judge calibration. Every stage
    still runs and is reported; the report states that it was a quick build. `build_mode="full"` (default) is the
    complete assignment pipeline.
    `progress` (optional) receives dict events: {"event": "stage", "index", "total", "label"}, {"event": "case",
    "label", "done", "total"}, {"event": "llm_call", "stage"}, {"event": "rate_limit_wait", "seconds", "model"}.
    """
    pipeline_start = time.perf_counter()
    cfg = load_config(config_path)
    llm = LLMClient(cfg, offline=offline, provider=provider)
    llm.progress_hook = progress
    quick = build_mode == "quick"
    quick_cfg = cfg.get("quick_build", {}) or {}
    if quick:
        enable_tournament = False

    def _stage(index: int, label: str) -> None:
        llm.emit_progress({"event": "stage", "index": index, "total": 6, "label": label})
    out_dir = Path(run_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if not llm.offline:
        cache_root = Path(cfg.get("ingestion", {}).get("cache_dir", ".forge_cache")) / "llm"
        llm.enable_response_cache(cache_root / out_dir.name, resume=resume)
        if resume:
            print(f"[ForgeAI] Resuming: replaying saved model responses from {cache_root / out_dir.name}")

    print(f"[ForgeAI 0/6] Ingesting documents from: {docs_folder}")
    _stage(0, "Ingesting documents")
    ing_cfg = cfg.get("ingestion", {})
    corpus = ingest_folder(
        folder_path=docs_folder,
        chunk_size=int(ing_cfg.get("default_chunk_size", 600)),
        overlap=int(ing_cfg.get("default_chunk_overlap", 100)),
        cache_dir=ing_cfg.get("cache_dir", ".forge_cache"),
    )
    (out_dir / "corpus_profile.json").write_text(corpus.profile.model_dump_json(indent=2), encoding="utf-8")
    print(
        f"  -> Indexed {corpus.profile.total_docs} docs ({corpus.profile.total_chunks} chunks, "
        f"has_csv={corpus.profile.has_csv_tables})."
    )

    if approved_requirements is not None and approved_requirements.groundability is not None:
        groundability = approved_requirements.groundability
        reqs = approved_requirements
        (out_dir / "groundability_report.json").write_text(groundability.model_dump_json(indent=2), encoding="utf-8")
        save_requirements_artifacts(reqs, out_dir)
        print("[ForgeAI 1-2/6] Loaded user-approved Requirements from Human Checkpoint.")
    else:
        print("[ForgeAI 1/6] Running Groundability Guard...")
        _stage(1, "Groundability Guard")
        gr_cfg = cfg.get("groundability", {})
        groundability = run_groundability_guard(
            brief=brief,
            corpus=corpus,
            llm=llm,
            min_score_threshold=float(gr_cfg.get("min_claim_retrieval_score", 0.18)),
            halt_unsupported_ratio=float(gr_cfg.get("halt_unsupported_ratio", 0.65)),
        )
        (out_dir / "groundability_report.json").write_text(groundability.model_dump_json(indent=2), encoding="utf-8")
        print(
            f"  -> Claims: {groundability.supported_count} supported, {groundability.partial_count} partial, "
            f"{groundability.unsupported_count} unsupported (flagged gaps: {len(groundability.flagged_gaps)})."
        )

        print(f"[ForgeAI 2/6] Running Intake Interviewer (mode={mode})...")
        _stage(2, "Intake Interviewer")
        reqs = run_intake_interviewer(
            brief=brief,
            corpus=corpus,
            groundability=groundability,
            llm=llm,
            mode=mode,
            max_questions=int(cfg.get("intake", {}).get("max_questions", 5)),
            input_fn=input_fn,
        )
        save_requirements_artifacts(reqs, out_dir)

    if groundability.should_halt:
        halt_msg = groundability.halt_reason or "Halted due to ungroundable brief."
        print(f"  -> [HALT] {halt_msg}")
        halt_report = (
            f"# ForgeAI Groundability Guard Halt Report\n\n"
            f"## Status: GENERATION HALTED\n\n"
            f"- **Brief:** {brief}\n"
            f"- **Provider / Model:** `{llm.telemetry.active_provider}` / `{llm.telemetry.active_model}`\n"
            f"- **Halt Reason:** {halt_msg}\n\n"
            f"## Per-Claim Coverage Audit\n\n"
            f"| Claim ID | Claim Text | Status | Retrieval Score | Rationale |\n"
            f"| :--- | :--- | :--- | :---: | :--- |\n"
        )
        for c in groundability.claims:
            halt_report += (
                f"| `{c.claim_id}` | {c.claim_text} | **{c.status.upper()}** | "
                f"`{c.max_retrieval_score:.2f}` | {c.rationale} |\n"
            )
        (out_dir / "report.md").write_text(halt_report, encoding="utf-8")
        return {
            "status": "halted_by_groundability_guard",
            "halt_reason": halt_msg,
            "run_dir": str(out_dir),
            "requirements": reqs,
            "groundability": groundability,
        }

    # Stretch Goal 3: CLI Human Checkpoint
    if human_checkpoint and mode == "interactive" and approved_requirements is None:
        print(f"\n[Human Checkpoint] Review or edit requirements at: {out_dir / 'requirements.json'}")
        ans = input_fn("Approve requirements and proceed to generation? [Y/n]: ").strip().lower()
        if ans == "n":
            print("Generation aborted by requester at Human Checkpoint.")
            return {"status": "aborted_at_checkpoint", "run_dir": str(out_dir)}
        reqs = Requirements.model_validate_json((out_dir / "requirements.json").read_text(encoding="utf-8"))

    ev_cfg = dict(cfg.get("eval", {}))
    if quick:
        for key in ("min_total_cases", "target_answerable", "target_refuse", "target_edge"):
            if key in quick_cfg:
                ev_cfg[key] = quick_cfg[key]
    print(f"[ForgeAI 3/6] Auto-generating frozen Evaluation Benchmark (>= {int(ev_cfg.get('min_total_cases', 20))} cases)...")
    _stage(3, f"Generating eval cases (>= {int(ev_cfg.get('min_total_cases', 20))})")
    eval_set = generate_eval_set(
        corpus=corpus,
        reqs=reqs,
        llm=llm,
        min_total_cases=int(ev_cfg.get("min_total_cases", 20)),
        target_answerable=int(ev_cfg.get("target_answerable", 11)),
        target_refuse=int(ev_cfg.get("target_refuse", 5)),
        target_edge=int(ev_cfg.get("target_edge", 6)),
        holdout_ratio=float(ev_cfg.get("holdout_ratio", 0.20)),
    )
    (out_dir / "evalset.json").write_text(eval_set.model_dump_json(indent=2), encoding="utf-8")
    print(f"  -> Generated {len(eval_set.cases)} validated test cases.")

    print("[ForgeAI 4/6] Generating Declarative Agent Definition...")
    _stage(4, "Prompt tournament (3 candidates)" if enable_tournament else "Generating the agent definition")
    tournament_summary: Optional[List[Dict[str, Any]]] = None
    if enable_tournament:
        initial_agent, tournament_summary = run_prompt_tournament(
            reqs=reqs, corpus=corpus, eval_set=eval_set, llm=llm, agent_name=agent_name
        )
    else:
        initial_agent = generate_agent_definition(reqs=reqs, corpus=corpus, llm=llm, agent_name=agent_name)

    try:
        rel_docs = Path(initial_agent.docs_folder).resolve().relative_to(Path.cwd().resolve())
        initial_agent.docs_folder = rel_docs.as_posix()
    except Exception:
        pass
    (out_dir / "agent_definition_v1.json").write_text(initial_agent.model_dump_json(indent=2), encoding="utf-8")
    print(f"  -> Drafted '{initial_agent.agent_name}' with tools={initial_agent.tools}.")

    opt_cfg = dict(cfg.get("optimizer", {}))
    bud_cfg = dict(cfg.get("budget", {}))
    if quick:
        opt_cfg["max_iterations"] = int(quick_cfg.get("max_iterations", 1))
        bud_cfg["max_wall_clock_seconds"] = float(quick_cfg.get("max_wall_clock_seconds", bud_cfg.get("max_wall_clock_seconds", 1800)))
    print(f"[ForgeAI 5/6] Executing Critic–Optimizer Self-Improvement Loop (max {int(opt_cfg.get('max_iterations', 3))} iterations)...")
    _stage(5, f"Critic-optimizer fix loop (max {int(opt_cfg.get('max_iterations', 3))} iterations)")
    final_agent, iterations, loop_summary = run_critic_optimizer_loop(
        initial_agent=initial_agent,
        eval_set=eval_set,
        corpus=corpus,
        llm=llm,
        run_dir=out_dir,
        max_iterations=int(opt_cfg.get("max_iterations", 3)),
        max_tokens_budget=int(bud_cfg.get("max_tokens_per_run", 500000)),
        max_wall_clock_seconds=float(bud_cfg.get("max_wall_clock_seconds", 600.0)),
        early_stop_patience=int(opt_cfg.get("early_stop_patience", 2)),
        min_score_delta=float(bud_cfg.get("min_score_delta_to_continue", 0.01)),
        pipeline_start=pipeline_start,
    )
    try:
        rel_docs_final = Path(final_agent.docs_folder).resolve().relative_to(Path.cwd().resolve())
        final_agent.docs_folder = rel_docs_final.as_posix()
    except Exception:
        pass
    (out_dir / "agent_definition.json").write_text(final_agent.model_dump_json(indent=2), encoding="utf-8")
    print(
        f"  -> Pass rate progressed: {loop_summary['initial_pass_rate']:.1%} -> {loop_summary['final_pass_rate']:.1%} "
        f"({loop_summary['early_stop_reason']})"
    )

    baseline_comparison: Optional[Dict[str, Any]] = None
    if human_baseline_def is not None:
        print("  -> Running Factory vs. Human Baseline evaluation...")
        (out_dir / "human_baseline_agent_definition.json").write_text(
            human_baseline_def.model_dump_json(indent=2), encoding="utf-8"
        )
        baseline_comparison = evaluate_human_baseline(
            human_agent_def=human_baseline_def,
            factory_agent_def=final_agent,
            eval_set=eval_set,
            corpus=corpus,
            llm=llm,
            factory_results=iterations[-1].judge_results,
            factory_pass_rate=iterations[-1].overall_pass_rate,
            factory_avg_score=iterations[-1].avg_score,
        )

    loop_summary["pipeline_wall_clock_seconds"] = round(time.perf_counter() - pipeline_start, 2)
    print("[ForgeAI 6/6] Generating Honest Report & Calibrated Scorecard...")
    _stage(6, "Writing the honest report")
    scorecard, report_md = generate_honest_report(
        run_dir=out_dir,
        reqs=reqs,
        final_agent=final_agent,
        eval_set=eval_set,
        iterations=iterations,
        loop_summary=loop_summary,
        corpus=corpus,
        llm=llm,
        tournament_summary=tournament_summary,
        baseline_comparison=baseline_comparison,
        build_mode=build_mode,
    )
    print(f"  -> Completed in {loop_summary['pipeline_wall_clock_seconds']:.1f}s! Artifacts written to: {out_dir}")
    return {
        "status": "completed",
        "run_dir": str(out_dir),
        "requirements": reqs,
        "final_agent": final_agent,
        "eval_set": eval_set,
        "iterations": iterations,
        "scorecard": scorecard,
        "report_md": report_md,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ForgeAI — The Agent That Builds Agents")
    parser.add_argument("--brief", required=False, help="One-paragraph brief text OR path to a .txt file")
    parser.add_argument("--docs", required=False, help="Path to the document folder")
    parser.add_argument("--out", default="runs/custom_run", help="Output directory for run artifacts")
    parser.add_argument("--name", default=None, help="Optional agent name")
    parser.add_argument("--auto", action="store_true", default=True, help="Run unattended without CLI pause (default)")
    parser.add_argument("--interactive", action="store_true", help="Run interactive CLI intake dialogue")
    parser.add_argument("--checkpoint", action="store_true", help="Enable Human Checkpoint after requirements stage")
    parser.add_argument("--no-tournament", action="store_true", help="Disable Prompt Tournament")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick demo build: smaller eval set, no tournament, 1 fix-loop iteration (settings under quick_build in config.yaml)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continue an interrupted run (e.g. after a daily quota stop): replay saved model responses and call the model only for unfinished steps",
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "openai_compatible", "gemini", "ollama"],
        default=None,
        help="Explicitly select LLM provider (default: auto = Groq/OpenAI -> Gemini -> Ollama)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Explicitly switch to the offline deterministic rule-based engine (default requires a real model)",
    )
    # Regression mode CLI flags
    parser.add_argument("--regression", action="store_true", help="Run Regression Mode when documents change")
    parser.add_argument("--old-evalset", help="Path to existing evalset.json for regression mode")
    parser.add_argument("--old-scorecard", help="Path to existing scorecard.json for regression mode")
    parser.add_argument("--agent-def", help="Path to agent_definition.json for regression mode")

    args = parser.parse_args()

    if args.regression:
        if not (args.old_evalset and args.old_scorecard and args.docs and args.agent_def):
            parser.error("--regression requires --old-evalset, --old-scorecard, --docs, and --agent-def")
        out_p = Path(args.out)
        reg = run_regression_mode(
            old_evalset_path=args.old_evalset,
            old_scorecard_path=args.old_scorecard,
            new_docs_folder=args.docs,
            agent_def_path=args.agent_def,
            output_report_path=out_p / "regression_report.json" if args.out else None,
            output_markdown_path=out_p / "what_broke_report.md" if args.out else None,
            offline=args.offline,
            provider=args.provider,
        )
        print(json.dumps(reg, indent=2))
        return

    if not args.brief or not args.docs:
        parser.error("--brief and --docs are required to run the ForgeAI build pipeline.")

    brief_path = Path(args.brief)
    brief_text = brief_path.read_text(encoding="utf-8").strip() if brief_path.exists() and brief_path.is_file() else args.brief
    mode = "interactive" if args.interactive else "auto"

    run_forge_pipeline(
        brief=brief_text,
        docs_folder=args.docs,
        run_dir=args.out,
        mode=mode,
        agent_name=args.name,
        enable_tournament=not args.no_tournament,
        human_checkpoint=args.checkpoint,
        offline=args.offline,
        provider=args.provider,
        resume=args.resume,
        build_mode="quick" if args.quick else "full",
    )


if __name__ == "__main__":
    main()
