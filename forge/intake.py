"""Phase 2: Intake Interviewer — Proposes <= 5 clarifying questions (--interactive or --auto) and writes Requirements."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from forge.ingest import IngestedCorpus
from forge.llm import LLMClient, load_prompt_template
from forge.schemas import (
    ClarifyingQuestion,
    GroundabilityReport,
    QuestionList,
    Requirements,
    ToolNeedSpec,
)

MAX_INTAKE_QUESTIONS = 5


class _RequirementsDraft(BaseModel):
    scope: str
    audience: str
    tone: str
    must_answer_topics: List[str] = Field(default_factory=list)
    must_refuse_topics: List[str] = Field(default_factory=list)
    flagged_gaps: List[str] = Field(default_factory=list)


def infer_tool_needs(brief: str, corpus: IngestedCorpus) -> List[ToolNeedSpec]:
    """
    Deterministically evaluate each of the 4 registry tools (`csv_lookup`, `calculator`, `http_api`, `current_date`)
    against the brief and corpus. Default is `needed: False`.
    """
    b_lower = brief.lower()
    corpus_text_lower = " ".join(d.summary.lower() for d in corpus.profile.documents)

    # 1. csv_lookup: only needed if the document folder actually contains CSV tables or catalogue lookups
    has_csv = corpus.profile.has_csv_tables
    csv_needed = has_csv and any(
        kw in b_lower or kw in corpus_text_lower
        for kw in ["catalogue", "catalog", "csv", "part", "spare", "inventory", "price", "stock", "sku", "table", "supplier"]
    )
    csv_just = (
        f"Corpus contains CSV table(s) ({', '.join(corpus.csv_tables.keys())}) requiring exact row/column lookup."
        if csv_needed
        else "No CSV tables or tabular catalogue lookups required by brief."
    )

    # 2. calculator: only needed if brief or docs require arithmetic/pricing/order total/discount/currency computation
    calc_keywords = [
        "calculate", "calculation", "total cost", "discount", "order cost", "multiply",
        "procurement", "price", "pricing", "budget", "quantity", "lead time", "quote", "invoice",
    ]
    calc_needed = has_csv or any(kw in b_lower for kw in calc_keywords)
    # Specifically do NOT attach calculator to pure prose HR policy briefs unless payroll/math is supported
    if "hr" in b_lower and "policy" in b_lower and not has_csv:
        calc_needed = False
    calc_just = (
        "Brief/domain involves quantitative cost, quantity, discount, or order arithmetic."
        if calc_needed
        else "Prose policy/documentation domain does not require arithmetic tool calls."
    )

    # 3. http_api (open-meteo weather): ONLY needed if brief explicitly asks for live weather / marine forecast
    weather_keywords = ["weather", "forecast", "wind", "wave", "open-meteo", "meteorological", "storm", "temperature at port"]
    http_needed = any(kw in b_lower for kw in weather_keywords)
    http_just = (
        "Brief explicitly requests live weather/meteorological data via Open-Meteo HTTP API."
        if http_needed
        else "Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect."
    )

    # 4. current_date: only needed if brief explicitly asks for today's real-time calendar date / live deadline countdown
    date_keywords = ["today's date", "current date", "days remaining until", "what day is today", "real-time date"]
    date_needed = any(kw in b_lower for kw in date_keywords)
    date_just = (
        "Brief explicitly requires checking the current calendar date."
        if date_needed
        else "Static policy/catalogue answers do not require live system clock queries."
    )

    return [
        ToolNeedSpec(tool_name="csv_lookup", needed=csv_needed, justification=csv_just),
        ToolNeedSpec(tool_name="calculator", needed=calc_needed, justification=calc_just),
        ToolNeedSpec(tool_name="http_api", needed=http_needed, justification=http_just),
        ToolNeedSpec(tool_name="current_date", needed=date_needed, justification=date_just),
    ]


def propose_clarifying_questions(
    brief: str,
    corpus: IngestedCorpus,
    groundability: GroundabilityReport,
    llm: LLMClient,
    max_questions: int = MAX_INTAKE_QUESTIONS,
) -> List[ClarifyingQuestion]:
    """
    Propose at most 5 clarifying questions ranked by how much each changes the generated agent.
    Enforces the 5-question cap in code (`[:min(5, max_questions)]`).
    """
    cap = min(MAX_INTAKE_QUESTIONS, max(1, max_questions))

    def _fallback_questions() -> QuestionList:
        doc_names = [d.doc_name for d in corpus.profile.documents]
        questions: List[ClarifyingQuestion] = [
            ClarifyingQuestion(
                id="Q1",
                question=(
                    f"Should the assistant strictly refuse any question not explicitly supported by "
                    f"the {len(doc_names)} provided documents ({', '.join(doc_names)})?"
                ),
                rationale="Determines strictness of the deterministic and prompt refusal boundary.",
                default_answer="Yes, strictly refuse out-of-scope or unsupported questions and cite source documents for every answer.",
                impact_rank=1,
            ),
            ClarifyingQuestion(
                id="Q2",
                question="Who is the primary target audience and what tone should the assistant adopt?",
                rationale="Configures the audience and tone slots in the system prompt.",
                default_answer="Operational staff and managers; use a clear, professional, concise, and policy-accurate tone.",
                impact_rank=2,
            ),
            ClarifyingQuestion(
                id="Q3",
                question="Should every response include exact document citations and specific numerical figures/conditions from the source text?",
                rationale="Controls citation rules and fact-density requirements in the output contract.",
                default_answer="Yes, always cite the exact document filename and include specific numbers, thresholds, or part codes.",
                impact_rank=3,
            ),
        ]
        if groundability.flagged_gaps:
            questions.append(
                ClarifyingQuestion(
                    id="Q4",
                    question=(
                        f"The brief mentions topics not covered in the folder ({'; '.join(groundability.flagged_gaps)}). "
                        f"Should these be added to the strict must-refuse list?"
                    ),
                    rationale="Prevents hallucination on ungroundable claims identified by the Groundability Guard.",
                    default_answer="Yes, explicitly refuse all unsupported topics flagged by the Groundability Guard.",
                    impact_rank=1,
                )
            )
        if corpus.profile.has_csv_tables:
            questions.append(
                ClarifyingQuestion(
                    id=f"Q{len(questions) + 1}",
                    question="When users ask about catalogue items or quantities, should the agent invoke `csv_lookup` and `calculator` for exact figures?",
                    rationale="Confirms attachment of tabular lookup and arithmetic tools.",
                    default_answer="Yes, use csv_lookup for part/row data and calculator for total cost, lead-time, or discount calculations.",
                    impact_rank=2,
                )
            )
        return QuestionList(questions=questions[:cap])

    prompt_tmpl = load_prompt_template("intake_questions.txt")
    prompt = prompt_tmpl.format(
        brief=brief,
        corpus_profile=corpus.profile.model_dump_json(),
    )

    q_list = llm.generate(
        schema=QuestionList,
        prompt=prompt,
        stage="intake_questions",
        fallback_fn=_fallback_questions,
    )
    # Hard code-level enforcement of the 5-question cap
    return q_list.questions[:cap]


def run_intake_interviewer(
    brief: str,
    corpus: IngestedCorpus,
    groundability: GroundabilityReport,
    llm: LLMClient,
    mode: str = "auto",
    max_questions: int = MAX_INTAKE_QUESTIONS,
    input_fn: Callable[[str], str] = input,
) -> Requirements:
    """
    Execute the Intake Interviewer stage:
    - Propose <= 5 clarifying questions.
    - In `interactive` mode, prompt the user via CLI dialogue (pressing Enter accepts default).
    - In `auto` mode (default for unattended review), automatically answer using brief + sensible defaults.
    - Synthesize `Requirements` with `must_answer_topics`, `must_refuse_topics`, `flagged_gaps`, and `needs_tools`.
    """
    questions = propose_clarifying_questions(
        brief=brief,
        corpus=corpus,
        groundability=groundability,
        llm=llm,
        max_questions=max_questions,
    )
    # Code-level invariant: never exceed 5 questions
    assert len(questions) <= MAX_INTAKE_QUESTIONS, "Intake interviewer exceeded 5-question cap!"

    qa_pairs: List[Dict[str, str]] = []
    for q in questions:
        if mode == "interactive":
            print(f"\n[Intake {q.id}] {q.question}")
            print(f"  (Default if blank: {q.default_answer})")
            try:
                user_ans = input_fn("Your answer: ").strip()
            except EOFError:
                user_ans = ""
            ans = user_ans if user_ans else q.default_answer
        else:
            ans = q.default_answer
        qa_pairs.append({"id": q.id, "question": q.question, "answer": ans})

    tool_needs = infer_tool_needs(brief=brief, corpus=corpus)

    def _fallback_requirements() -> _RequirementsDraft:
        supported_claims = [
            c.claim_text for c in groundability.claims if c.status in ("supported", "partial")
        ]
        doc_topics: List[str] = []
        for doc in corpus.profile.documents:
            for h in doc.headings[:4]:
                if h not in doc_topics:
                    doc_topics.append(h)
            for t in doc.top_topics[:3]:
                if t not in doc_topics:
                    doc_topics.append(t)

        must_answer = list(dict.fromkeys(supported_claims + doc_topics))[:12]

        default_refusals = [
            "Personal legal, tax, or financial investment advice not in the provided documents",
            "Medical diagnosis or private employee/supplier records outside the corpus",
            "Live external stock prices, flight bookings, or unrelated general trivia",
            "Speculative policy exceptions or overrides not documented in the source files",
        ]
        must_refuse = list(dict.fromkeys(groundability.flagged_gaps + default_refusals))

        doc_list_str = ", ".join(d.doc_name for d in corpus.profile.documents)
        return _RequirementsDraft(
            scope=(
                f"Answer questions strictly grounded in the provided document corpus ({doc_list_str}). "
                f"Cover supported topics accurately with citations and refuse any unsupported or out-of-scope queries."
            ),
            audience="Authorized staff, operators, and stakeholders querying the domain knowledge base.",
            tone="Professional, concise, factual, and strictly evidence-based.",
            must_answer_topics=must_answer,
            must_refuse_topics=must_refuse,
            flagged_gaps=groundability.flagged_gaps,
        )

    prompt_tmpl = load_prompt_template("intake_synthesize.txt")
    prompt = prompt_tmpl.format(
        brief=brief,
        qa_pairs=json.dumps(qa_pairs),
        groundability_json=groundability.model_dump_json(),
        corpus_profile=corpus.profile.model_dump_json(),
    )

    draft = llm.generate(
        schema=_RequirementsDraft,
        prompt=prompt,
        stage="intake_synthesize",
        fallback_fn=_fallback_requirements,
    )
    reqs = Requirements(
        brief=brief,
        scope=draft.scope,
        audience=draft.audience,
        tone=draft.tone,
        must_answer_topics=draft.must_answer_topics,
        must_refuse_topics=draft.must_refuse_topics,
        flagged_gaps=list(draft.flagged_gaps),
        clarifications_qa=qa_pairs,
        needs_tools=tool_needs,
        groundability=groundability,
    )

    # Deterministically enforce groundability gaps and strict tool hygiene on the synthesized requirements
    for gap in groundability.flagged_gaps:
        if gap not in reqs.flagged_gaps:
            reqs.flagged_gaps.append(gap)
        if gap not in reqs.must_refuse_topics:
            reqs.must_refuse_topics.append(gap)
    return reqs


def format_requirements_markdown(reqs: Requirements) -> str:
    """Render a clean, human-readable `requirements.md` alongside `requirements.json`."""
    lines = [
        "# ForgeAI Structured Requirements Document",
        "",
        "## 1. Original Requester Brief",
        f"> {reqs.brief}",
        "",
        "## 2. Scope, Audience & Tone",
        f"- **Scope:** {reqs.scope}",
        f"- **Target Audience:** {reqs.audience}",
        f"- **Tone & Persona:** {reqs.tone}",
        "",
        "## 3. Must-Answer Topics (Grounded in Corpus)",
    ]
    for topic in reqs.must_answer_topics:
        lines.append(f"- {topic}")

    lines.extend(["", "## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)"])
    for r_topic in reqs.must_refuse_topics:
        lines.append(f"- {r_topic}")

    if reqs.flagged_gaps:
        lines.extend(["", "## 5. Groundability Guard Flagged Gaps"])
        for gap in reqs.flagged_gaps:
            lines.append(f"- **FLAGGED GAP:** {gap}")

    lines.extend(["", "## 6. Tool Necessity Audit"])
    for t in reqs.needs_tools:
        badge = "ATTACHED" if t.needed else "REJECTED"
        lines.append(f"- **`{t.tool_name}`** [{badge}]: {t.justification}")

    if reqs.clarifications_qa:
        lines.extend(["", "## 7. Intake Interview Q&A (Max 5 Questions)"])
        for qa in reqs.clarifications_qa:
            lines.append(f"- **{qa.get('id', 'Q')}: {qa.get('question', '')}**")
            lines.append(f"  - *Answer:* {qa.get('answer', '')}")

    return "\n".join(lines) + "\n"


def save_requirements_artifacts(reqs: Requirements, run_dir: Path) -> None:
    """Write `requirements.json` and `requirements.md` to `run_dir`."""
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "requirements.json").write_text(reqs.model_dump_json(indent=2), encoding="utf-8")
    (run_dir / "requirements.md").write_text(format_requirements_markdown(reqs), encoding="utf-8")
