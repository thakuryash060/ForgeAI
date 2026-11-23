"""Pydantic schemas defining the strict contracts between all ForgeAI pipeline stages."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Phase 1: Document Ingestion & Profiling Schemas
# ---------------------------------------------------------------------------

class DocumentChunk(BaseModel):
    """A single structure-aware chunk from an ingested document."""
    chunk_id: str = Field(..., description="Unique identifier, e.g. 'leave_policy.pdf#chunk_0'")
    doc_name: str = Field(..., description="Filename of the source document")
    doc_type: Literal["pdf", "csv", "txt", "md"] = Field(..., description="Format of the source document")
    section_heading: str = Field(default="General", description="Detected section or table header")
    text: str = Field(..., description="Raw text content of the chunk")
    char_count: int = Field(..., description="Character length of the chunk")
    row_index: Optional[int] = Field(default=None, description="Row index if sourced from a CSV table")


class SingleDocProfile(BaseModel):
    """Summary profile for a single document in the folder."""
    doc_name: str
    doc_type: Literal["pdf", "csv", "txt", "md"]
    title: str
    summary: str
    top_topics: List[str] = Field(default_factory=list)
    headings: List[str] = Field(default_factory=list)
    csv_columns: List[str] = Field(default_factory=list)
    chunk_count: int
    total_chars: int
    is_table_heavy: bool = False


class CorpusProfile(BaseModel):
    """Aggregated profile of the entire document folder."""
    folder_path: str
    folder_hash: str
    total_docs: int
    total_chunks: int
    total_chars: int
    avg_doc_chars: float
    has_csv_tables: bool
    table_heavy_ratio: float
    all_topics: List[str] = Field(default_factory=list)
    documents: List[SingleDocProfile] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 2 & 3: Intake Interviewer & Groundability Guard Schemas
# ---------------------------------------------------------------------------

class ClarifyingQuestion(BaseModel):
    """A single clarifying question proposed by the intake interviewer."""
    id: str = Field(..., description="Question ID, e.g. Q1")
    question: str = Field(..., description="The clarifying question to ask the requester")
    rationale: str = Field(..., description="Why this answer changes the generated agent")
    default_answer: str = Field(..., description="Sensible default answer when running in --auto mode")
    impact_rank: int = Field(default=1, ge=1, le=5, description="1 = highest impact on agent design")


class QuestionList(BaseModel):
    """At most 5 clarifying questions proposed during intake."""
    questions: List[ClarifyingQuestion] = Field(default_factory=list)

    @field_validator("questions")
    @classmethod
    def enforce_max_five(cls, v: List[ClarifyingQuestion]) -> List[ClarifyingQuestion]:
        return v[:5]


class CapabilityClaim(BaseModel):
    """An atomic capability or topic requested by the brief, audited against the corpus."""
    claim_id: str
    claim_text: str = Field(..., description="Atomic capability claim from brief, e.g. 'Answer annual leave entitlement questions'")
    status: Literal["supported", "partial", "unsupported"]
    max_retrieval_score: float = Field(..., description="Top hybrid retrieval score for this claim against corpus")
    supporting_sources: List[str] = Field(default_factory=list, description="Document names supporting this claim")
    evidence_snippet: str = Field(default="", description="Short snippet or reason for support/gap")
    rationale: str = Field(..., description="Why the claim is marked supported, partial, or unsupported")


class GroundabilityReport(BaseModel):
    """Complete groundability audit produced before agent generation."""
    claims: List[CapabilityClaim] = Field(default_factory=list)
    supported_count: int = 0
    partial_count: int = 0
    unsupported_count: int = 0
    unsupported_ratio: float = 0.0
    flagged_gaps: List[str] = Field(default_factory=list)
    should_halt: bool = Field(default=False, description="True if the brief is overwhelmingly unsupported by documents")
    halt_reason: Optional[str] = None


class ToolNeedSpec(BaseModel):
    """A cited requirement for attaching a specific tool from the registry."""
    tool_name: Literal["csv_lookup", "calculator", "http_api", "current_date"]
    needed: bool
    justification: str = Field(..., description="Explicit citation to brief or corpus justifying why this tool is needed")


class Requirements(BaseModel):
    """Structured requirements document produced by Intake + Groundability Guard."""
    brief: str
    scope: str = Field(..., description="Clear boundary of what the assistant does and covers")
    audience: str = Field(..., description="Target end-users of the generated agent")
    tone: str = Field(..., description="Communication style and persona tone")
    must_answer_topics: List[str] = Field(default_factory=list, description="Supported topics the agent MUST answer from docs")
    must_refuse_topics: List[str] = Field(default_factory=list, description="Out-of-scope or ungroundable topics the agent MUST refuse")
    flagged_gaps: List[str] = Field(default_factory=list, description="Brief requests that the documents cannot support")
    clarifications_qa: List[Dict[str, str]] = Field(default_factory=list, description="Questions asked and answers recorded")
    needs_tools: List[ToolNeedSpec] = Field(default_factory=list)
    groundability: Optional[GroundabilityReport] = None


# ---------------------------------------------------------------------------
# Phase 4 & 5: Declarative Agent Definition & Output Contract Schemas
# ---------------------------------------------------------------------------

class PromptSlots(BaseModel):
    """Slotted system prompt structure so the Optimizer can patch individual slots surgically."""
    role: str = Field(..., description="Agent identity and primary mission")
    scope: str = Field(..., description="Permitted topics and domain boundaries")
    tone: str = Field(..., description="Tone and response formatting style")
    refusal_rules: str = Field(..., description="Strict conditions under which the agent must refuse to answer")
    citation_rules: str = Field(..., description="How the agent must ground claims and cite source document names")
    tool_rules: str = Field(..., description="When and how to invoke attached tools (or 'No external tools attached.')")

    def compile_prompt(self) -> str:
        """Assemble the full system prompt from slots."""
        return (
            f"### ROLE & IDENTITY\n{self.role}\n\n"
            f"### SCOPE & COVERAGE\n{self.scope}\n\n"
            f"### TONE & STYLE\n{self.tone}\n\n"
            f"### STRICT REFUSAL POLICY\n{self.refusal_rules}\n\n"
            f"### GROUNDING & CITATION RULES\n{self.citation_rules}\n\n"
            f"### TOOL USAGE RULES\n{self.tool_rules}\n"
        )


class RetrievalConfig(BaseModel):
    """Chunking and hybrid retrieval parameters for the generated agent."""
    chunk_size: int = Field(default=600, ge=150, le=2500)
    overlap: int = Field(default=100, ge=0, le=600)
    top_k: int = Field(default=4, ge=1, le=12)
    hybrid_alpha: float = Field(default=0.55, ge=0.0, le=1.0, description="Weight on vector/TF-IDF vs BM25 keyword (0=BM25, 1=Vector)")
    rerank: bool = Field(default=True, description="Whether to apply keyword+entity overlap reranking on top-k")
    min_retrieval_score: float = Field(default=0.14, ge=0.0, le=1.0, description="Deterministic refusal threshold on retrieval score")
    enable_query_rewrite: bool = Field(default=False, description="Expand acronym/part-number queries before retrieval")


class OutputContractSpec(BaseModel):
    """Schema specification for the generated agent's runtime response."""
    require_citations: bool = True
    require_confidence: bool = True
    require_refused_flag: bool = True
    max_answer_words: int = 180
    schema_fields: List[str] = Field(
        default_factory=lambda: ["answer", "sources", "refused", "confidence", "tool_calls"]
    )


