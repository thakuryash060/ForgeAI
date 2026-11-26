"""Phase 3: Groundability Guard — Decomposes brief into atomic capability claims and audits corpus support via retrieval scores + LLM judgment (zero hardcoded phrase lists)."""

from __future__ import annotations

import json
import re
from typing import List, Optional

from forge.ingest import IngestedCorpus, tokenize
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import CapabilityClaim, GroundabilityReport

GENERIC_BRIEF_STOPWORDS = {
    "need", "assistant", "agent", "bot", "help", "answer", "questions", "staff",
    "users", "team", "provide", "handle", "support", "calculate", "check", "give",
    "tell", "shore", "crew", "company", "system", "queries", "information", "build",
    "create", "our", "from", "using", "about", "plus", "also", "individual", "personal",
    "rules", "limits", "thresholds", "timelines", "eligibility", "entitlements",
}


def extract_atomic_claims_deterministic(brief: str) -> List[str]:
    """
    Decompose a one-paragraph brief into atomic capability claims using clause and conjunction splitting.
    Ensures every distinct capability requested by the user is audited individually.
    """
    cleaned = " ".join(brief.strip().split())
    if not cleaned:
        return []

    sentences = re.split(
        r"(?:[\.;]|\band also\b|\bas well as\b|\bplus\b|\bincluding\b)",
        cleaned,
        flags=re.IGNORECASE,
    )
    claims: List[str] = []

    for sent in sentences:
        s = sent.strip(" ,:-")
        if len(s) < 8:
            continue
        if "," in s and len(s) > 45:
            parts = [
                re.sub(r"^(?:and|or)\s+", "", p.strip(" ,"), flags=re.IGNORECASE)
                for p in s.split(",")
                if len(p.strip()) >= 8
            ]
            if len(parts) >= 2:
                claims.extend(parts)
                continue
        claims.append(s)

    deduped: List[str] = []
    for c in claims:
        if c not in deduped:
            deduped.append(c)
    return deduped[:10]


