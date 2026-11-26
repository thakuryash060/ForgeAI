"""Phase 12 Stretch Goal: Streamlit Web UI (`app.py`) — Factory Pipeline Studio (with Editable Human Checkpoint) + Generic Agent Chat Runner + Inspector + Regression."""

from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st

from forge.build import prepare_intake_and_requirements, run_forge_pipeline, run_regression_mode
from forge.intake import save_requirements_artifacts
from forge.llm import LLMConnectionError
from forge.runner import GenericAgentRunner
from forge.schemas import AgentDef, Requirements, ToolNeedSpec

# Auto-load Streamlit Cloud Secrets into environment variables (works globally without committing keys)
for _sec_key in (
    "LLM_API_KEYS",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "FORGE_PROVIDER",
    "FORGE_MODEL",
    "FORGE_JUDGE_MODEL",
):
    try:
        if _sec_key in st.secrets and not os.environ.get(_sec_key):
            os.environ[_sec_key] = str(st.secrets[_sec_key])
    except Exception:
        pass

st.set_page_config(
    page_title="ForgeAI — The Agent That Builds Agents",
    page_icon="🛠️",
    layout="wide",
)

st.title("🛠️ ForgeAI — The Agent That Builds Agents")
st.caption(
    "Autonomous GenAI Factory: Intake Interviewer → Groundability Guard → Editable Human Checkpoint → "
    "Declarative Agent Generator → 20+ Case Eval Generator → Calibrated Hybrid Judge → 3-Iteration Surgical Critic–Optimizer Loop"
)

ROOT_DIR = Path(__file__).resolve().parent
RUNS_DIR = ROOT_DIR / "runs"
DEMO_DIR = ROOT_DIR / "demo_data"

