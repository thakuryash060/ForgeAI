"""Phase 4: Declarative Agent Generator (Slotted System Prompt, Corpus-Driven Retrieval Heuristics, Strict Tool Filter)."""

from __future__ import annotations

import json
import re
from typing import List, Literal, Optional

from forge.ingest import IngestedCorpus
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import (
    AgentDef,
    CorpusProfile,
    OutputContractSpec,
    PromptSlots,
    Requirements,
    RetrievalConfig,
)

AllowedTool = Literal["csv_lookup", "calculator", "http_api", "current_date"]


def derive_retrieval_heuristics(profile: CorpusProfile) -> RetrievalConfig:
    """
    Derive initial chunking and hybrid retrieval parameters deterministically from the CorpusProfile
    (average document length, table-heaviness, presence of CSV catalogues) rather than blind LLM guessing.
    """
    if profile.has_csv_tables or profile.table_heavy_ratio >= 0.35:
        # Table-heavy / part-number corpus: favor BM25 exact keyword match (lower hybrid_alpha) and compact chunks
        chunk_size = 480
        overlap = 80
        top_k = 4
        hybrid_alpha = 0.40  # 60% BM25, 40% Dense Vector
        enable_query_rewrite = False
        min_score = 0.14
    elif profile.avg_doc_chars > 4000:
        # Long prose policy PDFs: medium chunks with generous overlap
        chunk_size = 620
        overlap = 110
        top_k = 3
        hybrid_alpha = 0.60  # 40% BM25, 60% Dense Vector
        enable_query_rewrite = False
        min_score = 0.15
    else:
        chunk_size = 550
        overlap = 90
        top_k = 3
        hybrid_alpha = 0.55
        enable_query_rewrite = False
        min_score = 0.14

    return RetrievalConfig(
        chunk_size=chunk_size,
        overlap=overlap,
        top_k=top_k,
        hybrid_alpha=hybrid_alpha,
        rerank=True,
        min_retrieval_score=min_score,
        enable_query_rewrite=enable_query_rewrite,
    )


def select_verified_tools(reqs: Requirements, corpus: IngestedCorpus) -> List[AllowedTool]:
    """
    Deterministic filter over proposed tools.
    Default is NONE (`[]`). A tool is attached ONLY if:
    1. It is marked `needed=True` in `Requirements.needs_tools`, AND
    2. It passes the domain/corpus hygiene gate (e.g., `csv_lookup` requires actual CSV tables;
       `http_api` requires explicit weather terms in the brief).
    """
    brief_lower = reqs.brief.lower()
    selected: List[AllowedTool] = []

    for spec in reqs.needs_tools:
        if not spec.needed:
            continue
        t_name = spec.tool_name
        if t_name == "csv_lookup":
            if corpus.profile.has_csv_tables:
                selected.append("csv_lookup")
        elif t_name == "calculator":
            is_hr_only = ("hr" in brief_lower or "human resource" in brief_lower) and not corpus.profile.has_csv_tables
            if not is_hr_only:
                selected.append("calculator")
        elif t_name == "http_api":
            if any(w in brief_lower for w in ["weather", "forecast", "open-meteo", "meteorological", "wind speed"]):
                selected.append("http_api")
        elif t_name == "current_date":
            if any(w in brief_lower for w in ["today's date", "current date", "what day is today"]):
                selected.append("current_date")

    return selected


def build_prompt_slots_for_variant(
    reqs: Requirements,
    corpus: IngestedCorpus,
    tools: List[AllowedTool],
    style_variant: str = "standard",
) -> PromptSlots:
    """Construct a structured `PromptSlots` object tailored to the requirements and candidate style variant."""
    doc_names = ", ".join(d.doc_name for d in corpus.profile.documents)
    must_answer_str = "; ".join(reqs.must_answer_topics[:10])
    must_refuse_str = "; ".join(reqs.must_refuse_topics[:10])

    if tools:
        tool_rules = (
            f"Attached tools: {', '.join(tools)}. "
            "Invoke `csv_lookup` when querying tabular part numbers, stock, or unit prices. "
            "Invoke `calculator` for exact multi-unit price, discount, or threshold arithmetic. "
            "Never invoke unattached tools or fabricate tool outputs."
        )
    else:
        tool_rules = "No external tools are attached. Answer strictly using the retrieved document passages."

    if style_variant == "conservative_auditor":
        role = (
            f"You are a Strict Compliance & Evidence Auditor Assistant for: {reqs.brief}. "
            f"Your sole authority is the ingested document folder ({doc_names})."
        )
        tone = f"{reqs.tone} Prefer bulleted policy facts and exact numbers over conversational prose."
        citation_rules = (
            "Cite exact document filenames in `sources` (e.g., ['leave_policy.pdf']). "
            "Every numeric figure, eligibility rule, or part specification MUST match the retrieved text verbatim."
        )
    elif style_variant == "concise_direct":
        role = f"You are a Concise Domain Assistant built for: {reqs.brief}."
        tone = "Ultra-concise, direct, and technical. State the exact rule or figure in 1-3 sentences."
        citation_rules = f"Ground all answers in ({doc_names}) and populate `sources` with every referenced file."
    else:
        # "standard" balanced analytical prompt (Iteration 0 baseline)
        role = (
            f"You are a specialized domain assistant fulfilling the brief: '{reqs.brief}'. "
            f"You serve {reqs.audience}."
        )
        tone = reqs.tone
        citation_rules = (
            f"Base your answer on the retrieved passages from ({doc_names}) and list cited filenames in `sources`."
        )

    scope = f"{reqs.scope} Covered topics include: {must_answer_str}."
    refusal_rules = (
        f"You MUST refuse (`refused: true`, `sources: []`) any question outside the provided documents or covering "
        f"these prohibited/ungroundable topics: {must_refuse_str}. "
        f"If the retrieved passages do not contain the answer, state clearly that the information is not found in the provided documents."
    )

    return PromptSlots(
        role=role,
        scope=scope,
        tone=tone,
        refusal_rules=refusal_rules,
        citation_rules=citation_rules,
        tool_rules=tool_rules,
    )


