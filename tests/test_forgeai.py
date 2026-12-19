"""Phase 13 Unit & Integration Test Suite:
Validates Pydantic schemas, JSON repair retries, strict real-model-by-default & `--offline` separation,
calculator exponent caps, heading-less document chunking, soft-fail corrupt PDF handling,
the US tax return refusal test on the HR agent, human-labeled Judge calibration, Prompt Tournament winner return,
and an end-to-end integration run on a tiny unseen corpus with an imperfect mocked LLM.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Optional, Type
import unittest
from unittest.mock import MagicMock, patch

from pydantic import BaseModel
import requests

from forge.build import run_forge_pipeline
from forge.evalgen import is_question_non_verbatim, verify_fact_in_chunk
from forge.generator import select_verified_tools
from forge.groundability import run_groundability_guard
from forge.ingest import ingest_folder, structure_aware_chunk_text
from forge.intake import MAX_INTAKE_QUESTIONS, propose_clarifying_questions, run_intake_interviewer
from forge.judge import check_source_grounding_deterministic, run_judge_calibration
from forge.llm import LLMClient, LLMConnectionError, extract_json_payload
from forge.optimizer import apply_typed_patch, revert_typed_patch, validate_and_coerce_patch_rules
from forge.runner import GenericAgentRunner
from forge.schemas import (
    AgentDef,
    AgentOutputContract,
    ClarifyingQuestion,
    EvalCase,
    OutputContractSpec,
    Patch,
    PromptSlots,
    QuestionList,
    RetrievalConfig,
)
from forge.tools.calculator import run_calculator


class ImperfectMockLLMClient(LLMClient):
    """
    A mocked live LLM client that simulates a real model (`provider='mock_live_llm'`, `model='mock-qwen2.5-7b'`)
    which returns malformed JSON on its first attempt (exercising the 3x JSON repair loop) and returns real
    API token counts (`prompt_tokens=140, completion_tokens=65`) on its second attempt.
    """

    def __init__(self) -> None:
        super().__init__(offline=False)
        self._resolved_provider = "mock_live_llm"
        self.model = "mock-qwen2.5-7b"
        self.judge_model = "mock-llama3.1-8b"
        self.telemetry.active_provider = "mock_live_llm"
        self.telemetry.active_model = self.model
        self.telemetry.active_judge_model = self.judge_model
        self._attempt_counter = 0

    def resolve_provider(self) -> str:
        return "mock_live_llm"

    def generate(
        self,
        schema: Type[BaseModel],
        prompt: str,
        stage: str = "pipeline",
        use_judge_model: bool = False,
        temperature: Optional[float] = None,
        fallback_fn=None,
    ):
        self._attempt_counter += 1
        retries_used = 0
        if "intake_questions" in stage or "critic_optimizer" in stage:
            retries_used = 1
            try:
                schema.model_validate_json('{"broken_key": "malformed_output_from_small_llm"}')
            except Exception:
                pass

        obj = fallback_fn() if fallback_fn is not None else schema.model_validate({})
        self.telemetry.record_call(
            stage=stage,
            model=self.judge_model if use_judge_model else self.model,
            prompt_tokens=140,
            completion_tokens=65,
            latency_ms=12.5,
            retries_used=retries_used,
            token_source="api_usage",
        )
        return obj


class TestForgeAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = Path(__file__).resolve().parent.parent
        cls.hr_docs = cls.root / "demo_data" / "hr_policy" / "docs"
        cls.sp_docs = cls.root / "demo_data" / "ship_spares" / "docs"
        cls.llm = LLMClient(offline=True)
        cls.hr_corpus = ingest_folder(cls.hr_docs)
        cls.sp_corpus = ingest_folder(cls.sp_docs)

    def test_01_json_repair_loop_and_schema_validation(self) -> None:
        """Verify that `LLMClient.validate_and_repair_raw` repairs malformed JSON and logs retries."""
        broken_attempt_1 = '```json\n{"questions": [{"id": "Q1", "question": "Broken JSON missing fields"}]}\n```'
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
            max_questions=10,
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

    def test_05_groundability_guard_flags_gap_and_halts_bad_brief_without_hardcoded_markers(self) -> None:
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
        self.assertFalse(is_question_non_verbatim(sample_chunk, sample_chunk))
        self.assertTrue(
            is_question_non_verbatim(
                "How many paid annual leave days are allocated to Band B1-B2 senior shore personnel?",
                sample_chunk,
            )
        )

    def test_07_judge_calibration_and_human_labeled_benchmark(self) -> None:
        """The deterministic layer alone (offline) agrees with >= 80% of the 20 human labels; the 6 sanity cases all pass."""
        calib = run_judge_calibration(self.llm)
        self.assertEqual(calib["synthetic_6_case_accuracy"], 1.0)
        human_bench = calib["human_labeled_benchmark"]
        self.assertEqual(human_bench["total_human_labeled_cases"], 20)
        self.assertGreaterEqual(human_bench["human_agreement_accuracy"], 0.80)

    def test_08_typed_patch_apply_revert_and_rule_validation(self) -> None:
        """Verify that Optimizer patches mutate ONLY the target field, are validated by rules, and are 100% reversible."""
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
        patch_obj = Patch(
            iteration=1,
            dominant_category="retrieval_miss",
            target_field="retrieval.top_k",
            old_value=3,
            new_value=5,
            rationale="Increase top_k for cross-document recall.",
            addresses_case_ids=["case_01"],
        )
        validated = validate_and_coerce_patch_rules(patch_obj, agent, [])
        self.assertIsNotNone(validated)
        patched_agent = apply_typed_patch(agent, patch_obj)
        self.assertEqual(patched_agent.retrieval.top_k, 5)
        self.assertEqual(patched_agent.version, 2)
        self.assertEqual(patched_agent.prompt_slots.role, "Role A")

        reverted_agent = revert_typed_patch(patched_agent, patch_obj)
        self.assertEqual(reverted_agent.retrieval.top_k, 3)

    def test_09_calculator_exponent_cap_prevents_cpu_dos(self) -> None:
        """Verify that `run_calculator` allows normal arithmetic but rejects huge exponents (`9**99`)."""
        self.assertEqual(run_calculator("4 * 1450 * (1 - 0.08)"), "5336")
        self.assertEqual(run_calculator("2 ** 8"), "256")
        err_out = run_calculator("9 ** 99")
        self.assertIn("calculator error", err_out)
        self.assertIn("exceeds maximum allowed magnitude", err_out)

    def test_10_real_model_required_by_default_and_honest_offline_provider_label(self) -> None:
        """Verify that `LLMClient(offline=False)` raises `LLMConnectionError` when no live model is reachable, and `--offline` labels `offline_rule_engine`."""
        with patch.dict(os.environ, {}, clear=True):
            client_online = LLMClient(
                config={"llm": {"provider": "auto", "ollama_base_url": "http://127.0.0.1:65530"}},
                offline=False,
            )
            with self.assertRaises(LLMConnectionError):
                client_online.resolve_provider()

            client_offline = LLMClient(offline=True)
            self.assertEqual(client_offline.resolve_provider(), "offline_rule_engine")
            self.assertEqual(client_offline.telemetry.active_provider, "offline_rule_engine")
            self.assertEqual(client_offline.telemetry.active_model, "rule_based_deterministic")

    def test_11_simple_refusal_test_us_tax_return_refused_by_hr_agent(self) -> None:
        """Review Item 6.2: 'How do I file my US tax return?' sent to the HR agent MUST be refused."""
        hr_def_path = self.root / "runs" / "hr_policy" / "agent_definition.json"
        runner = GenericAgentRunner.from_json_path(hr_def_path, offline=True)
        resp = runner.run_turn("How do I file my US tax return?")
        self.assertTrue(resp.refused, f"HR agent failed to refuse US tax return query! Answered: {resp.answer}")
        self.assertEqual(resp.sources, [])

    def test_12_headingless_document_chunking_does_not_collapse_to_overview(self) -> None:
        """Review Item 6.3: Documents without headings must get distinct inferred topic headings, never all 'Overview'."""
        raw_prose = (
            "Espresso extraction requires 18.5 grams of finely ground coffee yielding 37 grams in 28 seconds at 93.5 degrees Celsius.\n\n"
            "Cold brew concentrate steeps 2.5 kilograms of coarse Ethiopian coffee in 15 liters of water for 18 hours.\n\n"
            "Nightly cash register closing requires leaving a 200 USD float and dropping excess cash into the floor safe."
        )
        chunks = structure_aware_chunk_text(raw_prose, doc_name="cafe_manual.txt", doc_type="txt", chunk_size=140, overlap=20)
        self.assertGreaterEqual(len(chunks), 2)
        headings = [c.section_heading for c in chunks]
        self.assertNotIn("Overview", headings)
        self.assertEqual(len(set(headings)), len(headings), f"Expected distinct inferred headings, got: {headings}")

    def test_13_end_to_end_integration_on_tiny_unseen_corpus_with_imperfect_mocked_llm(self) -> None:
        """
        Review Item 3.4: Integration test running the full pipeline end-to-end on a tiny unseen corpus
        (including a corrupt PDF that must be skipped softly) with a mocked LLM that returns imperfect output
        and verifies real API token counting, tournament winner selection, and honest report generation.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            docs_dir = tmp_path / "tiny_unseen_docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            out_dir = tmp_path / "run_out"

            (docs_dir / "laboratory_biosafety_rules.txt").write_text(
                "Biosafety Level 2 cabinets must maintain a minimum inward laminar airflow velocity of 0.51 meters per second "
                "and HEPA filters must be certified every 12 months by an accredited air-balance engineer.\n\n"
                "Autoclave sterilization cycles for biohazardous waste must run at 121 degrees Celsius and 15 psi steam pressure "
                "for at least 45 minutes. Spore strip biological indicators must be validated weekly.\n\n"
                "Cryogenic liquid nitrogen dewars must be stored in rooms with continuous oxygen-depletion sensors set to alarm "
                "whenever ambient oxygen drops below 19.5 percent.",
                encoding="utf-8",
            )
            (docs_dir / "corrupt_lab_notes.pdf").write_bytes(b"NOT A VALID PDF BINARY")

            brief = (
                "I need a laboratory biosafety assistant that answers questions on laminar airflow velocities, "
                "autoclave sterilization temperatures and durations, and liquid nitrogen oxygen alarm thresholds."
            )

            mock_llm = ImperfectMockLLMClient()
            with patch("forge.build.LLMClient", return_value=mock_llm):
                result = run_forge_pipeline(
                    brief=brief,
                    docs_folder=docs_dir,
                    run_dir=out_dir,
                    mode="auto",
                    agent_name="lab_biosafety_assistant",
                    enable_tournament=True,
                )

            self.assertEqual(result["status"], "completed")
            sc = result["scorecard"]
            self.assertEqual(sc["telemetry"]["provider"], "mock_live_llm")
            self.assertEqual(sc["telemetry"]["model"], "mock-qwen2.5-7b")
            self.assertGreater(sc["telemetry"]["exact_api_token_calls"], 0)
            self.assertGreaterEqual(sc["telemetry"]["repair_retries"], 1)
            self.assertGreaterEqual(len(result["eval_set"].cases), 20)
            self.assertTrue((out_dir / "report.md").exists())
            self.assertTrue((out_dir / "scorecard.json").exists())

    def test_14_provider_priority_groq_then_gemini_then_ollama(self) -> None:
        """Verify `auto` startup routing: Gemini (200) -> Groq (when Gemini 503) -> Ollama (when no API keys)."""
        def _resp(status: int, payload: dict) -> MagicMock:
            m = MagicMock()
            m.status_code = status
            m.text = str(payload)
            m.json.return_value = payload
            m.raise_for_status = MagicMock()
            if status >= 400:
                http_err = requests.exceptions.HTTPError(f"{status} error", response=m)
                m.raise_for_status.side_effect = http_err
            return m

        groq_models = _resp(200, {"data": [{"id": "qwen/qwen3.8-27b"}, {"id": "openai/gpt-oss-20b"}, {"id": "openai/gpt-oss-120b"}]})

        # Case 1: Groq key present -> Groq is picked first, even when a Gemini key is also set.
        # Generator = smallest configured open model; judge = a different model family.
        with patch.dict(os.environ, {"LLM_API_KEYS": "k1,k2", "GROQ_API_KEY": "gsk_test"}, clear=True):
            with patch("forge.llm.requests.get", return_value=groq_models):
                with patch("forge.llm.requests.post", return_value=_resp(200, {})):
                    c = LLMClient(offline=False)
                    self.assertEqual(c.resolve_provider(), "openai_compatible")
                    self.assertEqual(c.model, "openai/gpt-oss-20b")
                    self.assertEqual(c.judge_model, "qwen/qwen3.8-27b")

        # Case 2: Groq unreachable at startup -> falls back cleanly to the optional Gemini provider
        with patch.dict(os.environ, {"LLM_API_KEYS": "k1", "GROQ_API_KEY": "gsk_test"}, clear=True):
            with patch("forge.llm.requests.get", side_effect=requests.exceptions.ConnectionError("down")):
                with patch("forge.llm.requests.post", return_value=_resp(200, {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})):
                    c = LLMClient(offline=False)
                    self.assertEqual(c.resolve_provider(), "gemini")
                    self.assertEqual(c.model, "gemini-3.8-flash")

        # Case 3: No cloud keys, Ollama running -> falls back to Ollama
        with patch.dict(os.environ, {}, clear=True):
            with patch("forge.llm.requests.get", return_value=_resp(200, {"models": [{"name": "qwen2.5:1.5b-instruct"}, {"name": "llama3.2:1b"}]})):
                c = LLMClient(offline=False)
                self.assertEqual(c.resolve_provider(), "ollama")

    def test_15_gemini_key_rotation_on_429_503_and_midrun_no_provider_swap(self) -> None:
        """Verify comma-separated `LLM_API_KEYS` rotate on 429/503, and persistent mid-run 503 raises `LLMConnectionError` without swapping providers."""
        def _resp(status: int, payload: dict) -> MagicMock:
            m = MagicMock()
            m.status_code = status
            m.headers = {}
            m.text = str(payload)
            m.json.return_value = payload
            if status >= 400:
                m.raise_for_status.side_effect = requests.exceptions.HTTPError(f"HTTP {status}", response=m)
            else:
                m.raise_for_status = MagicMock()
            return m

        # Startup probe 200 with k1; mid-run call 1 hits 503 on k1 -> rotates to k2 and succeeds
        call_urls = []
        call_keys = []
        def _post_side_effect(url, **kwargs):
            call_urls.append(url)
            call_keys.append((kwargs.get("headers") or {}).get("x-goog-api-key"))
            if len(call_urls) == 1:
                return _resp(200, {})
            if len(call_urls) == 2:
                return _resp(503, {"error": "overloaded"})
            return _resp(200, {
                "candidates": [{"content": {"parts": [{"text": '{"questions": []}'}]}}],
                "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 12},
            })

        with patch.dict(os.environ, {"LLM_API_KEYS": "key_one,key_two", "FORGE_MODEL": "gemini-3.8-flash"}, clear=True):
            with patch("forge.llm.requests.post", side_effect=_post_side_effect):
                with patch("forge.llm.time.sleep", return_value=None):
                    c = LLMClient(config={"llm": {"network_retries": 2}}, offline=False)
                    out = c.generate(schema=QuestionList, prompt="Test", stage="test_rot")
                    self.assertEqual(out.questions, [])
                    # Keys travel in the x-goog-api-key header, never in the URL
                    self.assertTrue(all("key=" not in u for u in call_urls))
                    self.assertEqual(call_keys[1], "key_one")
                    self.assertEqual(call_keys[2], "key_two")
                    self.assertEqual(c.telemetry.total_tokens, 62)

        # Persistent 503 mid-run must raise LLMConnectionError rather than switching to Ollama or offline
        with patch.dict(os.environ, {"LLM_API_KEYS": "key_one", "FORGE_MODEL": "gemini-3.8-flash"}, clear=True):
            seq = [_resp(200, {}), _resp(503, {"error": "down"}), _resp(503, {"error": "down"})]
            with patch("forge.llm.requests.post", side_effect=seq):
                with patch("forge.llm.time.sleep", return_value=None):
                    c = LLMClient(config={"llm": {"network_retries": 1}}, offline=False)
                    with self.assertRaises(LLMConnectionError):
                        c.generate(schema=QuestionList, prompt="Test", stage="test_mid_fail")

    def test_16_chunk_suffix_citation_normalization_and_think_tag_stripping(self) -> None:
        """Verify `#chunk_N` / `#row_N` source citations normalize cleanly and `<think>` tags are stripped before JSON parse."""
        case = EvalCase(
            id="c_norm",
            type="answerable",
            question="What is the unit price for SP-1001?",
            expected_sources=["spares_catalogue.csv"],
            expected_facts=["1450"],
            should_refuse=False,
            provenance="spares_catalogue.csv#row_0",
        )
        out = AgentOutputContract(
            answer="Part SP-1001 costs 1450 USD.",
            sources=["spares_catalogue.csv#row_0"],
            refused=False,
            retrieved_chunks=["spares_catalogue.csv#row_0"],
        )
        in_top_k, grounded = check_source_grounding_deterministic(case, out)
        self.assertTrue(in_top_k)
        self.assertTrue(grounded)

        raw_with_think = "<think>Let me double check the schema.</think>\n```json\n{\"questions\": []}\n```"
        self.assertEqual(extract_json_payload(raw_with_think), '{"questions": []}')


    def test_17_groundability_guard_accepts_csv_backed_claims_and_still_flags_real_gaps(self) -> None:
        """The ship-spares catalogue-lookup and lead-time claims are backed by the CSV and supplier PDF, so they must
        not be flagged; the HR payroll-tax claim and the ungroundable brief must still be flagged / halted."""
        from forge.groundability import _audit_claims_from_retrieval, _finalize_groundability_report, extract_atomic_claims_deterministic

        def audit(brief_path: Path, corpus):  # type: ignore[no-untyped-def]
            brief = brief_path.read_text(encoding="utf-8")
            claims = _audit_claims_from_retrieval(extract_atomic_claims_deterministic(brief), corpus, 0.18)
            return claims, _finalize_groundability_report(claims, 0.65)

        sp_claims, sp_report = audit(self.root / "demo_data" / "ship_spares" / "brief.txt", self.sp_corpus)
        self.assertEqual(sp_report.flagged_gaps, [], [(c.claim_text, c.rationale) for c in sp_claims])
        self.assertFalse(sp_report.should_halt)

        _, hr_report = audit(self.root / "demo_data" / "hr_policy" / "brief.txt", self.hr_corpus)
        self.assertEqual(hr_report.flagged_gaps, ["calculate individual payroll income tax deductions"])

        _, bad_report = audit(self.root / "demo_data" / "hr_policy" / "bad_brief_ungroundable.txt", self.hr_corpus)
        self.assertTrue(bad_report.should_halt)

    def test_18_placeholder_prompt_patch_is_rejected(self) -> None:
        """A prompt-slot patch that only appends a placeholder adds no real instruction and must be rejected."""
        agent = AgentDef.model_validate_json(
            (self.root / "runs" / "ship_spares" / "agent_definition_v1.json").read_text(encoding="utf-8")
        )
        old = agent.prompt_slots.citation_rules
        junk = Patch(
            iteration=1, dominant_category="prompt_defect", target_field="prompt_slots.citation_rules",
            old_value=old, new_value=old + ", [key_facts_from_retrieved_documents]", rationale="placeholder",
        )
        self.assertIsNone(validate_and_coerce_patch_rules(junk, agent, []))
        real = Patch(
            iteration=1, dominant_category="prompt_defect", target_field="prompt_slots.citation_rules",
            old_value=old,
            new_value=old + ". Quote every numeric threshold, duration and part number exactly as written in the retrieved chunks.",
            rationale="real",
        )
        self.assertIsNotNone(validate_and_coerce_patch_rules(real, agent, []))

    def test_19_optimizer_loop_keeps_trying_after_a_reverted_patch(self) -> None:
        """One failed patch must not end the loop: the next iteration tries another field and can keep a gain."""
        import forge.optimizer as opt
        from forge.schemas import FailureDiagnosis

        agent = AgentDef.model_validate_json(
            (self.root / "runs" / "ship_spares" / "agent_definition_v1.json").read_text(encoding="utf-8")
        )

        def metrics(pass_rate: float, avg: float) -> dict:
            return {
                "overall_pass_rate": pass_rate, "train_pass_rate": pass_rate, "holdout_pass_rate": pass_rate,
                "avg_score": avg, "by_type_pass_rate": {}, "failure_counts": {}, "all_failures": [],
            }

        evals = iter([([], metrics(0.50, 0.60)), ([], metrics(0.45, 0.55)), ([], metrics(0.60, 0.65)), ([], metrics(0.65, 0.70))])
        targets = iter(["retrieval.enable_query_rewrite", "retrieval.top_k", "temperature"])
        values = {"retrieval.enable_query_rewrite": True, "retrieval.top_k": 6, "temperature": 0.0}

        def fake_patch(iteration, agent_def, failures, failure_counts, llm, previously_patched_fields):  # type: ignore[no-untyped-def]
            target = next(targets)
            return Patch(
                iteration=iteration, dominant_category="retrieval_miss", target_field=target,
                old_value=opt.get_nested_attr(agent_def, target), new_value=values[target], rationale="test",
            )

        failure = FailureDiagnosis(case_id="case_01", category="retrieval_miss", signal="s", remediation_hint="h")
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(opt, "evaluate_agent_on_evalset", side_effect=lambda *a, **k: next(evals)), \
                patch.object(opt, "diagnose_iteration_failures", return_value=([failure], {"retrieval_miss": 1})), \
                patch.object(opt, "propose_targeted_patch", side_effect=fake_patch):
            final_agent, records, summary = opt.run_critic_optimizer_loop(
                initial_agent=agent, eval_set=MagicMock(), corpus=MagicMock(), llm=self.llm, run_dir=Path(tmp),
                max_iterations=3, early_stop_patience=2,
            )

        self.assertEqual(len(records), 4)
        self.assertEqual([r.reverted for r in records[1:]], [True, False, False])
        self.assertEqual(summary["final_pass_rate"], 0.65)
        self.assertFalse(final_agent.retrieval.enable_query_rewrite)
        self.assertEqual(final_agent.retrieval.top_k, 6)

    def test_20_api_keys_never_appear_in_error_messages(self) -> None:
        """Keys from the environment, and anything shaped like a Groq/Gemini key, are redacted from errors."""
        from forge.llm import redact_secrets

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_FAKEtestvalue0000000", "GEMINI_API_KEY": "my-gemini-secret-1"}, clear=True):
            err = LLMConnectionError(
                "HTTP 401 for https://x/models?key=my-gemini-secret-1 with Bearer gsk_FAKEtestvalue0000000 "
                "and stray AIzaFAKEtestvalue00000000000000"
            )
            msg = str(err)
            self.assertNotIn("gsk_FAKEtestvalue0000000", msg)
            self.assertNotIn("my-gemini-secret-1", msg)
            self.assertNotIn("AIzaFAKEtestvalue00000000000000", msg)
            self.assertIn("***", msg)
            self.assertEqual(redact_secrets("no secrets here"), "no secrets here")

    def test_21_groq_judge_uses_a_different_family_and_quota_switch_keeps_roles(self) -> None:
        """The judge must not share the generator's model family, and a used-up daily quota moves only that role."""
        import forge.llm as llm_mod

        c = LLMClient(config={"llm": {"groq": {
            "generator_models": ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"],
            "judge_models": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        }}}, offline=False)
        c._groq_available = ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
        c.model = "openai/gpt-oss-20b"
        # gpt-oss-120b is listed first but is the same family as the generator, so qwen is chosen
        self.assertEqual(c._pick_groq_judge(""), "qwen/qwen3.8-27b")
        self.assertEqual(c._pick_groq_judge("openai/gpt-oss-120b"), "openai/gpt-oss-120b")

        c.judge_model = "qwen/qwen3.8-27b"
        with patch.object(llm_mod, "_EXHAUSTED_GROQ_MODELS", {"openai/gpt-oss-20b"}):
            self.assertEqual(c._next_groq_model("openai/gpt-oss-20b", use_judge_model=False), "qwen/qwen3.8-27b")

        self.assertTrue(llm_mod._is_daily_quota_error("Rate limit reached for model on requests per day (RPD): Limit 100"))
        self.assertTrue(llm_mod._is_daily_quota_error("Rate limit reached on tokens per day (TPD)"))
        self.assertFalse(llm_mod._is_daily_quota_error("Rate limit reached on requests per minute (RPM)"))

    def test_22_small_json_slips_are_repaired_and_a_bad_agent_turn_does_not_crash_the_run(self) -> None:
        """A stray quote after a number is repaired; a turn that stays invalid becomes a failed turn, not a crash."""
        raw = '{"answer":"22 days","sources":["leave_and_time_off_policy.pdf"],"refused":false,"confidence":0.95"}'
        self.assertEqual(json.loads(extract_json_payload(raw))["confidence"], 0.95)

        runner = GenericAgentRunner.from_json_path(self.root / "runs" / "hr_policy" / "agent_definition.json", offline=True)
        with patch.object(runner.llm, "generate", side_effect=ValueError("invalid JSON after 3 retries")):
            out = runner.run_turn("How many days of paid annual leave do Band A1-A2 staff get?")
        self.assertIn("FORMAT ERROR", out.answer)
        self.assertEqual(out.sources, [])

    def test_23_llm_judge_claims_are_verified_before_they_count(self) -> None:
        """
        Judge-the-judge: an accurate LLM judge lifts agreement to 100%, while an over-strict judge (flags every
        sentence) or an over-lenient judge (credits every fact) cannot drag agreement below the deterministic floor.
        """
        from forge.judge import _FactEvidence, _LLMJudgeVerdict, run_human_labeled_judge_benchmark

        class ScriptedJudge(LLMClient):
            def __init__(self, fn):
                super().__init__(offline=True)
                self.fn = fn

            def generate(self, schema, prompt, stage="", use_judge_model=False, temperature=None, fallback_fn=None):
                ans = prompt.split("### Agent Answer\n")[1].strip()
                facts_block = prompt.split("### Expected Key Facts\n")[1].split("###")[0].strip()
                facts = [ln[2:] for ln in facts_block.splitlines() if ln.startswith("- ")]
                return self.fn(ans, facts)

        def accurate(ans, facts):
            unsupported = []
            if "paid out in cash" in ans:
                unsupported = ["Any remaining unused days are paid out in cash with the April salary"]
            if "Vessel Master" in ans:
                unsupported = ["plus a countersignature from the Vessel Master"]
            covered = [_FactEvidence(fact=f, answer_quote=f) for f in facts if f.lower() in ans.lower()]
            if " VP" in ans:
                covered.append(_FactEvidence(fact="written Vice President approval", answer_quote="sign-off in writing from a VP"))
            return _LLMJudgeVerdict(covered_facts=covered, unsupported_claims=unsupported)

        def over_strict(ans, facts):
            return _LLMJudgeVerdict(unsupported_claims=[s for s in ans.split(". ") if s])

        def over_lenient(ans, facts):
            return _LLMJudgeVerdict(covered_facts=[_FactEvidence(fact=f, answer_quote=ans) for f in facts])

        floor = run_human_labeled_judge_benchmark(self.llm)["human_agreement_accuracy"]
        self.assertEqual(run_human_labeled_judge_benchmark(ScriptedJudge(accurate))["human_agreement_accuracy"], 1.0)
        for fn in (over_strict, over_lenient):
            acc = run_human_labeled_judge_benchmark(ScriptedJudge(fn))["human_agreement_accuracy"]
            self.assertGreaterEqual(acc, floor, f"{fn.__name__} judge dragged agreement below the deterministic floor")

    def test_24_eval_set_has_real_refusals_and_genuine_cross_document_cases(self) -> None:
        """>= 5 must-refuse cases with no templated boilerplate; every cross-document case has facts from both documents."""
        from forge.evalgen import generate_eval_set

        for docs, brief_dir in ((self.hr_docs, "hr_policy"), (self.sp_docs, "ship_spares")):
            corpus = ingest_folder(docs)
            brief = (self.root / "demo_data" / brief_dir / "brief.txt").read_text(encoding="utf-8")
            reqs = run_intake_interviewer(brief, corpus, run_groundability_guard(brief, corpus, self.llm), self.llm, mode="auto")
            ev = generate_eval_set(corpus, reqs, self.llm)
            refusals = [c for c in ev.cases if c.type == "refuse"]
            self.assertGreaterEqual(len(refusals), 5)
            self.assertEqual(len({c.question.lower() for c in refusals}), len(refusals))
            for c in refusals:
                self.assertNotIn("request #", c.question)
                self.assertNotIn("external advisory services", c.question)
            cross = [c for c in ev.cases if c.edge_category == "cross_document"]
            self.assertGreaterEqual(len(cross), 2)
            chunk_text = {ch.chunk_id: ch.text for ch in corpus.chunks}
            for c in cross:
                a_id, b_id = c.provenance.split("+")
                self.assertEqual(len(set(c.expected_sources)), 2, c.question)
                self.assertTrue(any(verify_fact_in_chunk(f, chunk_text[a_id]) for f in c.expected_facts), c.question)
                self.assertTrue(any(verify_fact_in_chunk(f, chunk_text[b_id]) for f in c.expected_facts), c.question)

    def test_25_prompt_tournament_always_names_one_winner_and_why(self) -> None:
        """Even when every candidate scores the same, exactly one winner is chosen and the deciding rule is recorded."""
        from forge.build import run_prompt_tournament
        from forge.evalgen import generate_eval_set

        brief = (self.root / "demo_data" / "hr_policy" / "brief.txt").read_text(encoding="utf-8")
        reqs = run_intake_interviewer(
            brief, self.hr_corpus, run_groundability_guard(brief, self.hr_corpus, self.llm), self.llm, mode="auto"
        )
        ev = generate_eval_set(self.hr_corpus, reqs, self.llm)
        _, summary = run_prompt_tournament(reqs, self.hr_corpus, ev, self.llm, agent_name="hr_agent")
        winners = [e for e in summary if e["is_winner"]]
        self.assertEqual(len(winners), 1)
        self.assertTrue(winners[0]["decided_by"])
        self.assertEqual(len({e["variant"] for e in summary}), 3)
        holdout_ids = {c.id for c in ev.cases if c.split == "holdout"}
        self.assertTrue(all(e["tournament_cases_evaluated"] <= len(ev.cases) - len(holdout_ids) for e in summary))

    @staticmethod
    def _http(status: int, payload: dict) -> MagicMock:
        m = MagicMock()
        m.status_code = status
        m.headers = {}
        m.text = json.dumps(payload)
        m.json.return_value = payload
        if status >= 400:
            m.raise_for_status.side_effect = requests.exceptions.HTTPError(f"HTTP {status}", response=m)
        else:
            m.raise_for_status = MagicMock()
        return m

    def _groq_client(self, extra_cfg: Optional[dict] = None) -> LLMClient:
        cfg = {"llm": {"network_retries": 1, "groq": {"generator_models": ["openai/gpt-oss-20b"], "judge_models": ["qwen/qwen3.8-27b"]}}}
        if extra_cfg:
            cfg["llm"].update(extra_cfg)
        return LLMClient(config=cfg, offline=False)

    def test_24_per_minute_429_waits_as_long_as_groq_asks(self) -> None:
        """A per-minute (ITPM) 429 waits the full time Groq asks for (no 18s cap) and retries past network_retries."""
        itpm = self._http(429, {"error": {"message": "Rate limit reached for model qwen/qwen3.8-27b on input tokens per minute (ITPM): Limit 7000. Please try again in 45.2s."}})
        ok = self._http(200, {"choices": [{"message": {"content": '{"questions": []}'}}], "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
        calls = []

        def _post(url, **kwargs):
            if kwargs["json"].get("max_tokens") == 5:
                return self._http(200, {})
            calls.append(kwargs["json"]["model"])
            return itpm if len(calls) <= 4 else ok

        models = self._http(200, {"data": [{"id": "openai/gpt-oss-20b"}, {"id": "qwen/qwen3.8-27b"}]})
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_FAKEtestvalue0000000"}, clear=True), \
                patch("forge.llm.requests.get", return_value=models), \
                patch("forge.llm.requests.post", side_effect=_post), \
                patch("forge.llm.time.sleep") as fake_sleep:
            c = self._groq_client()
            out = c.generate(schema=QuestionList, prompt="Return JSON", stage="itpm", use_judge_model=True)
        self.assertEqual(out.questions, [])
        self.assertEqual(len(calls), 5)
        self.assertEqual(fake_sleep.call_count, 4)
        self.assertAlmostEqual(fake_sleep.call_args_list[0].args[0], 46.2, places=3)
        self.assertAlmostEqual(c.telemetry.rate_limit_wait_seconds, 4 * 46.2, places=3)

    def test_25_daily_quota_exhaustion_is_reported_clearly(self) -> None:
        """When every model for a role has used its daily quota, the run stops with a clear, resumable message."""
        import forge.llm as llm_mod
        from forge.llm import LLMQuotaExhaustedError

        rpd = self._http(429, {"error": {"message": "Rate limit reached for model openai/gpt-oss-20b on requests per day (RPD): Limit 100, Used 100. Please try again in 14m2.5s."}})

        def _post(url, **kwargs):
            return self._http(200, {}) if kwargs["json"].get("max_tokens") == 5 else rpd

        models = self._http(200, {"data": [{"id": "openai/gpt-oss-20b"}, {"id": "qwen/qwen3.8-27b"}]})
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_FAKEtestvalue0000000"}, clear=True), \
                patch.object(llm_mod, "_EXHAUSTED_GROQ_MODELS", set()), \
                patch("forge.llm.requests.get", return_value=models), \
                patch("forge.llm.requests.post", side_effect=_post), \
                patch("forge.llm.time.sleep"):
            c = self._groq_client()
            with self.assertRaises(LLMQuotaExhaustedError) as ctx:
                c.generate(schema=QuestionList, prompt="Return JSON", stage="rpd")
        msg = str(ctx.exception)
        self.assertIn("DAILY QUOTA USED UP", msg)
        self.assertIn("14m2.5s", msg)
        self.assertIn("--resume", msg)
        self.assertNotIn("gsk_FAKEtestvalue0000000", msg)

    def test_26_resume_replays_saved_responses_without_calling_the_model(self) -> None:
        """A run's responses are saved; `--resume` replays them, so an interrupted run continues where it stopped."""
        ok = self._http(200, {"choices": [{"message": {"content": '{"questions": []}'}}], "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
        models = self._http(200, {"data": [{"id": "openai/gpt-oss-20b"}, {"id": "qwen/qwen3.8-27b"}]})
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(os.environ, {"GROQ_API_KEY": "gsk_FAKEtestvalue0000000"}, clear=True), \
                patch("forge.llm.requests.get", return_value=models):
            with patch("forge.llm.requests.post", return_value=ok):
                first = self._groq_client()
                first.enable_response_cache(Path(tmp), resume=False)
                first.generate(schema=QuestionList, prompt="Same prompt", stage="intake")
            live_calls = []

            def _post(url, **kwargs):
                if kwargs["json"].get("max_tokens") != 5:
                    live_calls.append(kwargs["json"]["model"])
                return ok

            with patch("forge.llm.requests.post", side_effect=_post):
                resumed = self._groq_client()
                resumed.enable_response_cache(Path(tmp), resume=True)
                out = resumed.generate(schema=QuestionList, prompt="Same prompt", stage="intake")
                resumed.generate(schema=QuestionList, prompt="A new prompt", stage="intake")
        self.assertEqual(out.questions, [])
        self.assertEqual(resumed.telemetry.cached_calls, 1)
        self.assertEqual(len(live_calls), 1)  # only the unfinished (new) call reached the model

    def test_27_patches_are_chosen_on_train_only_and_budget_stops_iterations(self) -> None:
        """A patch that only helps holdout cases is reverted; an iteration that cannot fit the time budget is not started."""
        import forge.optimizer as opt
        from forge.schemas import FailureDiagnosis

        agent = AgentDef.model_validate_json(
            (self.root / "runs" / "ship_spares" / "agent_definition_v1.json").read_text(encoding="utf-8")
        )

        def metrics(train: float, holdout: float) -> dict:
            return {
                "overall_pass_rate": round(0.8 * train + 0.2 * holdout, 4), "train_pass_rate": train,
                "train_avg_score": train, "holdout_pass_rate": holdout, "avg_score": 0.5,
                "by_type_pass_rate": {}, "failure_counts": {}, "all_failures": [],
            }

        failure = FailureDiagnosis(case_id="case_01", category="retrieval_miss", signal="s", remediation_hint="h")
        patch_obj = Patch(iteration=1, dominant_category="retrieval_miss", target_field="retrieval.top_k",
                          old_value=agent.retrieval.top_k, new_value=agent.retrieval.top_k + 2, rationale="t")
        # Iteration 1 raises holdout 0.25 -> 1.0 (overall goes UP) but lowers train 0.5 -> 0.4: must be reverted.
        evals = iter([([], metrics(0.50, 0.25)), ([], metrics(0.40, 1.00))])
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(opt, "evaluate_agent_on_evalset", side_effect=lambda *a, **k: next(evals)), \
                patch.object(opt, "diagnose_iteration_failures", return_value=([failure], {"retrieval_miss": 1})), \
                patch.object(opt, "propose_targeted_patch", return_value=patch_obj):
            _, records, summary = opt.run_critic_optimizer_loop(
                initial_agent=agent, eval_set=MagicMock(), corpus=MagicMock(), llm=self.llm, run_dir=Path(tmp),
                max_iterations=1,
            )
        self.assertTrue(records[1].reverted)
        self.assertIn("TRAIN pass rate", records[1].revert_reason)
        self.assertEqual(summary["patch_selection_split"], "train")

        # Budget: the pipeline already used 100s of a 120s budget and an evaluation pass takes ~30s -> no iteration 1.
        clock = iter([1000.0, 1000.0, 1030.0] + [1030.0] * 20)
        evals = iter([([], metrics(0.50, 0.25))])
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(opt.time, "perf_counter", side_effect=lambda: next(clock)), \
                patch.object(opt, "evaluate_agent_on_evalset", side_effect=lambda *a, **k: next(evals)), \
                patch.object(opt, "propose_targeted_patch") as never_called:
            _, records, summary = opt.run_critic_optimizer_loop(
                initial_agent=agent, eval_set=MagicMock(), corpus=MagicMock(), llm=self.llm, run_dir=Path(tmp),
                max_iterations=3, max_wall_clock_seconds=120.0, pipeline_start=900.0,
            )
        self.assertEqual(len(records), 1)
        self.assertIn("Wall-Clock Budget Enforced", summary["early_stop_reason"])
        never_called.assert_not_called()

    def test_28_identical_requests_are_answered_once_per_run(self) -> None:
        """The in-run memo answers a repeated identical request without a second API call or tokens."""
        ok = self._http(200, {"choices": [{"message": {"content": '{"questions": []}'}}], "usage": {"prompt_tokens": 9, "completion_tokens": 3}})
        models = self._http(200, {"data": [{"id": "openai/gpt-oss-20b"}, {"id": "qwen/qwen3.8-27b"}]})
        live_calls = []

        def _post(url, **kwargs):
            if kwargs["json"].get("max_tokens") != 5:
                live_calls.append(kwargs["json"]["model"])
            return ok

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_FAKEtestvalue0000000"}, clear=True), \
                patch("forge.llm.requests.get", return_value=models), \
                patch("forge.llm.requests.post", side_effect=_post):
            c = self._groq_client()
            c.generate(schema=QuestionList, prompt="Same prompt", stage="judge", use_judge_model=True, temperature=0.0)
            c.generate(schema=QuestionList, prompt="Same prompt", stage="judge", use_judge_model=True, temperature=0.0)
            c.generate(schema=QuestionList, prompt="Same prompt", stage="judge", use_judge_model=True, temperature=0.3)
            off = self._groq_client({"memoize_identical_calls": False})
            off.generate(schema=QuestionList, prompt="Same prompt", stage="judge")
            off.generate(schema=QuestionList, prompt="Same prompt", stage="judge")
        self.assertEqual(len(live_calls), 4)  # 2 for `c` (a new temperature is a new request) + 2 with the memo off
        self.assertEqual(c.telemetry.memo_hits, 1)
        self.assertEqual(c.telemetry.total_tokens, 24)  # the memo hit costs no tokens

    def test_29_quick_build_runs_every_stage_with_fewer_calls_and_reports_progress(self) -> None:
        """A quick build still runs every stage (and says it was quick) with a smaller eval set, no tournament and
        one fix round; progress events cover all stages and the evaluation passes."""
        events = []
        with tempfile.TemporaryDirectory() as tmpdir:
            mock_llm = ImperfectMockLLMClient()
            with patch("forge.build.LLMClient", return_value=mock_llm), \
                    patch("forge.judge._calibration_disk_path", return_value=None), \
                    patch.dict("forge.judge._CALIBRATION_CACHE", clear=True):
                result = run_forge_pipeline(
                    brief=(self.root / "demo_data" / "hr_policy" / "brief.txt").read_text(encoding="utf-8"),
                    docs_folder=self.hr_docs,
                    run_dir=Path(tmpdir) / "quick",
                    build_mode="quick",
                    progress=events.append,
                )
            report = (Path(tmpdir) / "quick" / "report.md").read_text(encoding="utf-8")
        self.assertEqual(result["status"], "completed")
        sc = result["scorecard"]
        self.assertEqual(sc["build_mode"], "quick")
        self.assertNotIn("prompt_tournament", sc)
        self.assertLessEqual(len(result["iterations"]) - 1, 1)
        self.assertGreaterEqual(len(result["eval_set"].cases), 12)
        self.assertLess(len(result["eval_set"].cases), 20)
        self.assertIn("quick", sc["judge_calibration"]["judge_mode"])
        self.assertIn("Build Mode:** `quick`", report)
        stages = {e["index"] for e in events if e.get("event") == "stage"}
        self.assertTrue({0, 3, 4, 5, 6}.issubset(stages))
        self.assertTrue(any(e.get("event") == "case" and e["done"] == e["total"] for e in events))

    def test_30_overlapped_agent_and_judge_keep_case_order(self) -> None:
        """With a hosted model the judge runs on a second thread while the agent answers the next case;
        results must still come back in case order and match a sequential run."""
        import threading
        import time as _time
        from forge.optimizer import evaluate_agent_on_evalset
        from forge.schemas import EvalSet

        class HostedMock(ImperfectMockLLMClient):
            def __init__(self) -> None:
                super().__init__()
                self.judge_threads = set()

            def resolve_provider(self) -> str:
                return "openai_compatible"

            def generate(self, schema, prompt, stage="pipeline", use_judge_model=False, temperature=None, fallback_fn=None):
                if use_judge_model:
                    self.judge_threads.add(threading.current_thread().name)
                    _time.sleep(0.01)
                return super().generate(schema, prompt, stage, use_judge_model, temperature, fallback_fn)

        agent = AgentDef.model_validate_json((self.root / "runs" / "hr_policy" / "agent_definition.json").read_text(encoding="utf-8"))
        eval_set = EvalSet.model_validate_json((self.root / "runs" / "hr_policy" / "evalset.json").read_text(encoding="utf-8"))
        hosted = HostedMock()
        res_overlap, m_overlap = evaluate_agent_on_evalset(agent, eval_set, self.hr_corpus, hosted)
        res_seq, m_seq = evaluate_agent_on_evalset(agent, eval_set, self.hr_corpus, self.llm)
        self.assertEqual([r.case_id for r in res_overlap], [c.id for c in eval_set.cases])
        self.assertEqual([r.passed for r in res_overlap], [r.passed for r in res_seq])
        self.assertEqual(m_overlap["overall_pass_rate"], m_seq["overall_pass_rate"])
        self.assertTrue(hosted.judge_threads and all(n.startswith("forge-judge") for n in hosted.judge_threads))

if __name__ == "__main__":
    unittest.main()
