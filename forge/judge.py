"""Phase 7: Layered Hybrid Judge (Deterministic + LLM Rubric) with Bias Defenses, Built-In Synthetic Calibration, and Human-Labeled Benchmark Calibration."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from forge.evalgen import verify_fact_in_chunk
from forge.ingest import IngestedCorpus, tokenize
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import AgentOutputContract, CorpusProfile, DocumentChunk, EvalCase, JudgeResult, SingleDocProfile


class _FactEvidence(BaseModel):
    fact: str
    answer_quote: str = Field(default="")


class _LLMJudgeVerdict(BaseModel):
    """Claim-level judge verdict. The judge must *point at* evidence; booleans are derived in code, not trusted."""

    covered_facts: List[_FactEvidence] = Field(default_factory=list)
    unsupported_claims: List[str] = Field(default_factory=list)
    rationale: str = Field(default="")


_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"}
_NUM_WORD_RE = re.compile(
    r"\b(" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r")(?:[\s-]+(one|two|three|four|five|six|seven|eight|nine))?\b",
    re.IGNORECASE,
)


def normalize_number_words(text: str) -> str:
    """Rewrite spelled-out numbers ("twenty-six", "five") as digits so paraphrased figures still match."""

    def _sub(m: "re.Match[str]") -> str:
        head = m.group(1).lower()
        tail = (m.group(2) or "").lower()
        if tail and head in _TENS:
            return str(_NUMBER_WORDS[head] + _NUMBER_WORDS[tail])
        if tail:
            return f"{_NUMBER_WORDS[head]} {_NUMBER_WORDS[tail]}"
        return str(_NUMBER_WORDS[head])

    return _NUM_WORD_RE.sub(_sub, text)


def _numbers(text: str) -> List[str]:
    return re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))


def _stem_set(text: str, min_len: int = 4) -> set:
    return {t[:5] for t in tokenize(text) if len(t) >= min_len}


def _quote_in_text(quote: str, text: str) -> bool:
    """True when `quote` really occurs in `text` (exact after whitespace/case folding, or >=80% token overlap)."""
    q = " ".join(quote.lower().split()).strip(" .,;:\"'")
    t = " ".join(text.lower().split())
    if len(q) < 3:
        return False
    if q in t:
        return True
    q_toks = tokenize(q)
    if not q_toks:
        return False
    t_toks = set(tokenize(t))
    return sum(1 for tok in q_toks if tok in t_toks) / len(q_toks) >= 0.8


def verify_llm_fact_coverage(fact: str, quote: str, answer: str) -> bool:
    """
    Accept the judge's claim that `answer` conveys `fact` only if the quoted span really is in the answer and,
    when the fact carries numbers, the quote carries the same numbers (number words normalised to digits).
    Stops a lenient judge from crediting vague fluff such as "a reasonable percentage cap".
    """
    if not quote or not _quote_in_text(quote, answer):
        return False
    fact_nums = _numbers(normalize_number_words(fact))
    if fact_nums:
        quote_nums = set(_numbers(normalize_number_words(quote)))
        return all(n in quote_nums for n in fact_nums)
    # Non-numeric fact: at least half of its words must be in the quote, matched by 4-letter stem
    # ("writing" ~ "written") or by acronym ("VP" ~ "Vice President").
    fact_words = [w for w in re.findall(r"[A-Za-z]+", fact) if len(w) >= 2 and w.lower() in tokenize(w)]
    if not fact_words:
        return False
    quote_stems = {t[:4] for t in tokenize(quote)}
    matched = [w.lower()[:4] in quote_stems for w in fact_words]
    for acro in re.findall(r"\b[A-Z]{2,5}\b", quote):
        for start in range(len(fact_words) - len(acro) + 1):
            run = fact_words[start : start + len(acro)]
            if "".join(w[0].upper() for w in run) == acro:
                for k in range(start, start + len(acro)):
                    matched[k] = True
    return sum(matched) / len(fact_words) >= 0.5


def verify_unsupported_claim(claim: str, answer: str, reference_text: str) -> bool:
    """
    Uphold the judge's "unsupported claim" veto only when it is substantiated:
    1. the claim must actually appear in the agent answer (a judge cannot fail an answer for words it invented), and
    2. it must carry a number absent from the context, or at least a third of its content words must be absent
       from the context (so harmless paraphrase such as "used by" vs "utilized on or before" cannot veto a pass).
    """
    if not _quote_in_text(claim, answer):
        return False
    ref_norm = normalize_number_words(reference_text.lower()).replace(",", "")
    ref_nums = set(_numbers(ref_norm))
    for num in _numbers(normalize_number_words(claim)):
        if num not in ref_nums and num.split(".")[0] not in ref_nums:
            return True
    claim_stems = _stem_set(claim)
    if not claim_stems:
        return False
    ref_stems = _stem_set(ref_norm)
    missing = [s for s in claim_stems if s not in ref_stems]
    return len(missing) >= 1 and len(missing) / len(claim_stems) >= 0.34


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
    return round(len(deterministic_covered_facts(expected_facts, answer_text)) / len(expected_facts), 4)


def deterministic_covered_facts(expected_facts: List[str], answer_text: str) -> List[str]:
    """Expected facts that literally or fuzzy-match the answer (spelled-out numbers count as digits)."""
    norm_answer = normalize_number_words(answer_text)
    return [
        fact
        for fact in expected_facts
        if verify_fact_in_chunk(fact, answer_text, min_fuzzy_ratio=0.70)
        or verify_fact_in_chunk(fact, norm_answer, min_fuzzy_ratio=0.70)
    ]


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
    det_covered = deterministic_covered_facts(case.expected_facts, output.answer)
    det_faithful = check_faithfulness_deterministic(output, retrieved_text)
    tool_text = "\n".join(f"[tool {tc.tool_name}] {tc.result}" for tc in output.tool_calls) if output.tool_calls else ""
    reference_text = (retrieved_text + "\n" + tool_text).strip()

    def _deterministic_verdict() -> _LLMJudgeVerdict:
        return _LLMJudgeVerdict(
            covered_facts=[_FactEvidence(fact=f, answer_quote=f) for f in det_covered],
            unsupported_claims=[],
            rationale="Deterministic fact & numeric faithfulness verification.",
        )

    judge_vetoes: List[str] = []
    llm_covered: List[str] = []
    # Hard deterministic failures (missing/wrong citations, fabricated numbers) are final: the LLM judge is never
    # asked, so it can neither rescue them nor contradict them. Everything else goes to the claim-level LLM judge.
    if source_grounded and det_faithful:
        prompt_tmpl = load_prompt_template("judge_faithfulness.txt")
        prompt = prompt_tmpl.format(
            question=case.question,
            expected_facts="\n".join(f"- {f}" for f in case.expected_facts) or "- (none)",
            retrieved_context=reference_text[:4000],
            agent_answer=output.answer,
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

        # Judge-the-judge: every LLM claim must be backed by text we can check, otherwise it is ignored.
        expected_lower = {f.lower(): f for f in case.expected_facts}
        for ev in llm_verdict.covered_facts:
            key = ev.fact.strip().lower()
            fact = expected_lower.get(key) or next(
                (orig for low, orig in expected_lower.items() if key and (key in low or low in key)), None
            )
            if fact and fact not in det_covered and verify_llm_fact_coverage(fact, ev.answer_quote, output.answer):
                llm_covered.append(fact)
        judge_vetoes = [
            c for c in llm_verdict.unsupported_claims if c and verify_unsupported_claim(c, output.answer, reference_text)
        ]

    covered = list(dict.fromkeys(det_covered + llm_covered))
    final_fact_score = round(len(covered) / len(case.expected_facts), 4) if case.expected_facts else 1.0
    faithfulness_pass = det_faithful and not judge_vetoes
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
    if not det_faithful:
        reasons.append("Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.")
    elif judge_vetoes:
        reasons.append(f"Hallucination detected by LLM judge (verified against context): {judge_vetoes[:2]}.")
    if not reasons:
        reasons.append(f"Passed all grounding, citation, fact coverage ({final_fact_score:.0%}), and faithfulness checks.")
    if llm_covered and passed:
        reasons.append(f"Paraphrased facts credited by LLM judge with verified quotes: {llm_covered}.")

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
    (`demo_data/human_labeled_judge_benchmark.json`, 20 human-annotated examples across HR, Ship Spares,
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


def _calibration_disk_path(llm: LLMClient) -> Optional[Path]:
    """Live calibration results are stored per (provider, judge model, benchmark file, judge prompt), so the 26
    calibration judge calls are paid once per judge model instead of once per build."""
    try:
        root = Path(__file__).resolve().parent.parent
        bench = (root / "demo_data" / "human_labeled_judge_benchmark.json").read_bytes()
        prompt = load_prompt_template("judge_faithfulness.txt").encode("utf-8")
        src = Path(__file__).read_bytes()
    except Exception:
        return None
    digest = hashlib.sha256(
        b"|".join([llm.telemetry.active_provider.encode(), llm.judge_model.encode(), bench, prompt, src])
    ).hexdigest()[:24]
    cache_dir = Path(llm.config.get("ingestion", {}).get("cache_dir", ".forge_cache")) / "judge_calibration"
    return cache_dir / f"{digest}.json"


def run_judge_calibration(llm: Optional[LLMClient] = None, allow_live: bool = True) -> Dict[str, Any]:
    """
    `allow_live=False` (quick builds): reuse a stored live calibration for this judge model if one exists,
    otherwise run the calibration with the deterministic judge layer only and label the result as such.
    
    Phase 7 Differentiator:
    1. Built-in 6-case synthetic sanity calibration suite.
    2. 20-case Human-Labeled Judge Benchmark (`demo_data/human_labeled_judge_benchmark.json`) reporting
       agreement accuracy, precision, and recall against human annotations.
    """
    active_llm = llm or LLMClient(offline=True)
    cache_key = (active_llm.offline, active_llm.telemetry.active_provider, active_llm.judge_model)
    if not active_llm.offline and cache_key in _CALIBRATION_CACHE:
        return _CALIBRATION_CACHE[cache_key]
    disk_path = _calibration_disk_path(active_llm) if not active_llm.offline else None
    if disk_path is not None and disk_path.exists():
        try:
            stored = json.loads(disk_path.read_text(encoding="utf-8"))
            stored["judge_mode"] = f"live judge `{active_llm.judge_model}` (stored result from an earlier build)"
            _CALIBRATION_CACHE[cache_key] = stored
            return stored
        except Exception:
            pass
    if not active_llm.offline and not allow_live:
        quick = run_judge_calibration(LLMClient(config=active_llm.config, offline=True))
        quick = dict(quick)
        quick["judge_mode"] = (
            "deterministic checks only (quick build: the live judge calibration was skipped to save time; "
            "a full build measures it once per judge model and later builds reuse it)"
        )
        return quick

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
    result["judge_mode"] = (
        "deterministic checks only (offline)" if active_llm.offline else f"live judge `{active_llm.judge_model}`"
    )
    if not active_llm.offline:
        _CALIBRATION_CACHE[cache_key] = result
        if disk_path is not None:
            try:
                disk_path.parent.mkdir(parents=True, exist_ok=True)
                disk_path.write_text(json.dumps(result), encoding="utf-8")
            except Exception:
                pass
    return result


def main() -> None:
    """`python -m forge.judge [--offline]`: print the judge's agreement with the human-labeled benchmark."""
    import argparse

    parser = argparse.ArgumentParser(description="Measure ForgeAI judge agreement with human labels")
    parser.add_argument("--offline", action="store_true", help="Deterministic layer only (no LLM judge)")
    parser.add_argument("--provider", default=None, choices=["auto", "openai_compatible", "gemini", "ollama"])
    parser.add_argument("--out", default=None, help="Optional path for the JSON result")
    args = parser.parse_args()

    llm = LLMClient(offline=args.offline, provider=args.provider)
    llm.resolve_provider()
    res = run_human_labeled_judge_benchmark(llm)
    mode = "deterministic only" if args.offline else f"{llm.telemetry.active_provider} / judge {llm.judge_model}"
    print(f"Judge mode: {mode}")
    for d in res["details"]:
        mark = "ok  " if d["agreement"] else "MISS"
        human = "PASS" if d["human_label_pass"] else "FAIL"
        judge = "PASS" if d["judge_passed"] else "FAIL"
        print(f"  {mark} {d['id']}  human={human} judge={judge}  {d['failure_mode_tested']}")
    print(
        f"Agreement {res['correct_judgments']}/{res['total_human_labeled_cases']} = {res['human_agreement_accuracy']:.1%} "
        f"| precision {res['precision']:.1%} | recall {res['recall']:.1%}"
    )
    if args.out:
        res["judge_mode"] = mode
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(res, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
