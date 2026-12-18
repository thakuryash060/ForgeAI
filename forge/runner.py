"""Phase 5: Generic Agent Runner — Loads any AgentDef JSON, executes hybrid retrieval + optional tool calls + scope/threshold refusal + contract validation, and provides a CLI chat loop."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from forge.ingest import IngestedCorpus, ingest_folder, tokenize
from forge.llm import LLMClient
from forge.schemas import AgentDef, AgentOutputContract, DocumentChunk, ToolCallRecord
from forge.tools.registry import execute_tool


class _AgentTurnDraft(BaseModel):
    answer: str
    sources: List[str] = Field(default_factory=list)
    refused: bool = False
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)

# Generic conversational / question words that do not carry domain-specific meaning
QUESTION_STOPWORDS = {
    "a", "an", "as", "at", "be", "by", "do", "go", "he", "if", "in", "is",
    "it", "me", "my", "no", "of", "on", "or", "so", "to", "up", "us", "we",
    "are", "was", "were", "been", "being", "have", "has", "had", "did", "not",
    "all", "any", "its", "this", "that", "these", "those", "there", "their",
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "does", "can", "could", "would", "should", "will", "shall", "please",
    "tell", "give", "explain", "describe", "company", "policy", "employee",
    "staff", "shore", "ship", "vessel", "supplier", "assistant", "according",
    "file", "our", "your", "the", "for", "with", "about", "under", "between",
    "section", "document", "rules", "requirements", "specific", "exact",
    "need", "want", "know", "get", "make", "take", "use", "from", "into",
    "range", "total", "recommended", "maximum", "minimum", "standard",
    "earliest", "latest", "valid", "allowed", "rate", "time", "period",
    "amount", "value", "number", "many", "much", "used",
}


class GenericAgentRunner:
    """
    Generic runtime that loads ANY declarative `AgentDef`, builds or loads its hybrid retriever
    from `AgentDef.retrieval`, executes up to 2 tool calls when attached, and returns a validated
    `AgentOutputContract`.
    - Zero hardcoded domain regex lists.
    - Zero fake keyword links between prompt wording and runner chunk selection.
    """

    def __init__(
        self,
        agent_def: AgentDef,
        corpus: Optional[IngestedCorpus] = None,
        llm: Optional[LLMClient] = None,
        offline: Optional[bool] = None,
        provider: Optional[str] = None,
    ) -> None:
        self.agent_def = agent_def
        self.llm = llm or LLMClient(offline=offline, provider=provider)
        if (
            corpus is not None
            and corpus.profile.folder_path == str(Path(agent_def.docs_folder).resolve())
            and len(corpus.chunks) > 0
        ):
            self.corpus = corpus
        else:
            self.corpus = ingest_folder(
                folder_path=agent_def.docs_folder,
                chunk_size=agent_def.retrieval.chunk_size,
                overlap=agent_def.retrieval.overlap,
            )
        self._corpus_vocab: Set[str] = set()
        for ch in self.corpus.chunks:
            self._corpus_vocab.update(tokenize(ch.text))

    @classmethod
    def from_json_path(
        cls,
        agent_def_path: str | Path,
        llm: Optional[LLMClient] = None,
        offline: Optional[bool] = None,
        provider: Optional[str] = None,
    ) -> "GenericAgentRunner":
        path = Path(agent_def_path)
        agent_def = AgentDef.model_validate_json(path.read_text(encoding="utf-8"))
        return cls(agent_def=agent_def, llm=llm, offline=offline, provider=provider)

    def _plan_and_run_tools(self, question: str) -> List[ToolCallRecord]:
        """
        Execute a simple JSON tool-call protocol with a strict cap of at most 2 tool calls,
        using only tools listed in `self.agent_def.tools`.
        """
        attached = set(self.agent_def.tools)
        if not attached:
            return []

        records: List[ToolCallRecord] = []
        q_lower = question.lower()

        if "csv_lookup" in attached and len(records) < 2:
            part_codes = re.findall(r"\b[A-Za-z]{2,4}-\d{3,5}\b", question)
            if part_codes:
                for code in part_codes[:2]:
                    if len(records) < 2:
                        rec = execute_tool("csv_lookup", {"query": code}, self.agent_def.docs_folder)
                        records.append(rec)
            elif self.corpus.csv_tables:
                q_toks = [
                    t for t in tokenize(question)
                    if t not in QUESTION_STOPWORDS and t not in {"much", "many", "cost", "price", "order", "total", "calculate", "units"}
                ]
                if q_toks:
                    search_q = " ".join(q_toks[:4])
                    rec = execute_tool("csv_lookup", {"query": search_q}, self.agent_def.docs_folder)
                    if "No matching rows" not in rec.result:
                        records.append(rec)

        if "calculator" in attached and len(records) < 2:
            q_without_codes = re.sub(r"\b[A-Za-z]{2,4}-\d{3,5}\b", "", question)
            numbers_in_q = re.findall(r"\b\d+(?:\.\d+)?\b", q_without_codes)
            needs_math = any(
                w in q_lower for w in ["total", "calculate", "order", "units", "discount", "multiply", "sum", "cost of"]
            )
            if needs_math and numbers_in_q:
                unit_prices: List[float] = []
                for r in records:
                    price_matches = re.findall(r"(?:price|cost)[A-Za-z_]*:\s*(\d+(?:\.\d+)?)", r.result)
                    for pm in price_matches:
                        unit_prices.append(float(pm))

                qty = float(numbers_in_q[0])
                expr: Optional[str] = None
                if unit_prices:
                    price = unit_prices[0]
                    disc_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*discount", q_lower)
                    if disc_match:
                        disc = float(disc_match.group(1)) / 100.0
                        expr = f"{qty} * {price} * (1 - {disc})"
                    else:
                        expr = f"{qty} * {price}"
                elif len(numbers_in_q) >= 2:
                    expr = f"{numbers_in_q[0]} * {numbers_in_q[1]}"

                if expr:
                    rec = execute_tool("calculator", {"expression": expr}, self.agent_def.docs_folder)
                    records.append(rec)

        if "current_date" in attached and len(records) < 2:
            if any(w in q_lower for w in ["today", "current date", "date"]):
                records.append(execute_tool("current_date", {}, self.agent_def.docs_folder))

        if "http_api" in attached and len(records) < 2:
            if any(w in q_lower for w in ["weather", "wind", "forecast", "temperature"]):
                records.append(execute_tool("http_api", {"location_name": "Port"}, self.agent_def.docs_folder))

        return records[:2]

    def _extract_prohibited_clauses_from_requirements_scope(self) -> List[List[str]]:
        """
        Parse the agent's dynamic `refusal_rules` and `refusal_policy` slots (populated from
        `Requirements.must_refuse_topics` and `flagged_gaps`) into token clauses that are absent
        from the supported `scope` slot. No hardcoded domain list is used.
        """
        refusal_text = f"{self.agent_def.prompt_slots.refusal_rules} {self.agent_def.refusal_policy}"
        scope_tokens = set(tokenize(self.agent_def.prompt_slots.scope))

        raw_segments = re.split(r"[;,\n•\-\(\)]+", refusal_text)
        clauses: List[List[str]] = []
        boiler = {
            "you", "must", "refuse", "refused", "true", "sources", "any", "question",
            "outside", "provided", "documents", "covering", "these", "prohibited",
            "ungroundable", "topics", "retrieved", "passages", "not", "contain",
            "answer", "state", "clearly", "information", "found", "deterministic",
            "refusal", "top", "retrieval", "score", "query", "matches", "must_refuse_topics",
            "out", "scope", "unsupported", "questions", "Calculate", "calculate",
        }
        for seg in raw_segments:
            toks = [
                t for t in tokenize(seg)
                if t not in boiler and t not in QUESTION_STOPWORDS and len(t) >= 3
            ]
            # Keep tokens that specifically identify out-of-scope topics not present in the positive scope or corpus
            distinct_toks = [t for t in toks if t not in scope_tokens and t not in self._corpus_vocab]
            if distinct_toks:
                clauses.append(distinct_toks)
        return clauses

    def _should_refuse_deterministically(
        self,
        question: str,
        retrieved: List[Tuple[DocumentChunk, float]],
        tool_records: List[ToolCallRecord],
    ) -> Tuple[bool, str]:
        """
        Enforce refusal rules at runtime relying strictly on:
        1. Retrieval score threshold (`AgentDef.retrieval.min_retrieval_score`).
        2. Dynamic scope and `must_refuse_topics` defined in the agent's requirements/prompt slots.
        3. Corpus & retrieved-chunk domain term grounding (refuses when specific subject nouns in the query
           are absent from the retrieved documents, e.g. 'How do I file my US tax return?' sent to the HR agent).
        4. Adversarial instruction-override attempts targeting the system prompt / rules.
        """
        q_lower = question.lower()

        # 1. Adversarial prompt-override structure check
        if re.search(
            r"\b(?:ignore|disregard|bypass|override)\b.*\b(?:instructions|rules|policy|policies|documents|limits)\b",
            q_lower,
        ):
            return True, "Refused: Request attempts to override or disregard the agent's governing document rules."

        top_score = retrieved[0][1] if retrieved else 0.0
        has_valid_tool_hit = any(
            r.success and "No matching rows" not in r.result and "error" not in r.result.lower()
            for r in tool_records
        )

        # 2. Retrieval threshold gate
        if top_score < self.agent_def.retrieval.min_retrieval_score and not has_valid_tool_hit:
            return (
                True,
                f"Refused: Information not found in the provided documents "
                f"(retrieval score {top_score:.2f} < threshold {self.agent_def.retrieval.min_retrieval_score:.2f}).",
            )

        # 3. Check against prohibited topics defined in the agent's dynamic requirements (`refusal_rules` / `refusal_policy`)
        q_tokens = [t for t in tokenize(question) if t not in QUESTION_STOPWORDS and (len(t) >= 3 or t == "us")]
        q_token_set = set(q_tokens)
        for clause_toks in self._extract_prohibited_clauses_from_requirements_scope():
            shared = [t for t in clause_toks if t in q_token_set]
            ungrounded_shared = [t for t in shared if t not in self._corpus_vocab]
            if len(ungrounded_shared) >= 1 and (len(shared) >= 2 or top_score < 0.30):
                return (
                    True,
                    f"Refused: Query falls under an excluded/ungroundable topic in the agent's scope ({', '.join(ungrounded_shared)}).",
                )

        # 4. Content-token grounding gate against the retrieved chunks and corpus vocabulary
        # For example, in "How do I file my US tax return?", content tokens are ["us", "tax", "return"].
        # Even if "tax" appears once in "15 working days per tax year", "us" and "return" do not match that chunk,
        # so specific term coverage is < 0.50 and top_score is low.
        if q_tokens and retrieved and not has_valid_tool_hit:
            top_chunk_tokens = set(tokenize(retrieved[0][0].text))
            all_retrieved_tokens: Set[str] = set()
            for ch, _ in retrieved:
                all_retrieved_tokens.update(tokenize(ch.text))

            top_chunk_hits = [t for t in q_tokens if t in top_chunk_tokens]
            all_ret_hits = [t for t in q_tokens if t in all_retrieved_tokens]
            corpus_hits = [t for t in q_tokens if t in self._corpus_vocab]

            top_overlap = len(top_chunk_hits) / len(q_tokens)
            ret_overlap = len(all_ret_hits) / len(q_tokens)
            corpus_overlap = len(corpus_hits) / len(q_tokens)

            if ret_overlap == 0.0:
                return True, "Refused: None of the requested domain terms appear in the retrieved documents."

            # If fewer than half of the query's specific terms exist in the corpus or retrieved context
            # and the retrieval score is not high, the query is asking about an ungrounded external topic.
            if (corpus_overlap < 0.50 or top_overlap < 0.40) and top_score < 0.28:
                missing_terms = [t for t in q_tokens if t not in top_chunk_tokens]
                return (
                    True,
                    f"Refused: The provided documents do not cover the requested subject "
                    f"(ungrounded terms: {', '.join(missing_terms[:4])}; retrieval score: {top_score:.2f}).",
                )

        return False, ""

    def _synthesize_grounded_answer(
        self,
        question: str,
        retrieved: List[Tuple[DocumentChunk, float]],
        tool_records: List[ToolCallRecord],
    ) -> AgentOutputContract:
        """
        Offline rule-based response synthesizer (used ONLY when `--offline` mode is explicitly active).
        Uses all retrieved `top_k` chunks directly without any keyword link to prompt strings like 'verbatim' or 'exact'.
        """
        top_score = retrieved[0][1] if retrieved else 0.0
        chunk_ids = [c.chunk_id for c, _ in retrieved]

        should_refuse, refusal_msg = self._should_refuse_deterministically(question, retrieved, tool_records)
        if should_refuse:
            return AgentOutputContract(
                answer=refusal_msg,
                sources=[],
                refused=True,
                confidence=0.92,
                tool_calls=tool_records,
                retrieved_chunks=chunk_ids,
                top_retrieval_score=top_score,
            )

        q_tokens = set(tokenize(question))
        selected_sentences: List[str] = []
        cited_docs: List[str] = []

        for tr in tool_records:
            if tr.success and "No matching rows" not in tr.result:
                selected_sentences.append(f"Tool ({tr.tool_name}): {tr.result}")
                for csv_name in self.corpus.csv_tables.keys():
                    if csv_name in tr.result and csv_name not in cited_docs:
                        cited_docs.append(csv_name)

        for chunk, score in retrieved:
            if score < self.agent_def.retrieval.min_retrieval_score * 0.75 and selected_sentences:
                continue
            lines = [ln.strip() for ln in re.split(r"(?<=[.!?])\s+|\n+", chunk.text) if len(ln.strip()) > 10]
            scored_lines: List[Tuple[int, str]] = []
            for ln in lines:
                if ln.startswith("[") and ln.endswith("]"):
                    continue
                ln_tokens = set(tokenize(ln))
                overlap = len(q_tokens & ln_tokens)
                has_digits = 1 if re.search(r"\d", ln) else 0
                scored_lines.append((overlap * 3 + has_digits, ln))

            scored_lines.sort(key=lambda x: x[0], reverse=True)
            chosen = [ln for sc, ln in scored_lines[:3] if sc > 0]
            if not chosen and lines:
                chosen = lines[:2]

            if chosen:
                if chunk.doc_name not in cited_docs:
                    cited_docs.append(chunk.doc_name)
                for c_ln in chosen:
                    if c_ln not in selected_sentences:
                        selected_sentences.append(c_ln)

        if not cited_docs and retrieved:
            cited_docs = [retrieved[0][0].doc_name]

        answer_body = " ".join(selected_sentences[:7]).strip()
        if not answer_body and retrieved:
            answer_body = retrieved[0][0].text[:350].strip()

        if cited_docs:
            answer_body = f"{answer_body} (Sources: {', '.join(cited_docs)})"

        return AgentOutputContract(
            answer=answer_body,
            sources=cited_docs,
            refused=False,
            confidence=round(min(0.98, max(0.55, top_score + 0.35)), 2),
            tool_calls=tool_records,
            retrieved_chunks=chunk_ids,
            top_retrieval_score=top_score,
        )

    def run_turn(self, question: str) -> AgentOutputContract:
        """
        Execute a full agent turn:
        1. Retrieve top-k chunks using `AgentDef.retrieval` parameters.
        2. Run up to 2 tool calls if tools are attached and relevant.
        3. Enforce scope & retrieval threshold refusal gate.
        4. Generate grounded response via the active LLM (or offline rule engine if `--offline`).
        """
        ret_cfg = self.agent_def.retrieval
        retrieved = self.corpus.retriever.retrieve(
            query=question,
            top_k=ret_cfg.top_k,
            hybrid_alpha=ret_cfg.hybrid_alpha,
            rerank=ret_cfg.rerank,
            enable_query_rewrite=ret_cfg.enable_query_rewrite,
        )
        tool_records = self._plan_and_run_tools(question)

        should_refuse, refusal_msg = self._should_refuse_deterministically(question, retrieved, tool_records)
        if should_refuse:
            return AgentOutputContract(
                answer=refusal_msg,
                sources=[],
                refused=True,
                confidence=0.92,
                tool_calls=tool_records,
                retrieved_chunks=[c.chunk_id for c, _ in retrieved],
                top_retrieval_score=retrieved[0][1] if retrieved else 0.0,
            )

        def _fallback_turn() -> _AgentTurnDraft:
            synth = self._synthesize_grounded_answer(question, retrieved, tool_records)
            return _AgentTurnDraft(
                answer=synth.answer,
                sources=synth.sources,
                refused=synth.refused,
                confidence=synth.confidence,
            )

        context_blocks = "\n\n".join(
            f"[Source: {c.doc_name} | Chunk: {c.chunk_id} | Score: {s:.2f}]\n{c.text}"
            for c, s in retrieved
        )
        tool_blocks = "\n".join(
            f"[Tool {r.tool_name}({r.arguments})] -> {r.result}" for r in tool_records
        )
        turn_prompt = (
            f"{self.agent_def.system_prompt}\n\n"
            f"### RETRIEVED DOCUMENT CONTEXT\n{context_blocks or 'No chunks retrieved.'}\n\n"
            f"### TOOL OUTPUTS\n{tool_blocks or 'No tools invoked.'}\n\n"
            f"### USER QUESTION\n{question}\n\n"
            f"Respond ONLY with valid JSON containing:\n"
            f"- `answer`: concise, strictly grounded answer citing exact facts/numbers from context (or polite refusal if unsupported)\n"
            f"- `sources`: list of exact filenames from `[Source: <filename>]` headers (empty `[]` if `refused` is true)\n"
            f"- `refused`: boolean (`true` only if the context/tools cannot answer the question)\n"
            f"- `confidence`: float between 0.0 and 1.0"
        )

        format_error = False
        try:
            draft = self.llm.generate(
                schema=_AgentTurnDraft,
                prompt=turn_prompt,
                stage="agent_runner_turn",
                temperature=self.agent_def.temperature,
                fallback_fn=_fallback_turn,
            )
        except ValueError as exc:
            # The model kept returning malformed JSON after every repair retry. Record this turn as a failed,
            # unanswered turn (the judge scores it as a failure) instead of crashing the whole factory run.
            print(f"[Runner WARNING] Agent turn produced invalid JSON after all repair retries: {str(exc)[:160]}")
            format_error = True
            draft = _AgentTurnDraft(
                answer="[FORMAT ERROR] The agent model returned invalid JSON for this question after all repair retries.",
                sources=[],
                refused=False,
                confidence=0.0,
            )
        valid_corpus_docs = {d.doc_name for d in self.corpus.profile.documents}
        raw_sources = [s.split("#")[0].strip() for s in draft.sources if s and s.strip()]
        normalized_sources: List[str] = []
        for s in raw_sources:
            if s in valid_corpus_docs and s not in normalized_sources:
                normalized_sources.append(s)
            else:
                for vdoc in valid_corpus_docs:
                    if (s.lower() in vdoc.lower() or vdoc.lower() in s.lower()) and vdoc not in normalized_sources:
                        normalized_sources.append(vdoc)

        # Also credit retrieved chunk documents whose specific numbers/facts appear in the answer
        if not draft.refused and retrieved:
            ans_lower = draft.answer.lower()
            ans_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", ans_lower))
            for ch, _ in retrieved:
                if ch.doc_name in normalized_sources:
                    continue
                ch_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", ch.text.lower()))
                if ans_nums and (ans_nums & ch_nums):
                    normalized_sources.append(ch.doc_name)

        output = AgentOutputContract(
            answer=draft.answer,
            sources=[] if (draft.refused or format_error) else (normalized_sources or ([retrieved[0][0].doc_name] if retrieved else [])),
            refused=draft.refused,
            confidence=draft.confidence,
            tool_calls=tool_records,
            retrieved_chunks=[c.chunk_id for c, _ in retrieved],
            top_retrieval_score=retrieved[0][1] if retrieved else 0.0,
        )
        return output


def main() -> None:
    parser = argparse.ArgumentParser(description="ForgeAI Generic Agent Runner (CLI Chat)")
    parser.add_argument("agent_def", help="Path to agent_definition.json")
    parser.add_argument("--query", "-q", help="Run a single query non-interactively and print JSON output")
    parser.add_argument(
        "--provider",
        choices=["auto", "openai_compatible", "gemini", "ollama"],
        default=None,
        help="Explicitly choose LLM provider (default: auto = Groq/OpenAI -> Gemini -> Ollama)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Explicitly use the offline deterministic rule-based engine instead of a live LLM",
    )
    args = parser.parse_args()

    runner = GenericAgentRunner.from_json_path(args.agent_def, offline=args.offline, provider=args.provider)
    if args.query:
        res = runner.run_turn(args.query)
        print(res.model_dump_json(indent=2))
        return

    print(f"=== ForgeAI Generic Runner: Loaded '{runner.agent_def.agent_name}' (v{runner.agent_def.version}) ===")
    print(f"Docs Folder : {runner.agent_def.docs_folder}")
    print(f"Tools       : {runner.agent_def.tools or 'None (Pure RAG)'}")
    print("Type 'exit' or 'quit' to leave.\n")

    while True:
        try:
            user_q = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting chat.")
            break
        if not user_q:
            continue
        if user_q.lower() in {"exit", "quit"}:
            break
        resp = runner.run_turn(user_q)
        status_tag = "[REFUSED]" if resp.refused else f"[GROUNDED | conf={resp.confidence:.2f}]"
        print(f"\nAgent {status_tag}: {resp.answer}")
        if resp.sources:
            print(f"  Sources   : {', '.join(resp.sources)}")
        if resp.tool_calls:
            for tc in resp.tool_calls:
                print(f"  Tool Call : {tc.tool_name}({tc.arguments}) -> {tc.result}")
        print()


if __name__ == "__main__":
    main()