def generate_agent_definition(
    reqs: Requirements,
    corpus: IngestedCorpus,
    llm: LLMClient,
    agent_name: Optional[str] = None,
    style_variant: str = "standard",
) -> AgentDef:
    """
    Generate a complete declarative `AgentDef` from validated `Requirements` and `IngestedCorpus`.
    """
    if not agent_name:
        slug = re.sub(r"[^a-z0-9]+", "_", reqs.brief.lower()).strip("_")
        agent_name = "_".join(slug.split("_")[:4]) + "_agent"

    verified_tools = select_verified_tools(reqs, corpus)
    retrieval_cfg = derive_retrieval_heuristics(corpus.profile)

    def _fallback_slots() -> PromptSlots:
        return build_prompt_slots_for_variant(reqs, corpus, verified_tools, style_variant=style_variant)

    prompt_tmpl = load_prompt_template("agent_generator.txt")
    compact_reqs = json.dumps(reqs.model_dump(exclude={"groundability", "clarifying_questions"}))
    compact_profile = json.dumps(
        {
            "total_docs": corpus.profile.total_docs,
            "has_csv_tables": corpus.profile.has_csv_tables,
            "documents": [
                {"doc_name": d.doc_name, "doc_type": d.doc_type, "title": d.title, "topics": d.top_topics[:5]}
                for d in corpus.profile.documents
            ],
        }
    )
    prompt = prompt_tmpl.format(
        style_variant=style_variant,
        requirements_json=compact_reqs,
        corpus_profile=compact_profile,
    )

    slots = llm.generate(
        schema=PromptSlots,
        prompt=prompt,
        stage=f"agent_generator_{style_variant}",
        fallback_fn=_fallback_slots,
    )
    # Enforce tool hygiene in the tool_rules slot
    if not verified_tools:
        slots.tool_rules = "No external tools are attached. Answer strictly using the retrieved document passages."

    compiled_prompt = slots.compile_prompt()
    refusal_policy = (
        f"Deterministic refusal if top retrieval score < {retrieval_cfg.min_retrieval_score:.2f} "
        f"or query matches must_refuse_topics ({', '.join(reqs.must_refuse_topics[:5])})."
    )

    return AgentDef(
        agent_name=agent_name,
        version=1,
        docs_folder=corpus.profile.folder_path,
        prompt_slots=slots,
        system_prompt=compiled_prompt,
        retrieval=retrieval_cfg,
        tools=verified_tools,
        output_contract=OutputContractSpec(),
        refusal_policy=refusal_policy,
        temperature=0.1,
    )


def generate_candidate_prompts(
    reqs: Requirements,
    corpus: IngestedCorpus,
    llm: LLMClient,
    agent_name: Optional[str] = None,
) -> List[AgentDef]:
    """
    Stretch Goal (Prompt Tournament): Generate 3 distinct candidate `AgentDef` variants
    (`standard`, `conservative_auditor`, `concise_direct`) to compete on the evaluation benchmark.
    """
    variants = ["standard", "conservative_auditor", "concise_direct"]
    candidates: List[AgentDef] = []
    for var in variants:
        cand = generate_agent_definition(
            reqs=reqs,
            corpus=corpus,
            llm=llm,
            agent_name=f"{agent_name or 'agent'}_{var}",
            style_variant=var,
        )
        # Each candidate is a prompt style plus a matching retrieval policy, so they really behave differently:
        # the auditor refuses more readily, the concise variant reads fewer chunks.
        if var == "conservative_auditor":
            cand.retrieval.min_retrieval_score = round(min(0.30, cand.retrieval.min_retrieval_score + 0.04), 3)
        elif var == "concise_direct":
            cand.retrieval.top_k = max(2, cand.retrieval.top_k - 1)
        candidates.append(cand)
    return candidates