tab_factory, tab_runner, tab_inspector, tab_regression = st.tabs(
    [
        "🏭 1. Factory Build Studio & Human Checkpoint",
        "💬 2. Generic Agent Chat Runner",
        "📊 3. Run Artifact & Scorecard Inspector",
        "🔄 4. Regression Mode Checker",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: Factory Build Studio (with Editable UI Human Checkpoint)
# ---------------------------------------------------------------------------
with tab_factory:
    st.subheader("Build & Self-Optimize an Agent from a One-Paragraph Brief")
    col1, col2 = st.columns([2, 1])

    with col1:
        preset = st.selectbox(
            "Load Demo Preset or Enter Custom Brief",
            [
                "Demo 1: Maritime Shore HR Policy Assistant (with Groundability Gap)",
                "Demo 2: Ship-Spares Procurement Assistant (CSV + Supplier PDFs)",
                "Mini-Demo 3: Deliberately Ungroundable Brief (Groundability Halt Test)",
                "Unseen Brief 1: Charterparty Legal FAQ (Markdown)",
                "Unseen Brief 2: Bunker Fuel Quality & Pricing (TXT + CSV)",
                "Unseen Brief 3: Artisanal Café Barista Handbook (Heading-less TXT)",
                "Unseen Brief 4: Cloud Webhook & Payments REST API Docs (MD + CSV)",
                "Custom Brief & Document Folder",
            ],
        )

        preset_map = {
            "Demo 1": ("hr_policy/brief.txt", "hr_policy/docs", "hr_policy"),
            "Demo 2": ("ship_spares/brief.txt", "ship_spares/docs", "ship_spares"),
            "Mini-Demo 3": ("hr_policy/bad_brief_ungroundable.txt", "hr_policy/docs", "groundability_halt_demo"),
            "Unseen Brief 1": ("mystery_charter_legal/brief.txt", "mystery_charter_legal/docs", "mystery_charter_legal"),
            "Unseen Brief 2": ("mystery_bunker_fuel/brief.txt", "mystery_bunker_fuel/docs", "mystery_bunker_fuel"),
            "Unseen Brief 3": ("unseen_cafe_handbook/brief.txt", "unseen_cafe_handbook/docs", "unseen_cafe_handbook"),
            "Unseen Brief 4": ("unseen_cloud_api_docs/brief.txt", "unseen_cloud_api_docs/docs", "unseen_cloud_api_docs"),
        }

        matched_key = next((k for k in preset_map if preset.startswith(k)), None)
        if matched_key:
            b_rel, d_rel, o_rel = preset_map[matched_key]
            b_path = DEMO_DIR / b_rel
            default_brief = b_path.read_text(encoding="utf-8") if b_path.exists() else ""
            default_docs = str(DEMO_DIR / d_rel)
            default_out = str(RUNS_DIR / o_rel)
        else:
            default_brief = "I need a domain assistant that answers questions strictly grounded in my document folder."
            default_docs = str(DEMO_DIR / "hr_policy" / "docs")
            default_out = str(RUNS_DIR / "custom_ui_run")

        brief_input = st.text_area("One-Paragraph Requester Brief", value=default_brief, height=110)

    with col2:
        docs_input = st.text_input("Document Folder Path", value=default_docs)
        out_input = st.text_input("Output Artifacts Directory", value=default_out)
        enable_tourney = st.checkbox("Enable Prompt Tournament (3 Candidates)", value=True)
        use_ui_checkpoint = st.checkbox(
            "Pause at Human Checkpoint (Edit Requirements in UI before Generation)",
            value=True,
        )
        selected_provider = st.selectbox(
            "LLM Provider",
            ["auto", "gemini", "openai_compatible", "ollama"],
            index=0,
            help="`auto` probes Gemini -> Groq/OpenAI -> Local Ollama at startup.",
        )
        offline_flag = st.checkbox(
            "Explicit Offline Mode (`--offline` rule-based engine)",
            value=False,
            help="Leave unchecked to require a live LLM (Gemini / Groq / OpenAI / Ollama). Check to run the deterministic rule engine.",
        )

    btn_col1, btn_col2 = st.columns(2)

    if use_ui_checkpoint:
        if btn_col1.button("🔍 Step 1: Run Groundability Guard & Intake (Pause at Human Checkpoint)", type="primary"):
            try:
                with st.spinner("Running Ingestion → Groundability Guard → Intake Interviewer..."):
                    _, groundability, reqs, _, _ = prepare_intake_and_requirements(
                        brief=brief_input,
                        docs_folder=docs_input,
                        run_dir=out_input,
                        mode="auto",
                        offline=offline_flag,
                        provider=selected_provider,
                    )
                st.session_state["checkpoint_reqs"] = reqs.model_dump()
                st.session_state["checkpoint_docs"] = docs_input
                st.session_state["checkpoint_out"] = out_input
                st.session_state["checkpoint_offline"] = offline_flag
                st.session_state["checkpoint_provider"] = selected_provider
                st.session_state["checkpoint_tourney"] = enable_tourney
            except LLMConnectionError as exc:
                st.error(f"🔌 **Live Model Unreachable:**\n\n{exc}")

        if "checkpoint_reqs" in st.session_state:
            cp_reqs = Requirements.model_validate(st.session_state["checkpoint_reqs"])
            st.markdown("---")
            st.subheader("🛑 Human Checkpoint — Review & Edit Requirements Before Agent Generation")
            if cp_reqs.groundability and cp_reqs.groundability.should_halt:
                st.error(f"🛑 {cp_reqs.groundability.halt_reason}")
                st.json(cp_reqs.groundability.model_dump())
            else:
                st.info(
                    "Edit the synthesized scope, tone, must-answer topics, must-refuse topics, or tool selections directly below, "
                    "then click **Approve & Build Agent**."
                )
                with st.form("human_checkpoint_form"):
                    ed_scope = st.text_area("Scope Boundary", value=cp_reqs.scope, height=75)
                    ed_col1, ed_col2 = st.columns(2)
                    ed_audience = ed_col1.text_input("Target Audience", value=cp_reqs.audience)
                    ed_tone = ed_col2.text_input("Tone & Persona", value=cp_reqs.tone)

                    ed_must_answer = st.text_area(
                        "Must-Answer Topics (one per line)",
                        value="\n".join(cp_reqs.must_answer_topics),
                        height=130,
                    )
                    ed_must_refuse = st.text_area(
                        "Must-Refuse Topics & Flagged Gaps (one per line)",
                        value="\n".join(cp_reqs.must_refuse_topics),
                        height=130,
                    )

                    st.markdown("**Attached Registry Tools (Check to Attach):**")
                    t_cols = st.columns(4)
                    current_tool_map = {t.tool_name: t for t in cp_reqs.needs_tools}
                    tool_names = ["csv_lookup", "calculator", "http_api", "current_date"]
                    updated_tool_specs = []
                    for idx, t_name in enumerate(tool_names):
                        existing_spec = current_tool_map.get(
                            t_name,
                            ToolNeedSpec(tool_name=t_name, needed=False, justification="Edited in UI Human Checkpoint."),  # type: ignore[arg-type]
                        )
                        checked = t_cols[idx].checkbox(f"`{t_name}`", value=existing_spec.needed, key=f"cp_tool_{t_name}")
                        updated_tool_specs.append(
                            ToolNeedSpec(
                                tool_name=t_name,  # type: ignore[arg-type]
                                needed=checked,
                                justification=existing_spec.justification,
                            )
                        )

                    approved_submit = st.form_submit_button("✅ Approve Edited Requirements & Build Agent", type="primary")

                if approved_submit:
                    cp_reqs.scope = ed_scope.strip()
                    cp_reqs.audience = ed_audience.strip()
                    cp_reqs.tone = ed_tone.strip()
                    cp_reqs.must_answer_topics = [ln.strip() for ln in ed_must_answer.splitlines() if ln.strip()]
                    cp_reqs.must_refuse_topics = [ln.strip() for ln in ed_must_refuse.splitlines() if ln.strip()]
                    cp_reqs.needs_tools = updated_tool_specs
                    save_requirements_artifacts(cp_reqs, Path(st.session_state["checkpoint_out"]))
                    st.session_state["checkpoint_reqs"] = cp_reqs.model_dump()

                    try:
                        with st.spinner("Running Eval Generator → Prompt Tournament → Critic–Optimizer Loop → Honest Report..."):
                            result = run_forge_pipeline(
                                brief=cp_reqs.brief,
                                docs_folder=st.session_state["checkpoint_docs"],
                                run_dir=st.session_state["checkpoint_out"],
                                mode="auto",
                                enable_tournament=st.session_state["checkpoint_tourney"],
                                approved_requirements=cp_reqs,
                                offline=st.session_state["checkpoint_offline"],
                                provider=st.session_state.get("checkpoint_provider", "auto"),
                            )
                        sc = result["scorecard"]
                        st.success(
                            f"✅ Built `{sc['agent_name']}` (v{sc['final_version']}) on `{sc['telemetry']['provider']}/{sc['telemetry']['model']}` | "
                            f"Pass Rate: {sc['initial_pass_rate']:.1%} → {sc['final_pass_rate']:.1%} | "
                            f"Judge Accuracy: {sc['judge_calibration']['judge_accuracy']:.1%}"
                        )
                        st.markdown(result["report_md"])
                    except LLMConnectionError as exc:
                        st.error(f"🔌 **Live Model Unreachable:**\n\n{exc}")
    else:
        if st.button("🚀 Run ForgeAI Factory Unattended", type="primary"):
            try:
                with st.spinner("Running Ingestion → Groundability Guard → Intake → Generator → Evals → Critic-Optimizer Loop..."):
                    result = run_forge_pipeline(
                        brief=brief_input,
                        docs_folder=docs_input,
                        run_dir=out_input,
                        mode="auto",
                        enable_tournament=enable_tourney,
                        offline=offline_flag,
                        provider=selected_provider,
                    )

                if result["status"] == "halted_by_groundability_guard":
                    st.error(f"🛑 {result['halt_reason']}")
                    st.json(result["groundability"].model_dump())
                else:
                    sc = result["scorecard"]
                    st.success(
                        f"✅ Built `{sc['agent_name']}` (v{sc['final_version']}) on `{sc['telemetry']['provider']}/{sc['telemetry']['model']}` | "
                        f"Pass Rate: {sc['initial_pass_rate']:.1%} → {sc['final_pass_rate']:.1%} | "
                        f"Judge Accuracy: {sc['judge_calibration']['judge_accuracy']:.1%}"
                    )
                    st.markdown(result["report_md"])
            except LLMConnectionError as exc:
                st.error(f"🔌 **Live Model Unreachable:**\n\n{exc}")

# ---------------------------------------------------------------------------
# TAB 2: Generic Agent Chat Runner
# ---------------------------------------------------------------------------
with tab_runner:
    st.subheader("Generic Chat Runtime — Load Any Produced `agent_definition.json`")
    available_defs = sorted(RUNS_DIR.glob("*/agent_definition.json")) if RUNS_DIR.exists() else []
    def_options = [str(p.relative_to(ROOT_DIR)) for p in available_defs]

    selected_def_rel = st.selectbox(
        "Select Generated Agent Definition",
        def_options if def_options else ["runs/hr_policy/agent_definition.json"],
    )
    selected_def_path = ROOT_DIR / selected_def_rel
    runner_provider = st.selectbox(
        "Chat LLM Provider",
        ["auto", "gemini", "openai_compatible", "ollama"],
        index=0,
        key="runner_provider_sel",
    )
    runner_offline = st.checkbox("Run Chat Turn in Offline Mode (`--offline`)", value=False)

    if selected_def_path.exists():
        agent_def = AgentDef.model_validate_json(selected_def_path.read_text(encoding="utf-8"))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Agent Name", agent_def.agent_name)
        c2.metric("Version", f"v{agent_def.version}")
        c3.metric("Attached Tools", ", ".join(agent_def.tools) if agent_def.tools else "None (Pure RAG)")
        c4.metric("Retrieval top_k / alpha", f"k={agent_def.retrieval.top_k} / α={agent_def.retrieval.hybrid_alpha}")

        with st.expander("View Compiled System Prompt & Retrieval Config"):
            st.code(agent_def.system_prompt, language="markdown")
            st.json(agent_def.retrieval.model_dump())

        user_query = st.text_input(
            "Ask the generated agent a question (try both in-scope questions and out-of-scope refusals like 'How do I file my US tax return?'):",
            value=(
                "How many days of paid annual leave do Band B1-B2 senior shore staff receive, and what is the carry-over limit?"
                if "hr" in agent_def.agent_name
                else "What is the unit price and supplier lead time for part SP-1001, and what is the total cost for 4 units?"
            ),
        )
        if st.button("Send Query"):
            try:
                runner = GenericAgentRunner.from_json_path(
                    selected_def_path, offline=runner_offline, provider=runner_provider
                )
                resp = runner.run_turn(user_query)
                if resp.refused:
                    st.warning(f"🛡️ **REFUSED** (Confidence: {resp.confidence:.2f})\n\n{resp.answer}")
                else:
                    st.info(f"✅ **GROUNDED ANSWER** (Confidence: {resp.confidence:.2f})\n\n{resp.answer}")
                    st.write("**Cited Sources:**", resp.sources)
                if resp.tool_calls:
                    st.write("**Executed Tool Calls:**")
                    for tc in resp.tool_calls:
                        st.code(f"{tc.tool_name}({tc.arguments}) -> {tc.result}")
                with st.expander("Full Output Contract JSON"):
                    st.json(resp.model_dump())
            except LLMConnectionError as exc:
                st.error(f"🔌 **Live Model Unreachable:**\n\n{exc}")
    else:
        st.warning("No `agent_definition.json` found yet. Run the factory in Tab 1 first.")

# ---------------------------------------------------------------------------
# TAB 3: Run Artifact & Scorecard Inspector
# ---------------------------------------------------------------------------
with tab_inspector:
    st.subheader("Inspect Committed Run Artifacts (`requirements`, `evalset`, `iterations`, `scorecard`, `report`)")
    run_folders = sorted([p.name for p in RUNS_DIR.iterdir() if p.is_dir()]) if RUNS_DIR.exists() else []
    chosen_run = st.selectbox("Select Run Directory", run_folders if run_folders else ["hr_policy"])
    r_path = RUNS_DIR / chosen_run

    if r_path.exists():
        report_file = r_path / "report.md"
        what_broke_file = r_path / "what_broke_report.md"
        scorecard_file = r_path / "scorecard.json"
        reg_json_file = r_path / "regression_report.json"
        reqs_file = r_path / "requirements.json"
        eval_file = r_path / "evalset.json"

        sub1, sub2, sub3, sub4 = st.tabs(["📄 Honest / Regression Report", "📈 Scorecard JSON", "📋 Requirements", "🧪 Frozen Eval Set"])
        with sub1:
            if report_file.exists():
                st.markdown(report_file.read_text(encoding="utf-8"))
            elif what_broke_file.exists():
                st.markdown(what_broke_file.read_text(encoding="utf-8"))
        with sub2:
            if scorecard_file.exists():
                st.json(json.loads(scorecard_file.read_text(encoding="utf-8")))
            elif reg_json_file.exists():
                st.json(json.loads(reg_json_file.read_text(encoding="utf-8")))
        with sub3:
            if reqs_file.exists():
                st.json(json.loads(reqs_file.read_text(encoding="utf-8")))
        with sub4:
            if eval_file.exists():
                st.json(json.loads(eval_file.read_text(encoding="utf-8")))

# ---------------------------------------------------------------------------
# TAB 4: Regression Mode Checker
# ---------------------------------------------------------------------------
with tab_regression:
    st.subheader("Stretch Goal: Regression Mode (Re-Run Frozen Eval Set After Documents Change)")
    reg_run = st.selectbox("Select Baseline Run for Regression Check", run_folders if run_folders else ["hr_policy"], key="reg_sel")
    reg_dir = RUNS_DIR / reg_run
    default_mod_docs = str(DEMO_DIR / "hr_policy_modified" / "docs") if (DEMO_DIR / "hr_policy_modified" / "docs").exists() else str(DEMO_DIR / "hr_policy" / "docs")
    new_docs_dir = st.text_input("Modified / Updated Document Folder Path", value=default_mod_docs)
    reg_offline = st.checkbox("Run Regression Check in Offline Mode (`--offline`)", value=False)
    if st.button("Run Regression Check"):
        if (reg_dir / "evalset.json").exists() and (reg_dir / "scorecard.json").exists():
            try:
                reg_res = run_regression_mode(
                    old_evalset_path=reg_dir / "evalset.json",
                    old_scorecard_path=reg_dir / "scorecard.json",
                    new_docs_folder=new_docs_dir,
                    agent_def_path=reg_dir / "agent_definition.json",
                    offline=reg_offline,
                )
                st.metric(
                    "Pass Rate Impact",
                    f"{reg_res['old_pass_rate']:.1%} → {reg_res['new_pass_rate']:.1%}",
                    f"{reg_res['pass_rate_delta']:+.1%} ({reg_res['newly_broken_count']} newly broken)",
                )
                st.json(reg_res)
            except LLMConnectionError as exc:
                st.error(f"🔌 **Live Model Unreachable:**\n\n{exc}")
        else:
            st.error("Selected run does not have `evalset.json` and `scorecard.json`.")