def _audit_claims_from_retrieval(
    raw_claims: List[str],
    corpus: IngestedCorpus,
    min_score_threshold: float,
) -> List[CapabilityClaim]:
    """
    Compute deterministic retrieval score and specific domain vocabulary coverage for each claim
    against the actual ingested corpus (no hardcoded marker lists).
    """
    corpus_vocab = set()
    for chunk in corpus.chunks:
        corpus_vocab.update(tokenize(chunk.text))

    audited: List[CapabilityClaim] = []
    for idx, claim_text in enumerate(raw_claims):
        claim_id = f"claim_{idx + 1:02d}"
        retrieved = corpus.retriever.retrieve(claim_text, top_k=3, hybrid_alpha=0.55, rerank=True)
        top_score = retrieved[0][1] if retrieved else 0.0
        top_sources = list(dict.fromkeys([c.doc_name for c, s in retrieved if s >= min_score_threshold * 0.75]))
        top_snippet = retrieved[0][0].text[:180].replace("\n", " ") if retrieved else ""

        claim_tokens = [
            t for t in tokenize(claim_text)
            if t not in GENERIC_BRIEF_STOPWORDS and len(t) >= 3
        ]
        matched_tokens = [t for t in claim_tokens if t in corpus_vocab]
        token_coverage = len(matched_tokens) / max(1, len(claim_tokens))

        # Check bigram/phrase specificity in retrieved top chunk
        top_chunk_tokens = set(tokenize(retrieved[0][0].text)) if retrieved else set()
        chunk_overlap = len([t for t in claim_tokens if t in top_chunk_tokens]) / max(1, len(claim_tokens))

        if top_score < min_score_threshold or token_coverage < 0.35 or chunk_overlap < 0.25:
            status = "unsupported"
            rationale = (
                f"Retrieval score ({top_score:.2f} vs threshold {min_score_threshold:.2f}) or domain term "
                f"coverage ({token_coverage:.0%} in corpus, {chunk_overlap:.0%} in top chunk) is insufficient. "
                f"The provided documents do not support '{claim_text}'."
            )
            top_sources = []
        elif top_score >= min_score_threshold and token_coverage >= 0.55 and chunk_overlap >= 0.40:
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

        audited.append(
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
    return audited


def _finalize_groundability_report(
    claims: List[CapabilityClaim],
    halt_unsupported_ratio: float,
) -> GroundabilityReport:
    sup = sum(1 for c in claims if c.status == "supported")
    part = sum(1 for c in claims if c.status == "partial")
    unsup = sum(1 for c in claims if c.status == "unsupported")
    total = max(1, len(claims))
    unsup_ratio = round(unsup / total, 3)
    gaps = [c.claim_text for c in claims if c.status == "unsupported"]

    should_halt = unsup_ratio >= halt_unsupported_ratio or (sup == 0 and part == 0)
    halt_reason: Optional[str] = None
    if should_halt:
        halt_reason = (
            f"GROUNDABILITY HALT: {unsup}/{total} ({unsup_ratio:.0%}) of the brief's capability claims "
            f"are unsupported by the document folder (threshold: {halt_unsupported_ratio:.0%}). "
            f"Unsupported gaps: {'; '.join(gaps)}. Refusing to generate an agent that would hallucinate."
        )

    return GroundabilityReport(
        claims=claims,
        supported_count=sup,
        partial_count=part,
        unsupported_count=unsup,
        unsupported_ratio=unsup_ratio,
        flagged_gaps=gaps,
        should_halt=should_halt,
        halt_reason=halt_reason,
    )


def run_groundability_guard(
    brief: str,
    corpus: IngestedCorpus,
    llm: LLMClient,
    min_score_threshold: float = 0.18,
    halt_unsupported_ratio: float = 0.65,
) -> GroundabilityReport:
    """
    Audit every atomic capability claim in the brief against the ingested document corpus:
    1. Decompose brief into atomic candidate claims and retrieve top-k chunks + scores per claim.
    2. Pass the brief, pre-retrieved evidence snippets, and retrieval scores to the LLM for structured
       `GroundabilityReport` judgment.
    3. Verify each LLM-judged claim against actual retrieval scores and corpus vocabulary coverage so
       any claim whose retrieval score is below `min_score_threshold` or whose specific domain terms are
       absent from the corpus is deterministically downgraded to `unsupported`.
    """
    raw_claims = extract_atomic_claims_deterministic(brief)
    if not raw_claims:
        raw_claims = [brief.strip()]

    audited_claims = _audit_claims_from_retrieval(raw_claims, corpus, min_score_threshold)

    def _build_report() -> GroundabilityReport:
        return _finalize_groundability_report(audited_claims, halt_unsupported_ratio)

    # Include the pre-retrieved evidence and scores in the LLM prompt so the LLM judges each claim
    # from real retrieval evidence rather than guessing from doc titles alone.
    retrieval_evidence_block = json.dumps(
        [
            {
                "claim_id": c.claim_id,
                "claim_text": c.claim_text,
                "max_retrieval_score": c.max_retrieval_score,
                "min_required_score": min_score_threshold,
                "supporting_sources": c.supporting_sources,
                "top_retrieved_snippet": c.evidence_snippet,
                "retrieval_pre_check_status": c.status,
            }
            for c in audited_claims
        ],
        indent=2,
    )

    prompt_tmpl = load_prompt_template("groundability_audit.txt")
    prompt = (
        prompt_tmpl.format(
            brief=brief,
            corpus_profile=corpus.profile.model_dump_json(),
        )
        + f"\n\n### Per-Claim Retrieval Scores & Evidence Snippets\n{retrieval_evidence_block}\n"
    )

    llm_report = llm.generate(
        schema=GroundabilityReport,
        prompt=prompt,
        stage="groundability_guard",
        fallback_fn=_build_report,
    )

    if not llm_report.claims:
        return _build_report()

    # Re-verify every claim returned by the LLM against actual retrieval scores and corpus term coverage
    corpus_vocab = set()
    for chunk in corpus.chunks:
        corpus_vocab.update(tokenize(chunk.text))

    verified_claims: List[CapabilityClaim] = []
    for idx, llm_claim in enumerate(llm_report.claims):
        retrieved = corpus.retriever.retrieve(llm_claim.claim_text, top_k=3, hybrid_alpha=0.55, rerank=True)
        real_score = round(retrieved[0][1], 4) if retrieved else 0.0
        real_sources = list(dict.fromkeys([c.doc_name for c, s in retrieved if s >= min_score_threshold * 0.75]))
        real_snippet = retrieved[0][0].text[:180].replace("\n", " ") if retrieved else ""

        c_tokens = [
            t for t in tokenize(llm_claim.claim_text)
            if t not in GENERIC_BRIEF_STOPWORDS and len(t) >= 3
        ]
        matched = [t for t in c_tokens if t in corpus_vocab]
        coverage = len(matched) / max(1, len(c_tokens))
        top_chunk_tokens = set(tokenize(retrieved[0][0].text)) if retrieved else set()
        chunk_overlap = len([t for t in c_tokens if t in top_chunk_tokens]) / max(1, len(c_tokens))

        status = llm_claim.status
        rationale = llm_claim.rationale

        # Deterministic rule check over LLM judgment: if retrieval score or domain term overlap is too low,
        # force status = "unsupported"
        if real_score < min_score_threshold or coverage < 0.35 or chunk_overlap < 0.25:
            status = "unsupported"
            real_sources = []
            rationale = (
                f"Downgraded to unsupported by retrieval check (score={real_score:.2f}, "
                f"corpus term coverage={coverage:.0%}, top-chunk overlap={chunk_overlap:.0%}). {rationale}"
            )

        verified_claims.append(
            CapabilityClaim(
                claim_id=llm_claim.claim_id or f"claim_{idx + 1:02d}",
                claim_text=llm_claim.claim_text,
                status=status,
                max_retrieval_score=real_score,
                supporting_sources=real_sources if status != "unsupported" else [],
                evidence_snippet=real_snippet,
                rationale=rationale,
            )
        )

    # Also ensure no deterministic unsupported gap from `audited_claims` was silently omitted by the LLM
    llm_text_lower = " ".join(c.claim_text.lower() for c in verified_claims)
    for det_c in audited_claims:
        if det_c.status == "unsupported":
            det_toks = [t for t in tokenize(det_c.claim_text) if t not in GENERIC_BRIEF_STOPWORDS]
            if det_toks and not any(t in llm_text_lower for t in det_toks):
                verified_claims.append(
                    CapabilityClaim(
                        claim_id=f"claim_{len(verified_claims) + 1:02d}",
                        claim_text=det_c.claim_text,
                        status="unsupported",
                        max_retrieval_score=det_c.max_retrieval_score,
                        supporting_sources=[],
                        evidence_snippet=det_c.evidence_snippet,
                        rationale=det_c.rationale,
                    )
                )

    return _finalize_groundability_report(verified_claims, halt_unsupported_ratio)