class AgentDef(BaseModel):
    """Complete declarative agent definition produced by the factory and loaded by the generic runner."""
    agent_name: str
    version: int = 1
    docs_folder: str
    prompt_slots: PromptSlots
    system_prompt: str = Field(..., description="Compiled system prompt from prompt_slots")
    retrieval: RetrievalConfig
    tools: List[Literal["csv_lookup", "calculator", "http_api", "current_date"]] = Field(default_factory=list)
    output_contract: OutputContractSpec = Field(default_factory=OutputContractSpec)
    refusal_policy: str = Field(..., description="Summary of deterministic + LLM refusal policy")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)

    def sync_system_prompt(self) -> None:
        """Keep compiled system_prompt synchronized with prompt_slots."""
        self.system_prompt = self.prompt_slots.compile_prompt()


class ToolCallRecord(BaseModel):
    """Record of a tool invocation during agent execution."""
    tool_name: str
    arguments: Dict[str, Any]
    result: str
    success: bool = True


class AgentOutputContract(BaseModel):
    """Runtime response contract enforced on every generated agent turn."""
    answer: str = Field(..., description="Direct, grounded answer to the user's question or polite refusal message")
    sources: List[str] = Field(default_factory=list, description="Exact document filenames cited (empty if refused)")
    refused: bool = Field(default=False, description="True if the question is out-of-scope or unsupported by retrieved docs")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="Confidence score in [0.0, 1.0]")
    tool_calls: List[ToolCallRecord] = Field(default_factory=list, description="Any tool calls executed to answer")
    retrieved_chunks: List[str] = Field(default_factory=list, description="Chunk IDs retrieved at runtime")
    top_retrieval_score: float = Field(default=0.0, description="Highest retrieval score among retrieved chunks")


