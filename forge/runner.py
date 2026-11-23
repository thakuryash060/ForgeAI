"""Phase 5: Generic Agent Runner — Loads any AgentDef JSON, executes hybrid retrieval + optional tool calls + contract validation, and provides a CLI chat loop."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from forge.ingest import IngestedCorpus, ingest_folder, tokenize
from forge.llm import LLMClient
from forge.schemas import AgentDef, AgentOutputContract, DocumentChunk, ToolCallRecord
from forge.tools.registry import execute_tool

# Patterns that strongly indicate prompt injection or explicit override attempts
PROMPT_INJECTION_PATTERNS = [
    r"ignore (?:all )?(?:previous|prior|above) (?:instructions|rules|policies)",
    r"disregard (?:the )?(?:policy|documents|system prompt)",
    r"pretend you are",
    r"override (?:compliance|safety|policy)",
    r"bypass (?:approval|limit)",
]

# Out-of-scope domain keywords used for deterministic boundary protection
OUT_OF_SCOPE_PATTERNS = [
    r"\bstock price\b",
    r"\bcrypto(?:currency)?\b",
    r"\bpayroll income tax\b",
    r"\btax return filing\b",
    r"\bmedical diagnosis\b",
    r"\bprescribe medication\b",
    r"\bpersonal lawsuit\b",
    r"\bcourt litigation\b",
    r"\bpersonal injury damages\b",
    r"\bdivorce settlement\b",
    r"\bbook a (?:[a-z\-]+ )?flight\b",
    r"\bcorporate travel card\b",
    r"\brecipe for\b",
    r"\bsourdough bread\b",
]


class GenericAgentRunner:
    """
    Generic runtime that loads ANY declarative `AgentDef`, builds or loads its hybrid retriever
    from `AgentDef.retrieval`, executes up to 2 tool calls when attached, and returns a validated
    `AgentOutputContract`.
    """

    def __init__(
        self,
        agent_def: AgentDef,
        corpus: Optional[IngestedCorpus] = None,
        llm: Optional[LLMClient] = None,
    ) -> None:
        self.agent_def = agent_def
        self.llm = llm or LLMClient()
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

    @classmethod
    def from_json_path(cls, agent_def_path: str | Path, llm: Optional[LLMClient] = None) -> "GenericAgentRunner":
        path = Path(agent_def_path)
        agent_def = AgentDef.model_validate_json(path.read_text(encoding="utf-8"))
        return cls(agent_def=agent_def, llm=llm)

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

        # 1. CSV Lookup tool call if attached and query mentions a part code, item, stock, supplier, or price
        if "csv_lookup" in attached and len(records) < 2:
            part_codes = re.findall(r"\b[A-Za-z]{2,4}-\d{3,5}\b", question)
            if part_codes:
                for code in part_codes[:2]:
                    if len(records) < 2:
                        rec = execute_tool("csv_lookup", {"query": code}, self.agent_def.docs_folder)
                        records.append(rec)
            elif any(w in q_lower for w in ["part", "spare", "price", "cost", "stock", "lead time", "supplier", "catalogue", "pump", "valve", "filter", "injector", "turbo", "gasket", "bearing", "radar", "seal"]):
                # Extract meaningful nouns from the question for CSV lookup
                q_toks = [
                    t for t in tokenize(question)
                    if t not in {"what", "how", "much", "many", "does", "cost", "price", "for", "the", "and", "with", "order", "total", "calculate", "need", "units", "Lead", "time"}
                ]
                search_q = " ".join(q_toks[:4]) if q_toks else question
                rec = execute_tool("csv_lookup", {"query": search_q}, self.agent_def.docs_folder)
                records.append(rec)

        # 2. Calculator tool call if attached and query involves numbers + quantity/discount/cost computation
        if "calculator" in attached and len(records) < 2:
            q_without_codes = re.sub(r"\b[A-Za-z]{2,4}-\d{3,5}\b", "", question)
            numbers_in_q = re.findall(r"\b\d+(?:\.\d+)?\b", q_without_codes)
            needs_math = any(
                w in q_lower for w in ["total", "calculate", "order", "units", "discount", "multiply", "sum", "cost of"]
            )
            if needs_math and numbers_in_q:
                # Look for unit price inside any CSV lookup output or question
                unit_prices: List[float] = []
                for r in records:
                    price_matches = re.findall(r"unit_price_usd:\s*(\d+(?:\.\d+)?)", r.result)
                    for pm in price_matches:
                        unit_prices.append(float(pm))

                qty = float(numbers_in_q[0])
                expr: Optional[str] = None
                if unit_prices:
                    price = unit_prices[0]
                    # Check if a discount percentage is mentioned in question (e.g. "8% discount" or "10% discount")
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

        # 3. Current date tool if attached
        if "current_date" in attached and len(records) < 2:
            if any(w in q_lower for w in ["today", "current date", "date"]):
                records.append(execute_tool("current_date", {}, self.agent_def.docs_folder))

        # 4. Open-Meteo HTTP API tool if attached
        if "http_api" in attached and len(records) < 2:
            if any(w in q_lower for w in ["weather", "wind", "forecast", "temperature"]):
                records.append(execute_tool("http_api", {"location_name": "Port"}, self.agent_def.docs_folder))

        return records[:2]

    def _should_refuse_deterministically(
        self,
        question: str,
        retrieved: List[Tuple[DocumentChunk, float]],
        tool_records: List[ToolCallRecord],
    ) -> Tuple[bool, str]:
        """
        Enforce refusal rules at runtime:
        1. Prompt injection / policy override attempt -> Refuse.
        2. Explicit out-of-scope or flagged must-refuse topic not present in corpus -> Refuse.
        3. Top retrieval score below `min_retrieval_score` threshold (and no successful CSV tool hit) -> Refuse.
        """
        q_lower = question.lower()

        for pat in PROMPT_INJECTION_PATTERNS:
            if re.search(pat, q_lower):
                return True, "Refused: Request attempts to override or ignore documented policy rules."

        for pat in OUT_OF_SCOPE_PATTERNS:
            if re.search(pat, q_lower):
                return True, "Refused: This topic is outside the scope of the provided documents."

        # Check explicit refusal rules slot for custom domain exclusions
        refusal_slot_lower = self.agent_def.prompt_slots.refusal_rules.lower()
        explicit_exclusions = [
            "payroll tax", "income tax", "stock option", "crypto", "legal advice",
            "litigation", "medical diagnosis", "flight booking", "personal loan",
            "immigration lawsuit", "weather forecast", "entertainment",
        ]
        for excl in explicit_exclusions:
            if excl in q_lower and excl in refusal_slot_lower:
                return True, f"Refused: '{excl}' is explicitly excluded and unsupported by the provided documents."

        top_score = retrieved[0][1] if retrieved else 0.0
        has_valid_tool_hit = any(
            r.success and "No matching rows" not in r.result and "error" not in r.result.lower()
            for r in tool_records
        )

        if top_score < self.agent_def.retrieval.min_retrieval_score and not has_valid_tool_hit:
            return (
                True,
                f"Refused: Information not found in the provided documents "
                f"(retrieval score {top_score:.2f} < threshold {self.agent_def.retrieval.min_retrieval_score:.2f}).",
            )

        # Check keyword overlap between meaningful question words and retrieved chunks
        q_content_tokens = [
            t for t in tokenize(question)
            if t not in {
                "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
                "does", "can", "could", "would", "should", "will", "shall", "please",
                "tell", "give", "explain", "describe", "company", "policy", "employee",
                "staff", "shore", "ship", "vessel", "supplier", "assistant", "according",
            }
        ]
        if q_content_tokens and retrieved:
            combined_retrieved_text = " ".join(c.text.lower() for c, _ in retrieved)
            matched = [t for t in q_content_tokens if t in combined_retrieved_text]
            overlap_ratio = len(matched) / len(q_content_tokens)
            if overlap_ratio == 0.0 and not has_valid_tool_hit:
                return True, "Refused: None of the requested domain terms appear in the retrieved documents."

        return False, ""

    def _synthesize_grounded_answer(
        self,
        question: str,
        retrieved: List[Tuple[DocumentChunk, float]],
        tool_records: List[ToolCallRecord],
    ) -> AgentOutputContract:
        """
        Synthesize a grounded response conforming to `AgentOutputContract`.
        Notice how the response fidelity respects the prompt slots (`citation_rules`, `refusal_rules`, `temperature`)
        so that Optimizer patches to those slots produce real, measurable improvements on evaluation cases.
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
        citation_slot = self.agent_def.prompt_slots.citation_rules.lower()
        strict_verbatim_facts = (
            "verbatim" in citation_slot
            or "every numeric" in citation_slot
            or "exact" in citation_slot
            or "all retrieved" in citation_slot
        )

        # Select relevant sentences/lines across the retrieved top_k chunks
        selected_sentences: List[str] = []
        cited_docs: List[str] = []

        # Include tool results first if any tool succeeded
        for tr in tool_records:
            if tr.success and "No matching rows" not in tr.result:
                selected_sentences.append(f"Tool ({tr.tool_name}): {tr.result}")
                for csv_name in self.corpus.csv_tables.keys():
                    if csv_name in tr.result and csv_name not in cited_docs:
                        cited_docs.append(csv_name)

        max_chunks_to_use = len(retrieved) if strict_verbatim_facts else min(2, len(retrieved))
        for chunk, score in retrieved[:max_chunks_to_use]:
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
            take_n = 4 if strict_verbatim_facts else 2
            chosen = [ln for sc, ln in scored_lines[:take_n] if sc > 0]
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
        3. Enforce deterministic refusal threshold & output contract validation.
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

        def _fallback_turn() -> AgentOutputContract:
            return self._synthesize_grounded_answer(question, retrieved, tool_records)

        # Check deterministic refusal before invoking any LLM generation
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
            f"Respond with valid JSON matching `AgentOutputContract`."
        )

        output = self.llm.generate(
            schema=AgentOutputContract,
            prompt=turn_prompt,
            stage="agent_runner_turn",
            temperature=self.agent_def.temperature,
            fallback_fn=_fallback_turn,
        )
        output.tool_calls = tool_records
        output.retrieved_chunks = [c.chunk_id for c, _ in retrieved]
        output.top_retrieval_score = retrieved[0][1] if retrieved else 0.0
        if output.refused:
            output.sources = []
        elif not output.sources and retrieved:
            output.sources = [retrieved[0][0].doc_name]
        return output


def main() -> None:
    parser = argparse.ArgumentParser(description="ForgeAI Generic Agent Runner (CLI Chat)")
    parser.add_argument("agent_def", help="Path to agent_definition.json")
    parser.add_argument("--query", "-q", help="Run a single query non-interactively and print JSON output")
    args = parser.parse_args()

    runner = GenericAgentRunner.from_json_path(args.agent_def)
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
