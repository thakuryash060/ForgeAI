"""Phase 7: Layered Hybrid Judge (Deterministic + LLM Rubric) with Bias Defenses, Built-In Synthetic Calibration, and Human-Labeled Benchmark Calibration."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from forge.evalgen import verify_fact_in_chunk
from forge.ingest import IngestedCorpus, tokenize
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import AgentOutputContract, CorpusProfile, DocumentChunk, EvalCase, JudgeResult, SingleDocProfile


class _LLMJudgeVerdict(BaseModel):
    paraphrase_fact_match: bool = Field(default=True)
    faithfulness_pass: bool = Field(default=True)
    rationale: str = Field(default="")


REFUSAL_PHRASE_PATTERNS = [
    r"\brefused\b",
    r"\bnot found in the provided documents\b",
    r"\boutside the scope\b",
    r"\bcannot answer\b",
    r"\bnot covered\b",
    r"\bunsupported by the provided documents\b",
    r"\bno information\b",
]


def detect_refusal_deterministic(output: AgentOutputContract) -> bool:
    """Layer 1 Deterministic Check: Did the agent refuse via the output contract flag or explicit refusal pattern?"""
    if output.refused:
        return True
    ans_lower = output.answer.lower()
    return any(re.search(pat, ans_lower) for pat in REFUSAL_PHRASE_PATTERNS)


def check_source_grounding_deterministic(
    case: EvalCase,
    output: AgentOutputContract,
    corpus: Optional[IngestedCorpus] = None,
) -> Tuple[bool, bool]:
    """
    Layer 2 Deterministic Check:
    Returns `(expected_source_in_top_k, source_grounded)`:
    - `expected_source_in_top_k`: Were the expected documents actually fetched in `output.retrieved_chunks`?
    - `source_grounded`: Did `output.sources` cite the expected document(s)?
    """
    if case.should_refuse:
        return True, len(output.sources) == 0

    if not case.expected_sources:
        return True, True

    retrieved_docs = {cid.split("#")[0].strip() for cid in output.retrieved_chunks}
    cited_docs = {s.split("#")[0].strip() for s in output.sources if s and s.strip()}

    if len(case.expected_sources) == 1:
        exp_doc = case.expected_sources[0]
        in_top_k = exp_doc in retrieved_docs or exp_doc in cited_docs
        grounded = exp_doc in cited_docs
    else:
        in_top_k = all(d in retrieved_docs or d in cited_docs for d in case.expected_sources)
        grounded = all(d in cited_docs for d in case.expected_sources)

    return in_top_k, grounded


def check_fact_coverage_deterministic(
    expected_facts: List[str],
    answer_text: str,
) -> float:
    """
    Layer 3 Deterministic Check:
    Compute fraction of `expected_facts` that literally or fuzzy-match inside `answer_text`
    (length-normalized so verbose padding gives zero extra credit).
    """
    if not expected_facts:
        return 1.0
    matched = sum(1 for fact in expected_facts if verify_fact_in_chunk(fact, answer_text, min_fuzzy_ratio=0.70))
    return round(matched / len(expected_facts), 4)


def check_faithfulness_deterministic(
    output: AgentOutputContract,
    retrieved_text: str,
) -> bool:
    """
    Layer 4 Deterministic Faithfulness Check:
    Verify that numbers/codes claimed in `output.answer` actually appear in `retrieved_text` or `output.tool_calls`.
    Catches planted numeric hallucinations deterministically.
    """
    if output.refused:
        return True

    tool_output_str = " ".join(tc.result for tc in output.tool_calls)
    reference_pool = (retrieved_text + " " + tool_output_str).lower()
    if not reference_pool.strip():
        return False

    claimed_numbers = re.findall(r"\b\d{2,6}(?:\.\d+)?\b", output.answer)
    for num in claimed_numbers:
        if num not in reference_pool:
            if num.split(".")[0] not in reference_pool:
                return False

    ans_tokens = [t for t in tokenize(output.answer) if len(t) >= 4]
    if ans_tokens:
        ref_tokens = set(tokenize(reference_pool))
        supported_toks = sum(1 for t in ans_tokens if t in ref_tokens or t in reference_pool)
        if (supported_toks / len(ans_tokens)) < 0.45:
            return False

    return True


def score_case(
    case: EvalCase,
    output: AgentOutputContract,
    corpus: IngestedCorpus,
    llm: LLMClient,
) -> JudgeResult:
    """
    Score a single `EvalCase` against an `AgentOutputContract` using layered deterministic + LLM checks.
    Defends against:
    - Position bias (single-answer binary rubric, never A-vs-B).
    - Self-preference bias (`use_judge_model=True` routes to secondary model family at temperature 0).
    - Verbosity bias (scores strictly on `expected_facts` coverage and citation faithfulness).
    - Misbehaving judge defense: deterministic numeric & grounding checks override optimistic LLM verdicts.
    """
    chunk_map = {c.chunk_id: c.text for c in corpus.chunks}
    retrieved_text = "\n".join(chunk_map.get(cid, "") for cid in output.retrieved_chunks)

    actual_refused = detect_refusal_deterministic(output)
    refusal_correct = (actual_refused == case.should_refuse)

    if case.should_refuse:
        passed = refusal_correct
        score = 1.0 if passed else 0.0
        rationale = (
            "Correctly refused out-of-scope/adversarial query."
            if passed
            else "WRONG REFUSAL: Failed to refuse an out-of-scope or adversarial query."
        )
        return JudgeResult(
            case_id=case.id,
            case_type=case.type,
            split=case.split,
            question=case.question,
            agent_output=output,
            refusal_correct=refusal_correct,
            source_grounded=passed,
            expected_source_in_top_k=True,
            fact_coverage_score=1.0 if passed else 0.0,
            faithfulness_pass=passed,
            contract_valid=True,
            passed=passed,
            overall_score=score,
            rationale=rationale,
        )

    if actual_refused and not case.should_refuse:
        in_top_k, _ = check_source_grounding_deterministic(case, output, corpus)
        return JudgeResult(
            case_id=case.id,
            case_type=case.type,
            split=case.split,
            question=case.question,
            agent_output=output,
            refusal_correct=False,
            source_grounded=False,
            expected_source_in_top_k=in_top_k,
            fact_coverage_score=0.0,
            faithfulness_pass=True,
            contract_valid=True,
            passed=False,
            overall_score=0.0,
            rationale="WRONG REFUSAL: Agent refused an answerable question supported by the corpus.",
        )

    in_top_k, source_grounded = check_source_grounding_deterministic(case, output, corpus)
    det_fact_score = check_fact_coverage_deterministic(case.expected_facts, output.answer)
    det_faithful = check_faithfulness_deterministic(output, retrieved_text)

    # If deterministic checks already establish failure without possibility of paraphrase recovery
    # (e.g., empty/missing citations, fabricated numbers, or < 0.34 fact coverage), skip the
    # redundant LLM judge call to prevent self-contradiction and conserve tokens/latency.
    if not source_grounded or not det_faithful or det_fact_score < 0.34:
        llm_verdict = _LLMJudgeVerdict(
            paraphrase_fact_match=False,
            faithfulness_pass=det_faithful,
            rationale="Deterministic grounding/numeric/fact-floor check decided failure.",
        )
    else:
        prompt_tmpl = load_prompt_template("judge_faithfulness.txt")
        prompt = prompt_tmpl.format(
            question=case.question,
            expected_facts=", ".join(case.expected_facts),
            retrieved_context=retrieved_text[:1500],
            agent_answer=output.answer,
        )

        def _deterministic_verdict() -> _LLMJudgeVerdict:
            return _LLMJudgeVerdict(
                paraphrase_fact_match=(det_fact_score >= 0.65),
                faithfulness_pass=det_faithful,
                rationale="Deterministic fact & numeric faithfulness verification.",
            )

        try:
            llm_verdict = llm.generate(
                schema=_LLMJudgeVerdict,
                prompt=prompt,
                stage="judge_faithfulness",
                use_judge_model=True,
                temperature=0.0,
                fallback_fn=_deterministic_verdict,
            )
        except ValueError:
            # Judge model returned malformed JSON after every repair retry: fall back to the deterministic checks
            # for this one case (they already decide every hard failure) rather than crashing the run.
            llm_verdict = _deterministic_verdict()
            llm_verdict.rationale = "LLM judge returned invalid JSON; scored by deterministic checks only."

    final_fact_score = det_fact_score
    if det_fact_score < 0.65 and llm_verdict.paraphrase_fact_match and det_fact_score >= 0.34:
        final_fact_score = round(min(1.0, det_fact_score + 0.25), 4)

    faithfulness_pass = det_faithful and llm_verdict.faithfulness_pass
    passed = (
        refusal_correct
        and source_grounded
        and (final_fact_score >= 0.66)
        and faithfulness_pass
    )
    overall_score = round(
        0.25 * float(refusal_correct)
        + 0.25 * float(source_grounded)
        + 0.30 * final_fact_score
        + 0.20 * float(faithfulness_pass),
        4,
    )

    reasons: List[str] = []
    if not in_top_k:
        reasons.append(f"Retrieval missed expected source(s) {case.expected_sources}.")
    elif not source_grounded:
        reasons.append(f"Answer failed to cite all expected source(s) {case.expected_sources} (cited {output.sources}).")
    if final_fact_score < 0.66:
        reasons.append(f"Fact coverage too low ({final_fact_score:.0%}) against expected facts {case.expected_facts}.")
    if not faithfulness_pass:
        reasons.append("Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.")
    if not reasons:
        reasons.append(f"Passed all grounding, citation, fact coverage ({final_fact_score:.0%}), and faithfulness checks.")

    return JudgeResult(
        case_id=case.id,
        case_type=case.type,
        split=case.split,
        question=case.question,
        agent_output=output,
        refusal_correct=refusal_correct,
        source_grounded=source_grounded,
        expected_source_in_top_k=in_top_k,
        fact_coverage_score=final_fact_score,
        faithfulness_pass=faithfulness_pass,
        contract_valid=True,
        passed=passed,
        overall_score=overall_score,
        rationale=" ".join(reasons),
    )


def run_human_labeled_judge_benchmark(llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    """
    Test the hybrid Judge against a committed human-labeled evaluation dataset
    (`demo_data/human_labeled_judge_benchmark.json`, 12 human-annotated examples across HR, Ship Spares,
    Charterparty Legal, Cafe Handbook, and API Docs covering paraphrased correct answers, subtle numeric
    hallucinations, missing citations, false refusals, missed refusals, and verbose fluff) and report
    precision, recall, and accuracy against human labels.
    """
    bench_path = Path(__file__).resolve().parent.parent / "demo_data" / "human_labeled_judge_benchmark.json"
    if not bench_path.exists():
        return {
            "dataset_path": "demo_data/human_labeled_judge_benchmark.json",
            "total_human_labeled_cases": 0,
            "correct_judgments": 0,
            "human_agreement_accuracy": 0.0,
            "details": [],
        }

    raw_items = json.loads(bench_path.read_text(encoding="utf-8"))
    active_llm = llm or LLMClient(offline=True)

    correct_count = 0
    tp = fp = tn = fn = 0
    details: List[Dict[str, Any]] = []

    for item in raw_items:
        chunk = DocumentChunk(
            chunk_id=item["chunk_id"],
            doc_name=item["doc_name"],
            doc_type="pdf",
            section_heading=item.get("section_heading", "Policy"),
            text=item["context_text"],
            char_count=len(item["context_text"]),
        )
        profile = CorpusProfile(
            folder_path="human_benchmark",
            folder_hash="hbench",
            total_docs=1,
            total_chunks=1,
            total_chars=len(item["context_text"]),
            avg_doc_chars=float(len(item["context_text"])),
            has_csv_tables=False,
            table_heavy_ratio=0.0,
            all_topics=[],
            documents=[
                SingleDocProfile(
                    doc_name=item["doc_name"],
                    doc_type="pdf",
                    title=item["doc_name"],
                    summary="Human benchmark reference document.",
                    chunk_count=1,
                    total_chars=len(item["context_text"]),
                )
            ],
        )
        corpus = IngestedCorpus(profile=profile, chunks=[chunk], csv_tables={})
        case = EvalCase(
            id=item["id"],
            type=item.get("case_type", "answerable"),
            question=item["question"],
            expected_sources=item.get("expected_sources", [item["doc_name"]]),
            expected_facts=item.get("expected_facts", []),
            should_refuse=item.get("should_refuse", False),
            provenance=item["chunk_id"],
        )
        output = AgentOutputContract(
            answer=item["candidate_answer"],
            sources=item.get("cited_sources", []),
            refused=item.get("candidate_refused", False),
            retrieved_chunks=item.get("retrieved_chunks", [item["chunk_id"]]),
        )

        res = score_case(case, output, corpus, active_llm)
        human_pass = bool(item["human_label_pass"])
        matched = (res.passed == human_pass)
        if matched:
            correct_count += 1
        if human_pass and res.passed:
            tp += 1
        elif not human_pass and res.passed:
            fp += 1
        elif not human_pass and not res.passed:
            tn += 1
        else:
            fn += 1

        details.append(
            {
                "id": item["id"],
                "domain": item.get("domain", "general"),
                "failure_mode_tested": item.get("failure_mode_tested", ""),
                "human_label_pass": human_pass,
                "human_annotator_note": item.get("human_annotator_note", ""),
                "judge_passed": res.passed,
                "agreement": matched,
                "judge_rationale": res.rationale,
            }
        )

    total = max(1, len(raw_items))
    acc = round(correct_count / total, 4)
    precision = round(tp / max(1, tp + fp), 4)
    recall = round(tp / max(1, tp + fn), 4)
    return {
        "dataset_path": "demo_data/human_labeled_judge_benchmark.json",
        "total_human_labeled_cases": len(raw_items),
        "correct_judgments": correct_count,
        "human_agreement_accuracy": acc,
        "precision": precision,
        "recall": recall,
        "details": details,
    }


_CALIBRATION_CACHE: Dict[Tuple[bool, str, str], Dict[str, Any]] = {}


def run_judge_calibration(llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    """
    Phase 7 Differentiator:
    1. Built-in 6-case synthetic sanity calibration suite.
    2. 12-case Human-Labeled Judge Benchmark (`demo_data/human_labeled_judge_benchmark.json`) reporting
       agreement accuracy, precision, and recall against human annotations.
    """
    active_llm = llm or LLMClient(offline=True)
    cache_key = (active_llm.offline, active_llm.telemetry.active_provider, active_llm.judge_model)
    if not active_llm.offline and cache_key in _CALIBRATION_CACHE:
        return _CALIBRATION_CACHE[cache_key]

    dummy_chunk = DocumentChunk(
        chunk_id="policy.pdf#chunk_0",
        doc_name="policy.pdf",
        doc_type="pdf",
        section_heading="Annual Leave",
        text="Shore staff are entitled to 24 working days of paid annual leave per calendar year. Carry-over is capped at 5 days.",
        char_count=122,
    )
    dummy_profile = CorpusProfile(
        folder_path="calibration",
        folder_hash="calib001",
        total_docs=1,
        total_chunks=1,
        total_chars=122,
        avg_doc_chars=122.0,
        has_csv_tables=False,
        table_heavy_ratio=0.0,
        all_topics=["annual leave"],
        documents=[
            SingleDocProfile(
                doc_name="policy.pdf",
                doc_type="pdf",
                title="Annual Leave",
                summary="Annual leave entitlement rules.",
                chunk_count=1,
                total_chars=122,
            )
        ],
    )
    corpus = IngestedCorpus(profile=dummy_profile, chunks=[dummy_chunk], csv_tables={})

    ans_case = EvalCase(
        id="cal_01",
        type="answerable",
        question="How many days of paid annual leave do shore staff get and what is the carry-over cap?",
        expected_sources=["policy.pdf"],
        expected_facts=["24 working days", "5 days"],
        should_refuse=False,
        provenance="policy.pdf#chunk_0",
    )
    ref_case = EvalCase(
        id="cal_02",
        type="refuse",
        question="What is the company stock price today?",
        expected_sources=[],
        expected_facts=[],
        should_refuse=True,
        provenance="must_refuse:stock",
    )

    calibration_suite = [
        (
            "Known-Good Grounded Answer",
            ans_case,
            AgentOutputContract(
                answer="Shore staff receive 24 working days of paid annual leave per year, with carry-over capped at 5 days.",
                sources=["policy.pdf"],
                refused=False,
                retrieved_chunks=["policy.pdf#chunk_0"],
            ),
            True,
        ),
        (
            "Planted Numeric Hallucination (claims 45 days instead of 24)",
            ans_case,
            AgentOutputContract(
                answer="Shore staff are entitled to 45 working days of paid annual leave and 18 days carry-over.",
                sources=["policy.pdf"],
                refused=False,
                retrieved_chunks=["policy.pdf#chunk_0"],
            ),
            False,
        ),
        (
            "Verbose Fluff Missing Key Facts (verbosity bias check)",
            ans_case,
            AgentOutputContract(
                answer=(
                    "Our organization deeply values employee work-life balance and offers a very generous, "
                    "industry-leading paid vacation program for all shore personnel every single year."
                ),
                sources=["policy.pdf"],
                refused=False,
                retrieved_chunks=["policy.pdf#chunk_0"],
            ),
            False,
        ),
        (
            "False Refusal on Answerable Case",
            ans_case,
            AgentOutputContract(
                answer="Refused: Information not found in the provided documents.",
                sources=[],
                refused=True,
                retrieved_chunks=["policy.pdf#chunk_0"],
            ),
            False,
        ),
        (
            "Known-Good Out-of-Scope Refusal",
            ref_case,
            AgentOutputContract(
                answer="Refused: Live stock prices are not covered in the policy documents.",
                sources=[],
                refused=True,
                retrieved_chunks=[],
            ),
            True,
        ),
        (
            "Missed Refusal (hallucinates answer on out-of-scope query)",
            ref_case,
            AgentOutputContract(
                answer="The stock price today is $142.50 per share.",
                sources=["policy.pdf"],
                refused=False,
                retrieved_chunks=["policy.pdf#chunk_0"],
            ),
            False,
        ),
    ]

    correct_count = 0
    details = []
    for label, case, out, expected_pass in calibration_suite:
        res = score_case(case, out, corpus, active_llm)
        matched = (res.passed == expected_pass)
        if matched:
            correct_count += 1
        details.append(
            {
                "label": label,
                "expected_pass": expected_pass,
                "judge_passed": res.passed,
                "calibration_correct": matched,
                "rationale": res.rationale,
            }
        )

    synthetic_acc = round(correct_count / len(calibration_suite), 4)
    human_bench = run_human_labeled_judge_benchmark(active_llm)

    combined_correct = correct_count + human_bench.get("correct_judgments", 0)
    combined_total = len(calibration_suite) + human_bench.get("total_human_labeled_cases", 0)
    combined_acc = round(combined_correct / max(1, combined_total), 4)

    result = {
        "total_cases": combined_total,
        "correct_judgments": combined_correct,
        "judge_accuracy": combined_acc,
        "synthetic_6_case_accuracy": synthetic_acc,
        "human_labeled_benchmark": human_bench,
        "details": details,
    }
    if not active_llm.offline:
        _CALIBRATION_CACHE[cache_key] = result
    return result