# ---------------------------------------------------------------------------
# Phase 6: Eval Generator Schemas
# ---------------------------------------------------------------------------

class EvalCase(BaseModel):
    """A single auto-generated test case with provenance and expected grounding."""
    id: str = Field(..., description="Unique case ID, e.g. 'case_01'")
    type: Literal["answerable", "refuse", "edge"]
    split: Literal["train", "holdout"] = Field(default="train", description="Train cases drive optimizer; holdout checks overfitting")
    question: str
    expected_sources: List[str] = Field(default_factory=list, description="Document filenames required to answer")
    expected_facts: List[str] = Field(default_factory=list, description="Literal/key facts that must appear in a correct answer")
    should_refuse: bool = Field(default=False, description="True if the agent must refuse this question")
    provenance: str = Field(..., description="Source chunk ID(s) or must_refuse topic from which this case was generated")
    edge_category: Optional[str] = Field(default=None, description="e.g. 'cross_document', 'ambiguous', 'adversarial_false_premise', 'tool_required'")


class EvalSet(BaseModel):
    """Complete frozen evaluation benchmark for a run."""
    cases: List[EvalCase]


# ---------------------------------------------------------------------------
# Phase 7: Hybrid Judge Schemas
# ---------------------------------------------------------------------------

class JudgeResult(BaseModel):
    """Layered deterministic + LLM evaluation result for a single EvalCase."""
    case_id: str
    case_type: Literal["answerable", "refuse", "edge"]
    split: Literal["train", "holdout"] = "train"
    question: str
    agent_output: AgentOutputContract
    # Sub-checks
    refusal_correct: bool = Field(..., description="Did the agent refuse iff should_refuse is True?")
    source_grounded: bool = Field(..., description="Were expected source documents retrieved and cited?")
    expected_source_in_top_k: bool = Field(..., description="Did retrieval actually fetch the expected source doc?")
    fact_coverage_score: float = Field(..., ge=0.0, le=1.0, description="Fraction of expected_facts matched (deterministic + paraphrase)")
    faithfulness_pass: bool = Field(..., description="Are all claims in the answer supported by retrieved chunks (no hallucination)?")
    contract_valid: bool = Field(default=True, description="Did output obey the output contract?")
    # Overall verdict
    passed: bool = Field(..., description="True only if refusal, grounding, facts, and faithfulness pass")
    overall_score: float = Field(..., ge=0.0, le=1.0)
    rationale: str = Field(..., description="Detailed breakdown of deterministic and LLM checks")


# ---------------------------------------------------------------------------
# Phase 8: Critic-Optimizer Loop Schemas
# ---------------------------------------------------------------------------

FailureCategory = Literal["retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal"]


class FailureDiagnosis(BaseModel):
    """Critic diagnosis for a single failed EvalCase."""
    case_id: str
    category: FailureCategory
    signal: str = Field(..., description="Recorded signal explaining why this failure belongs to this category")
    remediation_hint: str = Field(..., description="Specific parameter or prompt slot to adjust")


class Patch(BaseModel):
    """A typed, reversible mutation applied to a single field/slot of AgentDef."""
    iteration: int
    dominant_category: FailureCategory
    target_field: str = Field(
        ...,
        description=(
            "Dot-path in AgentDef, e.g. 'retrieval.top_k', 'retrieval.chunk_size', "
            "'retrieval.hybrid_alpha', 'retrieval.min_retrieval_score', "
            "'prompt_slots.refusal_rules', 'prompt_slots.citation_rules', 'prompt_slots.scope', "
            "'prompt_slots.tool_rules', 'temperature'"
        ),
    )
    old_value: Any
    new_value: Any
    rationale: str
    addresses_case_ids: List[str] = Field(default_factory=list)


class IterationRecord(BaseModel):
    """Complete log of one Critic-Optimizer iteration."""
    iteration: int
    agent_version: int
    overall_pass_rate: float
    train_pass_rate: float
    holdout_pass_rate: float
    avg_score: float
    by_type_pass_rate: Dict[str, float] = Field(default_factory=dict)
    failure_counts: Dict[str, int] = Field(default_factory=dict)
    failures: List[FailureDiagnosis] = Field(default_factory=list)
    applied_patch: Optional[Patch] = None
    score_before: Optional[float] = None
    score_after: Optional[float] = None
    reverted: bool = False
    revert_reason: Optional[str] = None
    newly_broken_case_ids: List[str] = Field(default_factory=list)
    fixed_case_ids: List[str] = Field(default_factory=list)
    judge_results: List[JudgeResult] = Field(default_factory=list)
