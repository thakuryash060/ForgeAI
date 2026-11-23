"""Phase 12 Stretch Goal: Streamlit Web UI (`app.py`) — Factory Pipeline Studio + Generic Agent Chat Runner."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from forge.build import run_forge_pipeline, run_regression_mode
from forge.runner import GenericAgentRunner
from forge.schemas import AgentDef

st.set_page_config(
    page_title="ForgeAI — The Agent That Builds Agents",
    page_icon="🛠️",
    layout="wide",
)

st.title("🛠️ ForgeAI — The Agent That Builds Agents")
st.caption(
    "Autonomous GenAI Factory: Intake Interviewer → Groundability Guard → Declarative Agent Generator → "
    "20+ Case Eval Generator → Calibrated Hybrid Judge → 3-Iteration Surgical Critic–Optimizer Loop"
)

ROOT_DIR = Path(__file__).resolve().parent
RUNS_DIR = ROOT_DIR / "runs"
DEMO_DIR = ROOT_DIR / "demo_data"

tab_factory, tab_runner, tab_inspector, tab_regression = st.tabs(
    [
        "🏭 1. Factory Build Studio",
        "💬 2. Generic Agent Chat Runner",
        "📊 3. Run Artifact & Scorecard Inspector",
        "🔄 4. Regression Mode Checker",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: Factory Build Studio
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
                "Custom Brief & Document Folder",
            ],
        )

        if preset.startswith("Demo 1"):
            default_brief = (DEMO_DIR / "hr_policy" / "brief.txt").read_text(encoding="utf-8")
            default_docs = str(DEMO_DIR / "hr_policy" / "docs")
            default_out = str(RUNS_DIR / "hr_policy")
        elif preset.startswith("Demo 2"):
            default_brief = (DEMO_DIR / "ship_spares" / "brief.txt").read_text(encoding="utf-8")
            default_docs = str(DEMO_DIR / "ship_spares" / "docs")
            default_out = str(RUNS_DIR / "ship_spares")
        elif preset.startswith("Mini-Demo 3"):
            default_brief = (DEMO_DIR / "hr_policy" / "bad_brief_ungroundable.txt").read_text(encoding="utf-8")
            default_docs = str(DEMO_DIR / "hr_policy" / "docs")
            default_out = str(RUNS_DIR / "groundability_halt_demo")
        else:
            default_brief = "I need a domain assistant that answers questions strictly grounded in my document folder."
            default_docs = str(DEMO_DIR / "hr_policy" / "docs")
            default_out = str(RUNS_DIR / "custom_ui_run")

        brief_input = st.text_area("One-Paragraph Requester Brief", value=default_brief, height=110)

    with col2:
        docs_input = st.text_input("Document Folder Path", value=default_docs)
        out_input = st.text_input("Output Artifacts Directory", value=default_out)
        enable_tourney = st.checkbox("Enable Prompt Tournament (3 Candidates)", value=True)

    if st.button("🚀 Run ForgeAI Factory Unattended", type="primary"):
        with st.spinner("Running Ingestion → Groundability Guard → Intake → Generator → Evals → Critic-Optimizer Loop..."):
            result = run_forge_pipeline(
                brief=brief_input,
                docs_folder=docs_input,
                run_dir=out_input,
                mode="auto",
                enable_tournament=enable_tourney,
            )

        if result["status"] == "halted_by_groundability_guard":
            st.error(f"🛑 {result['halt_reason']}")
            st.json(result["groundability"].model_dump())
        else:
            sc = result["scorecard"]
            st.success(
                f"✅ Built `{sc['agent_name']}` (v{sc['final_version']}) | "
                f"Pass Rate: {sc['initial_pass_rate']:.1%} → {sc['final_pass_rate']:.1%} | "
                f"Judge Calibration: {sc['judge_calibration']['judge_accuracy']:.1%}"
            )
            st.markdown(result["report_md"])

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
            "Ask the generated agent a question (try both in-scope questions and out-of-scope refusals):",
            value=(
                "How many days of paid annual leave do Band B1-B2 senior shore staff receive, and what is the carry-over limit?"
                if "hr" in agent_def.agent_name
                else "What is the unit price and supplier lead time for part SP-1001, and what is the total cost for 4 units?"
            ),
        )
        if st.button("Send Query"):
            runner = GenericAgentRunner.from_json_path(selected_def_path)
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
        scorecard_file = r_path / "scorecard.json"
        reqs_file = r_path / "requirements.json"
        eval_file = r_path / "evalset.json"

        sub1, sub2, sub3, sub4 = st.tabs(["📄 Honest Report", "📈 Scorecard JSON", "📋 Requirements", "🧪 Frozen Eval Set"])
        with sub1:
            if report_file.exists():
                st.markdown(report_file.read_text(encoding="utf-8"))
        with sub2:
            if scorecard_file.exists():
                st.json(json.loads(scorecard_file.read_text(encoding="utf-8")))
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
    new_docs_dir = st.text_input("Modified / Updated Document Folder Path", value=str(DEMO_DIR / "hr_policy" / "docs"))
    if st.button("Run Regression Check"):
        if (reg_dir / "evalset.json").exists() and (reg_dir / "scorecard.json").exists():
            reg_res = run_regression_mode(
                old_evalset_path=reg_dir / "evalset.json",
                old_scorecard_path=reg_dir / "scorecard.json",
                new_docs_folder=new_docs_dir,
                agent_def_path=reg_dir / "agent_definition.json",
            )
            st.json(reg_res)
        else:
            st.error("Selected run does not have `evalset.json` and `scorecard.json`.")
