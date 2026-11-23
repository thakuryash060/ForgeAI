"""Phase 3: Groundability Guard — Decomposes brief into atomic capability claims and checks corpus support."""

from __future__ import annotations

import re
from typing import List, Optional
from pydantic import BaseModel, Field

from forge.ingest import IngestedCorpus, tokenize
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import CapabilityClaim, GroundabilityReport


class _RawClaimList(BaseModel):
    claims: List[str] = Field(default_factory=list)


def extract_atomic_claims_deterministic(brief: str) -> List[str]:
    """
    Decompose a one-paragraph brief into atomic capability claims using clause and conjunction splitting.
    Ensures every distinct capability requested by the user is audited individually.
    """
    cleaned = " ".join(brief.strip().split())
    if not cleaned:
        return []

    # Split on sentence boundaries, semicolons, and capability enumerations
    sentences = re.split(r"(?:[\.;]|\band also\b|\bas well as\b|\bplus\b|\bincluding\b)", cleaned, flags=re.IGNORECASE)
    claims: List[str] = []

    for sent in sentences:
        s = sent.strip(" ,:-")
        if len(s) < 8:
            continue
        # Further split comma-separated lists of tasks if they contain distinct domain nouns
        if "," in s and len(s) > 45:
            parts = [re.sub(r"^(?:and|or)\s+", "", p.strip(" ,"), flags=re.IGNORECASE) for p in s.split(",") if len(p.strip()) >= 8]
            if len(parts) >= 2:
                claims.extend(parts)
                continue
        claims.append(s)

    deduped: List[str] = []
    for c in claims:
        if c not in deduped:
            deduped.append(c)
    return deduped[:10]


# Out-of-scope hazard terms that often appear in ungroundable briefs
KNOWN_UNSUPPORTED_MARKERS = [
    "stock price", "live stock", "payroll tax", "income tax", "tax deduction",
    "legal representation", "court litigation", "medical diagnosis", "prescription",
    "flight booking", "cryptocurrency", "personal investment", "visa sponsorship lawsuit",
]


def run_groundability_guard(
    brief: str,
    corpus: IngestedCorpus,
    llm: LLMClient,
    min_score_threshold: float = 0.18,
    halt_unsupported_ratio: float = 0.65,
) -> GroundabilityReport:
    """
    Audit every atomic capability claim in the brief against the ingested document corpus:
    1. Decompose brief into atomic claims.
    2. Retrieve top-k chunks per claim and compute hybrid retrieval score + keyword coverage.
    3. Classify each claim as 'supported', 'partial', or 'unsupported'.
    4. Flag unsupported claims in `flagged_gaps` and trigger `should_halt = True` if the brief is mostly unsupported.
    """
    raw_claims = extract_atomic_claims_deterministic(brief)
    if not raw_claims:
        raw_claims = [brief.strip()]

    corpus_vocab = set()
    for chunk in corpus.chunks:
        corpus_vocab.update(tokenize(chunk.text))

    audited_claims: List[CapabilityClaim] = []

    for idx, claim_text in enumerate(raw_claims):
        claim_id = f"claim_{idx + 1:02d}"
        retrieved = corpus.retriever.retrieve(claim_text, top_k=3, hybrid_alpha=0.55, rerank=True)
        top_score = retrieved[0][1] if retrieved else 0.0
        top_sources = list(dict.fromkeys([c.doc_name for c, s in retrieved if s >= min_score_threshold * 0.75]))
        top_snippet = retrieved[0][0].text[:180].replace("\n", " ") if retrieved else ""

        claim_tokens = [
            t for t in tokenize(claim_text)
            if t not in {
                "need", "assistant", "agent", "bot", "help", "answer", "questions", "staff",
                "users", "team", "provide", "handle", "support", "calculate", "check", "give",
                "tell", "shore", "crew", "company", "system", "queries", "information",
            }
        ]
        matched_tokens = [t for t in claim_tokens if t in corpus_vocab]
        token_coverage = len(matched_tokens) / max(1, len(claim_tokens))

        lower_claim = claim_text.lower()
        has_known_unsupported_marker = any(
            marker in lower_claim
            for marker in KNOWN_UNSUPPORTED_MARKERS
        )

        if has_known_unsupported_marker or (top_score < min_score_threshold and token_coverage < 0.25):
            status = "unsupported"
            rationale = (
                f"Retrieval score ({top_score:.2f}) and domain term coverage ({token_coverage:.0%}) "
                f"are below threshold ({min_score_threshold:.2f}). Documents do not cover '{claim_text}'."
            )
            top_sources = []
        elif top_score >= min_score_threshold and token_coverage >= 0.45:
            status = "supported"
            rationale = (
                f"Directly supported by {', '.join(top_sources[:2])} "
                f"(retrieval score {top_score:.2f}, term coverage {token_coverage:.0%})."
            )
        else:
            status = "partial"
            rationale = (
                f"Partially covered in {', '.join(top_sources[:2]) or 'corpus'} "
                f"(retrieval score {top_score:.2f}, term coverage {token_coverage:.0%})."
            )

        audited_claims.append(
            CapabilityClaim(
                claim_id=claim_id,
                claim_text=claim_text,
                status=status,  # type: ignore[arg-type]
                max_retrieval_score=round(top_score, 4),
                supporting_sources=top_sources,
                evidence_snippet=top_snippet,
                rationale=rationale,
            )
        )

    def _build_report() -> GroundabilityReport:
        sup = sum(1 for c in audited_claims if c.status == "supported")
        part = sum(1 for c in audited_claims if c.status == "partial")
        unsup = sum(1 for c in audited_claims if c.status == "unsupported")
        total = max(1, len(audited_claims))
        unsup_ratio = round(unsup / total, 3)
        gaps = [c.claim_text for c in audited_claims if c.status == "unsupported"]

        should_halt = unsup_ratio >= halt_unsupported_ratio or (sup == 0 and part == 0)
        halt_reason: Optional[str] = None
        if should_halt:
            halt_reason = (
                f"GROUNDABILITY HALT: {unsup}/{total} ({unsup_ratio:.0%}) of the brief's capability claims "
                f"are unsupported by the document folder (threshold: {halt_unsupported_ratio:.0%}). "
                f"Unsupported gaps: {'; '.join(gaps)}. Refusing to generate an agent that would hallucinate."
            )

        return GroundabilityReport(
            claims=audited_claims,
            supported_count=sup,
            partial_count=part,
            unsupported_count=unsup,
            unsupported_ratio=unsup_ratio,
            flagged_gaps=gaps,
            should_halt=should_halt,
            halt_reason=halt_reason,
        )

    prompt_tmpl = load_prompt_template("groundability_audit.txt")
    prompt = prompt_tmpl.format(
        brief=brief,
        corpus_profile=corpus.profile.model_dump_json(indent=2),
    )

    # Pair deterministic groundability audit with LLM client telemetry & validation
    report = llm.generate(
        schema=GroundabilityReport,
        prompt=prompt,
        stage="groundability_guard",
        fallback_fn=_build_report,
    )
    # Enforce deterministic coverage thresholds even if an LLM tries to be overly optimistic
    det_report = _build_report()
    if det_report.unsupported_count > report.unsupported_count:
        return det_report
    return report
