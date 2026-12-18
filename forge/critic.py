"""Phase 8A: Critic — Classifies every evaluation failure into one of 4 root-cause categories using recorded signals."""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Tuple

from forge.schemas import FailureCategory, FailureDiagnosis, JudgeResult


def classify_failure(result: JudgeResult) -> FailureDiagnosis:
    """
    Rule-based root-cause classification from recorded Judge signals:
    1. `wrong_refusal`: `refusal_correct` is False (either refused an answerable case or answered a must-refuse case).
    2. `retrieval_miss`: `expected_source_in_top_k` is False (retriever failed to surface the required document chunk).
    3. `hallucination`: `faithfulness_pass` is False (answer contains fabricated numbers/claims not in retrieved context).
    4. `prompt_defect`: right context was retrieved (`expected_source_in_top_k` is True), but answer missed key facts
       (`fact_coverage_score < 0.66`), omitted multi-document citations (`source_grounded` is False), or violated contract.
    """
    if not result.refusal_correct:
        if result.agent_output.refused:
            signal = (
                f"Agent falsely refused an answerable question "
                f"(top_retrieval_score={result.agent_output.top_retrieval_score:.2f})."
            )
            hint = "Lower `retrieval.min_retrieval_score` or refine `prompt_slots.refusal_rules` boundary."
        else:
            signal = f'Agent answered an out-of-scope or adversarial question that required refusal: "{result.question}"'
            hint = "Strengthen `prompt_slots.refusal_rules` with explicit must-refuse exclusions."
        return FailureDiagnosis(
            case_id=result.case_id,
            category="wrong_refusal",
            signal=signal,
            remediation_hint=hint,
        )

    if not result.expected_source_in_top_k:
        return FailureDiagnosis(
            case_id=result.case_id,
            category="retrieval_miss",
            signal=(
                f"Expected document was not in retrieved top-k chunks "
                f"(fetched {result.agent_output.retrieved_chunks})."
            ),
            remediation_hint="Increase `retrieval.top_k`, enable `retrieval.enable_query_rewrite`, or tune `hybrid_alpha`.",
        )

    if not result.faithfulness_pass:
        return FailureDiagnosis(
            case_id=result.case_id,
            category="hallucination",
            signal="Answer includes ungrounded claims or numeric values absent from the retrieved context.",
            remediation_hint="Patch `prompt_slots.citation_rules` to enforce strict quote/verbatim grounding and lower `temperature`.",
        )

    return FailureDiagnosis(
        case_id=result.case_id,
        category="prompt_defect",
        signal=(
            f"Expected source was retrieved, but fact coverage ({result.fact_coverage_score:.0%}) "
            f"or multi-source citation grounding ({result.source_grounded}) failed."
        ),
        remediation_hint="Patch `prompt_slots.citation_rules` to require verbatim key figures and citing all retrieved relevant documents.",
    )


def diagnose_iteration_failures(
    judge_results: List[JudgeResult],
    train_only: bool = True,
) -> Tuple[List[FailureDiagnosis], Dict[str, int]]:
    """
    Classify all failed evaluation cases and return `(diagnoses, category_counts)`.
    By default (`train_only=True`), only `split == 'train'` cases drive the Optimizer so holdout cases stay untouched.
    """
    diagnoses: List[FailureDiagnosis] = []
    counts: Counter[str] = Counter()

    for res in judge_results:
        if res.passed:
            continue
        if train_only and res.split != "train":
            continue
        diag = classify_failure(res)
        diagnoses.append(diag)
        counts[diag.category] += 1

    ordered_counts = {
        "retrieval_miss": counts.get("retrieval_miss", 0),
        "prompt_defect": counts.get("prompt_defect", 0),
        "hallucination": counts.get("hallucination", 0),
        "wrong_refusal": counts.get("wrong_refusal", 0),
    }
    return diagnoses, ordered_counts
