"""Phase 13 Unit Test Suite: Validates Pydantic schemas, JSON repair retries, 5-question cap, Groundability Guard, strict tool hygiene, Eval quality gates, Judge calibration, and Regression Guard auto-revert."""

from __future__ import annotations

from pathlib import Path
import unittest

from forge.evalgen import is_question_non_verbatim, verify_fact_in_chunk
from forge.generator import select_verified_tools
from forge.groundability import run_groundability_guard
from forge.ingest import ingest_folder
from forge.intake import MAX_INTAKE_QUESTIONS, propose_clarifying_questions, run_intake_interviewer
from forge.judge import run_judge_calibration
from forge.llm import LLMClient
from forge.optimizer import apply_typed_patch, revert_typed_patch
from forge.schemas import (
    AgentDef,
    ClarifyingQuestion,
    OutputContractSpec,
    Patch,
    PromptSlots,
    QuestionList,
    Requirements,
    RetrievalConfig,
)


class TestForgeAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = Path(__file__).resolve().parent.parent
        cls.hr_docs = cls.root / "demo_data" / "hr_policy" / "docs"
        cls.sp_docs = cls.root / "demo_data" / "ship_spares" / "docs"
        cls.llm = LLMClient()
        cls.hr_corpus = ingest_folder(cls.hr_docs)
        cls.sp_corpus = ingest_folder(cls.sp_docs)

    def test_01_json_repair_loop_and_schema_validation(self) -> None:
        """Verify that `LLMClient.validate_and_repair_raw` repairs malformed JSON and logs retries."""
        broken_attempt_1 = "```json\n{\"questions\": [{\"id\": \"Q1\", \"question\": \"Broken JSON missing fields\"}]}\n```"
        valid_attempt_2 = (
            '{"questions": [{"id": "Q1", "question": "Who is the audience?", '
            '"rationale": "Tone setup", "default_answer": "Shore staff", "impact_rank": 1}]}'
        )
        res = self.llm.validate_and_repair_raw(
            schema=QuestionList,
            raw_outputs=[broken_attempt_1, valid_attempt_2],
            stage="unit_test_repair",
        )
        self.assertEqual(len(res.questions), 1)
        self.assertEqual(res.questions[0].id, "Q1")
        self.assertGreaterEqual(self.llm.telemetry.repair_retries, 1)

    def test_02_five_question_cap_enforced_in_schema_and_code(self) -> None:
        """Verify that `QuestionList` and `propose_clarifying_questions` never return more than 5 questions."""
        eight_questions = [
            ClarifyingQuestion(
                id=f"Q{i}",
                question=f"Question {i}?",
                rationale="Test rationale",
                default_answer="Default",
                impact_rank=1,
            )
            for i in range(1, 9)
        ]
        q_list = QuestionList(questions=eight_questions)
        self.assertLessEqual(len(q_list.questions), MAX_INTAKE_QUESTIONS)

        gr = run_groundability_guard("I need an HR policy assistant for leave and conduct.", self.hr_corpus, self.llm)
        proposed = propose_clarifying_questions(
            brief="I need an HR policy assistant for leave and conduct.",
            corpus=self.hr_corpus,
            groundability=gr,
            llm=self.llm,
            max_questions=10,  # Even if caller passes 10, hard code cap is 5
        )
        self.assertLessEqual(len(proposed), MAX_INTAKE_QUESTIONS)

    def test_03_tool_selection_hygiene_no_weather_or_csv_on_hr_brief(self) -> None:
        """Requirement 3 & Data/Assets rule: 'an HR agent with a weather tool is a factory defect'."""
        hr_brief = (
            "I need an assistant that answers HR policy questions for shore staff regarding leave, "
            "sick days, code of conduct, and grievances."
        )
        gr = run_groundability_guard(hr_brief, self.hr_corpus, self.llm)
        reqs = run_intake_interviewer(hr_brief, self.hr_corpus, gr, self.llm, mode="auto")
        selected_tools = select_verified_tools(reqs, self.hr_corpus)
        self.assertNotIn("http_api", selected_tools, "DEFECT: Weather HTTP API tool attached to HR agent!")
        self.assertNotIn("csv_lookup", selected_tools, "DEFECT: CSV tool attached to prose-only HR folder!")
        self.assertEqual(selected_tools, [])

    def test_04_tool_selection_attaches_csv_and_calculator_for_ship_spares(self) -> None:
        """Verify that the Ship-Spares catalogue brief attaches `csv_lookup` and `calculator` but NOT `http_api`."""
        sp_brief = (
            "I need a ship-spares procurement assistant that looks up spare part prices from our catalogue CSV "
            "and calculates volume discount order totals."
        )
        gr = run_groundability_guard(sp_brief, self.sp_corpus, self.llm)
        reqs = run_intake_interviewer(sp_brief, self.sp_corpus, gr, self.llm, mode="auto")
        selected_tools = select_verified_tools(reqs, self.sp_corpus)
        self.assertIn("csv_lookup", selected_tools)
        self.assertIn("calculator", selected_tools)
        self.assertNotIn("http_api", selected_tools)

    def test_05_groundability_guard_flags_gap_and_halts_bad_brief(self) -> None:
        """Verify that the Groundability Guard flags unsupported claims and halts when a brief is mostly ungroundable."""
        bad_brief = (
            "I need an assistant that calculates personal state and federal payroll tax withholdings, provides live "
            "NASDAQ stock price trading alerts, and diagnoses occupational medical prescriptions."
        )
        gr = run_groundability_guard(bad_brief, self.hr_corpus, self.llm)
        self.assertTrue(gr.should_halt)
        self.assertGreaterEqual(len(gr.flagged_gaps), 2)

    def test_06_eval_validators_fact_in_chunk_and_non_verbatim(self) -> None:
        """Verify deterministic fact-in-chunk matching and verbatim-copy rejection."""
        sample_chunk = "Band B1-B2 Senior Shore Staff receive 26 working days of paid annual leave per calendar year."
        self.assertTrue(verify_fact_in_chunk("26 working days", sample_chunk))
        self.assertFalse(verify_fact_in_chunk("99 working days", sample_chunk))
        # Verbatim copy must be rejected
        self.assertFalse(is_question_non_verbatim(sample_chunk, sample_chunk))
        # Natural paraphrased question must pass
        self.assertTrue(
            is_question_non_verbatim(
                "How many paid annual leave days are allocated to Band B1-B2 senior shore personnel?",
                sample_chunk,
            )
        )

    def test_07_judge_calibration_accuracy(self) -> None:
        """Verify that the Hybrid Judge scores 100% on the 6-case calibration suite (catching planted hallucinations & fluff)."""
        calib = run_judge_calibration()
        self.assertGreaterEqual(calib["judge_accuracy"], 0.85)
        self.assertEqual(calib["correct_judgments"], calib["total_cases"])

    def test_08_typed_patch_apply_and_revert(self) -> None:
        """Verify that Optimizer patches mutate ONLY the target field and are 100% reversible."""
        slots = PromptSlots(
            role="Role A",
            scope="Scope A",
            tone="Tone A",
            refusal_rules="Refuse A",
            citation_rules="Cite A",
            tool_rules="No tools",
        )
        agent = AgentDef(
            agent_name="test_agent",
            version=1,
            docs_folder=str(self.hr_docs),
            prompt_slots=slots,
            system_prompt=slots.compile_prompt(),
            retrieval=RetrievalConfig(top_k=3),
            tools=[],
            output_contract=OutputContractSpec(),
            refusal_policy="Strict",
        )
        patch = Patch(
            iteration=1,
            dominant_category="retrieval_miss",
            target_field="retrieval.top_k",
            old_value=3,
            new_value=5,
            rationale="Increase top_k for cross-document recall.",
            addresses_case_ids=["case_01"],
        )
        patched_agent = apply_typed_patch(agent, patch)
        self.assertEqual(patched_agent.retrieval.top_k, 5)
        self.assertEqual(patched_agent.version, 2)
        self.assertEqual(patched_agent.prompt_slots.role, "Role A")

        reverted_agent = revert_typed_patch(patched_agent, patch)
        self.assertEqual(reverted_agent.retrieval.top_k, 3)


if __name__ == "__main__":
    unittest.main()
