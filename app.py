"""Phase 12 Stretch Goal: Streamlit Web UI (`app.py`) — Factory Pipeline Studio (with Editable Human Checkpoint) + Generic Agent Chat Runner + Inspector + Regression."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

import pandas as pd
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
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT_DIR = Path(__file__).resolve().parent
RUNS_DIR = ROOT_DIR / "runs"
DEMO_DIR = ROOT_DIR / "demo_data"

# ---------------------------------------------------------------------------
# Custom Styling (balanced cards, compact header, proportioned buttons & tabs)
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
    .block-container {
        padding-top: 1.1rem !important;
        padding-bottom: 2.2rem !important;
        max-width: 1280px !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
        height: 2.2rem !important;
    }
    .forge-hero {
        background: linear-gradient(135deg, rgba(99, 102, 241, 0.16) 0%, rgba(16, 185, 129, 0.08) 60%, rgba(17, 24, 39, 0.92) 100%);
        border: 1px solid rgba(99, 102, 241, 0.32);
        border-left: 4px solid #6366F1;
        border-radius: 14px;
        padding: 1.05rem 1.4rem;
        margin-bottom: 0.9rem;
        display: flex;
        flex-direction: column;
        gap: 0.45rem;
    }
    .forge-hero-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.5rem;
    }
    .forge-hero-title {
        font-size: 1.55rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #F8FAFC;
        margin: 0;
        line-height: 1.2;
    }
    .forge-hero-sub {
        font-size: 0.9rem;
        color: #CBD5E1;
        margin: 0;
        line-height: 1.4;
    }
    .forge-pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.4rem;
        align-items: center;
    }
    .forge-pill {
        display: inline-flex;
        align-items: center;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        border: 1px solid rgba(148, 163, 184, 0.25);
        background: rgba(15, 23, 42, 0.75);
        color: #E2E8F0;
    }
    .forge-pill-accent {
        border-color: rgba(99, 102, 241, 0.55);
        background: rgba(99, 102, 241, 0.2);
        color: #C7D2FE;
    }
    .forge-pill-ok {
        border-color: rgba(16, 185, 129, 0.5);
        background: rgba(16, 185, 129, 0.16);
        color: #6EE7B7;
    }
    .forge-pill-warn {
        border-color: rgba(245, 158, 11, 0.5);
        background: rgba(245, 158, 11, 0.16);
        color: #FCD34D;
    }
    .forge-pill-err {
        border-color: rgba(239, 68, 68, 0.5);
        background: rgba(239, 68, 68, 0.16);
        color: #FCA5A5;
    }
    .forge-step-strip {
        display: flex;
        align-items: center;
        gap: 0.55rem;
        background: rgba(17, 24, 39, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 10px;
        padding: 0.5rem 0.85rem;
        margin: 0.25rem 0 0.9rem 0;
        flex-wrap: wrap;
    }
    .forge-step-chip {
        padding: 0.28rem 0.75rem;
        border-radius: 8px;
        font-size: 0.82rem;
        font-weight: 600;
        color: #94A3B8;
        background: rgba(15, 23, 42, 0.6);
        border: 1px solid rgba(148, 163, 184, 0.16);
    }
    .forge-step-chip-active {
        color: #E0E7FF;
        background: rgba(99, 102, 241, 0.22);
        border-color: rgba(99, 102, 241, 0.65);
    }
    .forge-step-chip-done {
        color: #A7F3D0;
        background: rgba(16, 185, 129, 0.16);
        border-color: rgba(16, 185, 129, 0.55);
    }
    .forge-step-arrow {
        color: #475569;
        font-size: 0.85rem;
        font-weight: 700;
    }
    [data-baseweb="tab-list"] {
        gap: 0.5rem;
        background: rgba(17, 24, 39, 0.85);
        padding: 0.4rem;
        border-radius: 12px;
        border: 1px solid rgba(148, 163, 184, 0.18);
        margin-bottom: 0.5rem;
    }
    [data-baseweb="tab"] {
        border-radius: 8px !important;
        padding: 0.55rem 1.25rem !important;
        font-size: 0.92rem !important;
        font-weight: 600 !important;
        flex: 1 1 auto;
        justify-content: center;
    }
    [aria-selected="true"][data-baseweb="tab"] {
        background: rgba(99, 102, 241, 0.26) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(99, 102, 241, 0.55) !important;
    }
    div.stButton > button[kind="primary"],
    div.stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(135deg, #6366F1 0%, #4F46E5 100%) !important;
        border: 1px solid rgba(129, 140, 248, 0.5) !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        padding: 0.55rem 1.25rem !important;
        min-height: 2.75rem !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25) !important;
    }
    div.stButton > button[kind="secondary"] {
        border-radius: 10px !important;
        font-weight: 600 !important;
        min-height: 2.75rem !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.5rem !important;
        font-weight: 700 !important;
    }
</style>
""",
    unsafe_allow_html=True,
)


def _has_env_or_secret(*keys: str) -> bool:
    for key in keys:
        if os.environ.get(key, "").strip():
            return True
    return False


def _resolve_workspace_path(path_str: str) -> Path:
    p = Path(path_str.strip())
    return p if p.is_absolute() else (ROOT_DIR / p)


def _folder_doc_stats(folder_str: str) -> str:
    folder = _resolve_workspace_path(folder_str)
    if not folder.exists() or not folder.is_dir():
        return "Folder not created yet"
    files = [p for p in folder.rglob("*") if p.is_file() and not p.name.startswith(".")]
    exts = sorted({p.suffix.lower() or "no-ext" for p in files})
    return f"{len(files)} file(s) ({', '.join(exts) if exts else 'empty'})"


def _build_progress_hook(status_box: Any) -> Tuple[Callable[[Dict[str, Any]], None], Callable[[], None]]:
    """Live build progress for `run_forge_pipeline(progress=...)`: current stage, cases done in the current
    evaluation pass, model calls made, and any wait for the provider's per-minute rate limit.
    Events can come from the judge thread; Streamlit elements are only updated from the script's own thread."""
    bar = status_box.progress(0.0, text="Starting...")
    line = status_box.empty()
    state: Dict[str, Any] = {
        "stage": "Starting", "index": 0, "total": 6, "case_label": "", "done": 0, "cases": 0,
        "calls": 0, "judge_calls": 0, "wait": "", "t0": time.perf_counter(),
    }
    script_thread = threading.current_thread()  # Streamlit runs each script run on its own (non-main) thread

    def _render() -> None:
        if threading.current_thread() is not script_thread:
            return
        frac = state["index"] / max(1, state["total"])
        if state["cases"]:
            frac += (state["done"] / state["cases"]) / max(1, state["total"])
        elapsed = time.perf_counter() - state["t0"]
        bar.progress(min(1.0, frac), text=f"Stage {state['index']}/{state['total']}: {state['stage']}")
        parts = [f"⏱ {elapsed:.0f}s", f"{state['calls']} agent/generator calls", f"{state['judge_calls']} judge calls"]
        if state["case_label"] and state["cases"]:
            parts.insert(1, f"{state['case_label']}: {state['done']}/{state['cases']} cases")
        if state["wait"]:
            parts.append(state["wait"])
        line.caption(" · ".join(parts))

    def hook(event: Dict[str, Any]) -> None:
        kind = event.get("event")
        if kind == "stage":
            state.update(stage=event.get("label", ""), index=int(event.get("index", 0)), total=int(event.get("total", 6)))
            state.update(case_label="", done=0, cases=0)
            status_box.update(label=f"Building agent: {state['stage']}...", expanded=True)
        elif kind == "case":
            state.update(case_label=event.get("label", ""), done=int(event.get("done", 0)), cases=int(event.get("total", 0)))
        elif kind == "llm_call":
            state["judge_calls" if event.get("judge") else "calls"] += 1
            state["wait"] = ""
        elif kind == "rate_limit_wait":
            state["wait"] = f"⏳ waiting {float(event.get('seconds', 0)):.0f}s for the provider's per-minute limit ({event.get('model', '')})"
        _render()

    def finish() -> None:
        bar.progress(1.0, text="Done")
        state["wait"] = ""
        _render()

    return hook, finish


def _render_build_result(result: Dict[str, Any]) -> None:
    """Render structured KPI cards, iteration chart, and honest engineering report after factory build."""
    if result.get("status") == "halted_by_groundability_guard":
        st.error(f"**Halted by Groundability Guard:** {result.get('halt_reason', 'Insufficient document coverage.')}")
        gr = result.get("groundability")
        if gr is not None:
            gr_data = gr.model_dump() if hasattr(gr, "model_dump") else dict(gr)
            with st.container(border=True):
                c1, c2, c3 = st.columns(3)
                c1.metric("Unsupported Ratio", f"{gr_data.get('unsupported_ratio', 1.0):.0%}")
                c2.metric("Gaps Flagged", len(gr_data.get("flagged_gaps", [])))
                c3.metric("Should Halt", "Yes" if gr_data.get("should_halt") else "No")
                with st.expander("Full Groundability Report JSON"):
                    st.json(gr_data)
        return

    sc = result["scorecard"]
    tel = sc.get("telemetry", {})
    jc = sc.get("judge_calibration", {})
    init_p = float(sc.get("initial_pass_rate", 0.0))
    final_p = float(sc.get("final_pass_rate", 0.0))
    delta_p = final_p - init_p

    st.success(
        f"Built **{sc.get('agent_name', 'agent')}** (`v{sc.get('final_version', '?')}`) "
        f"on `{tel.get('provider', 'unknown')}/{tel.get('model', 'unknown')}`"
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1.container(border=True):
        st.metric("Final Pass Rate", f"{final_p:.1%}", f"{delta_p:+.1%} vs Iter 0 ({init_p:.1%})")
    with k2.container(border=True):
        st.metric(
            "Train / Holdout",
            f"{sc.get('final_train_pass_rate', 0.0):.1%} / {sc.get('final_holdout_pass_rate', 0.0):.1%}",
            f"Gap: {sc.get('train_holdout_gap', 0.0):+.1%}",
        )
    with k3.container(border=True):
        hl = jc.get("human_labeled_benchmark", {})
        hl_acc = hl.get("human_agreement_accuracy")
        hl_label = f"Human Bench: {hl_acc:.1%}" if isinstance(hl_acc, (int, float)) else "Calibrated Judge"
        st.metric("Judge Accuracy", f"{jc.get('judge_accuracy', 0.0):.1%}", hl_label)
    with k4.container(border=True):
        st.metric(
            "Tokens & Wall Clock",
            f"{tel.get('total_tokens', 0):,}",
            f"{tel.get('pipeline_wall_clock_seconds', 0.0):.1f}s | {tel.get('total_calls', 0)} calls",
        )

    iters = sc.get("iterations_summary", [])
    if iters:
        with st.container(border=True):
            st.markdown("**Optimization Progression (`Iter 0` → `Final`)**")
            chart_df = pd.DataFrame(
                [
                    {
                        "Iteration": f"Iter {it.get('iteration', i)} (v{it.get('agent_version', '?')})",
                        "Overall": round(float(it.get("overall_pass_rate", 0.0)) * 100, 1),
                        "Train": round(float(it.get("train_pass_rate", 0.0)) * 100, 1),
                        "Holdout": round(float(it.get("holdout_pass_rate", 0.0)) * 100, 1),
                    }
                    for i, it in enumerate(iters)
                ]
            ).set_index("Iteration")
            st.line_chart(chart_df, height=220)

    with st.expander("Full Honest Engineering Report (`report.md`)", expanded=True):
        st.markdown(result.get("report_md", "_No report generated._"))


def _execute_chat_turn(
    def_path: Path,
    def_key: str,
    query: str,
    provider: str,
    offline: bool,
) -> None:
    """Run one turn against GenericAgentRunner and append both messages into session chat history."""
    history: List[Dict[str, Any]] = st.session_state["chat_histories"].setdefault(def_key, [])
    history.append({"role": "user", "content": query})
    try:
        runner = GenericAgentRunner.from_json_path(def_path, offline=offline, provider=provider)
        resp = runner.run_turn(query)
        history.append({"role": "assistant", "contract": resp.model_dump()})
    except LLMConnectionError as exc:
        history.append({"role": "assistant", "error": str(exc)})


# ---------------------------------------------------------------------------
# Sidebar — Global Runtime Controls & Workspace Telemetry
# ---------------------------------------------------------------------------
available_defs = sorted(RUNS_DIR.glob("*/agent_definition.json")) if RUNS_DIR.exists() else []
def_options = [str(p.relative_to(ROOT_DIR)).replace("\\", "/") for p in available_defs]
run_folders = sorted([p.name for p in RUNS_DIR.iterdir() if p.is_dir()]) if RUNS_DIR.exists() else []

with st.sidebar:
    st.markdown("### ⚡ ForgeAI Runtime")
    st.caption("Global LLM router & execution mode for Factory, Chat, and Regression.")

    selected_provider = st.selectbox(
        "LLM Provider",
        ["auto", "openai_compatible", "gemini", "ollama"],
        index=0,
        help="`auto` probes Groq (`openai_compatible`) -> Gemini -> Local Ollama at startup.",
    )
    offline_flag = st.toggle(
        "Offline Rule Engine (`--offline`)",
        value=False,
        help="Off = require a live LLM. On = deterministic offline fallback engine.",
    )

    st.divider()
    st.markdown("**Credentials & Workspace**")
    has_gemini = _has_env_or_secret("GEMINI_API_KEY", "GOOGLE_API_KEY", "LLM_API_KEYS")
    has_groq = _has_env_or_secret("GROQ_API_KEY", "OPENAI_API_KEY")
    st.markdown(
        f"""
        <div class="forge-pill-row" style="margin-top:0.35rem;">
          <span class="forge-pill {'forge-pill-ok' if has_gemini else 'forge-pill-warn'}">
            Gemini {'Ready' if has_gemini else 'Not Set'}
          </span>
          <span class="forge-pill {'forge-pill-ok' if has_groq else 'forge-pill-warn'}">
            Groq/OpenAI {'Ready' if has_groq else 'Not Set'}
          </span>
          <span class="forge-pill forge-pill-accent">
            {len(available_defs)} Agent(s)
          </span>
          <span class="forge-pill">
            {len(run_folders)} Run(s)
          </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "checkpoint_reqs" in st.session_state or "last_build_result" in st.session_state:
        st.divider()
        if st.button("Reset Current Build Session", use_container_width=True):
            st.session_state.pop("checkpoint_reqs", None)
            st.session_state.pop("last_build_result", None)
            st.rerun()

# ---------------------------------------------------------------------------
# Compact Hero Header
# ---------------------------------------------------------------------------
mode_label = "Offline Rule Engine" if offline_flag else f"Live Model ({selected_provider})"
mode_cls = "forge-pill-warn" if offline_flag else "forge-pill-ok"
st.markdown(
    f"""
<div class="forge-hero">
  <div class="forge-hero-top">
    <div class="forge-hero-title">⚡ ForgeAI — Autonomous Agent Factory</div>
    <div class="forge-pill-row">
      <span class="forge-pill {mode_cls}">Runtime: {mode_label}</span>
      <span class="forge-pill forge-pill-accent">Guard → Intake → Tournament → 3-Iter Loop</span>
    </div>
  </div>
  <div class="forge-hero-sub">
    Turn a one-paragraph brief and a folder of raw documents into a grounded, evaluated, self-optimized domain agent — with explicit abstention, tool routing, and regression checks.
  </div>
</div>
""",
    unsafe_allow_html=True,
)

tab_factory, tab_runner, tab_inspector, tab_regression = st.tabs(
    [
        "🏭 Factory Studio",
        "💬 Agent Chat",
        "📊 Run Inspector",
        "🔄 Regression Mode",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: Factory Build Studio (with Editable UI Human Checkpoint)
# ---------------------------------------------------------------------------
with tab_factory:
    has_cp = "checkpoint_reqs" in st.session_state
    has_build = "last_build_result" in st.session_state
    s1_cls = "forge-step-chip forge-step-chip-done" if has_cp else "forge-step-chip forge-step-chip-active"
    s2_cls = "forge-step-chip forge-step-chip-done" if has_build else ("forge-step-chip forge-step-chip-active" if has_cp else "forge-step-chip")
    s3_cls = "forge-step-chip forge-step-chip-done" if has_build else "forge-step-chip"

    st.markdown(
        f"""
        <div class="forge-step-strip">
          <span class="{s1_cls}">① Guard & Intake Interviewer</span>
          <span class="forge-step-arrow">➔</span>
          <span class="{s2_cls}">② Editable Human Checkpoint</span>
          <span class="forge-step-arrow">➔</span>
          <span class="{s3_cls}">③ Build, Eval & Optimize</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.35, 1.0], gap="medium")

    preset_map = {
        "Demo 1": ("hr_policy/brief.txt", "demo_data/hr_policy/docs", "runs/hr_policy"),
        "Demo 2": ("ship_spares/brief.txt", "demo_data/ship_spares/docs", "runs/ship_spares"),
        "Mini-Demo 3": ("hr_policy/bad_brief_ungroundable.txt", "demo_data/hr_policy/docs", "runs/groundability_halt_demo"),
    }

    with col_left:
        with st.container(border=True):
            st.markdown("##### 1. Requester Brief & Domain Preset")
            preset = st.selectbox(
                "Load Demo Preset or Enter Custom Brief",
                [
                    "Demo 1: Maritime Shore HR Policy Assistant (with Groundability Gap)",
                    "Demo 2: Ship-Spares Procurement Assistant (CSV + Supplier PDFs)",
                    "Mini-Demo 3: Deliberately Ungroundable Brief (Groundability Halt Test)",
                    "Custom Brief & Document Folder",
                ],
            )
            matched_key = next((k for k in preset_map if preset.startswith(k)), None)
            if matched_key:
                b_rel, default_docs, default_out = preset_map[matched_key]
                b_path = DEMO_DIR / b_rel
                default_brief = b_path.read_text(encoding="utf-8").strip() if b_path.exists() else ""
            else:
                default_brief = "I need a domain assistant that answers questions strictly grounded in my document folder."
                default_docs = "demo_data/hr_policy/docs"
                default_out = "runs/custom_ui_run"

            brief_input = st.text_area(
                "One-Paragraph Requester Brief",
                value=default_brief,
                height=175,
                placeholder="Describe what the assistant should answer, its target users, and any tools or policies it should follow...",
            )

    with col_right:
        with st.container(border=True):
            st.markdown("##### 2. Corpus & Pipeline Options")

            uploaded_docs = st.file_uploader(
                "Optional: Upload Custom Documents (`.pdf`, `.csv`, `.md`, `.txt`)",
                type=["pdf", "csv", "md", "txt"],
                accept_multiple_files=True,
                help="Upload files to create a custom document folder automatically, or use the folder path below.",
            )
            if uploaded_docs:
                upload_target = RUNS_DIR / "custom_uploaded_docs"
                upload_target.mkdir(parents=True, exist_ok=True)
                current_names = {uf.name for uf in uploaded_docs}
                for stale in upload_target.iterdir():
                    if stale.is_file() and stale.name not in current_names:
                        try:
                            stale.unlink()
                        except Exception:
                            pass
                for uf in uploaded_docs:
                    (upload_target / uf.name).write_bytes(uf.getvalue())
                default_docs = "runs/custom_uploaded_docs"

            p_col1, p_col2 = st.columns(2)
            docs_input = p_col1.text_input("Document Folder Path", value=default_docs)
            out_input = p_col2.text_input("Output Run Directory", value=default_out)
            st.caption(f"📂 Active corpus: `{_folder_doc_stats(docs_input)}`")

            quick_build = st.toggle(
                "⚡ Quick demo build (about 3-5 min on Groq free tier)",
                value=True,
                help=(
                    "Quick: 12 eval cases, no prompt tournament, 1 fix-loop round, stored or deterministic judge "
                    "calibration. Every stage still runs and the report says it was a quick build. "
                    "Turn off for the full build (>= 20 cases, tournament, up to 3 fix rounds), which takes "
                    "roughly 10-20 min on the Groq free tier because of its per-minute token limits."
                ),
            )
            opt_c1, opt_c2 = st.columns(2)
            enable_tourney = opt_c1.checkbox("3x Prompt Tournament", value=True, disabled=quick_build)
            use_ui_checkpoint = opt_c2.checkbox("Pause at Human Checkpoint", value=True)

    resolved_docs_path = str(_resolve_workspace_path(docs_input))
    resolved_out_path = str(_resolve_workspace_path(out_input))

    act_col1, act_col2, _ = st.columns([1.6, 0.9, 1.5])
    if use_ui_checkpoint:
        run_step1 = act_col1.button(
            "🔍 Step 1: Run Groundability Guard & Intake",
            type="primary",
            use_container_width=True,
        )
        if has_cp and act_col2.button("↺ Clear Checkpoint", use_container_width=True):
            st.session_state.pop("checkpoint_reqs", None)
            st.session_state.pop("last_build_result", None)
            st.rerun()

        if run_step1:
            try:
                with st.spinner("Running Ingestion -> Groundability Guard -> Intake Interviewer..."):
                    _, groundability, reqs, _, _ = prepare_intake_and_requirements(
                        brief=brief_input,
                        docs_folder=resolved_docs_path,
                        run_dir=resolved_out_path,
                        mode="auto",
                        offline=offline_flag,
                        provider=selected_provider,
                    )
                st.session_state["checkpoint_reqs"] = reqs.model_dump()
                st.session_state["checkpoint_docs"] = resolved_docs_path
                st.session_state["checkpoint_out"] = resolved_out_path
                st.session_state["checkpoint_tourney"] = enable_tourney
                st.session_state.pop("last_build_result", None)
                st.rerun()
            except LLMConnectionError as exc:
                st.error(f"**Live Model Unreachable:**\n\n{exc}")

        if "checkpoint_reqs" in st.session_state:
            cp_reqs = Requirements.model_validate(st.session_state["checkpoint_reqs"])
            with st.container(border=True):
                st.markdown("##### 🛑 Step 2: Human Checkpoint — Review & Edit Requirements")
                if cp_reqs.groundability and cp_reqs.groundability.should_halt:
                    st.error(f"**Halted by Groundability Guard:** {cp_reqs.groundability.halt_reason}")
                    st.json(cp_reqs.groundability.model_dump())
                else:
                    if cp_reqs.groundability:
                        gr_obj = cp_reqs.groundability
                        st.caption(
                            f"Groundability Audit: **{gr_obj.supported_count} supported**, "
                            f"**{gr_obj.partial_count} partial**, **{gr_obj.unsupported_count} unsupported** "
                            f"(Flagged gaps: {len(gr_obj.flagged_gaps)})"
                        )
                    st.info(
                        "Edit the synthesized scope, persona, must-answer/must-refuse topics, or attached tools below, "
                        "then click **Approve Edited Requirements & Build Agent**."
                    )
                    with st.form("human_checkpoint_form"):
                        ed_scope = st.text_area("Scope Boundary", value=cp_reqs.scope, height=75)
                        ed_col1, ed_col2 = st.columns(2)
                        ed_audience = ed_col1.text_input("Target Audience", value=cp_reqs.audience)
                        ed_tone = ed_col2.text_input("Tone & Persona", value=cp_reqs.tone)

                        ed_c1, ed_c2 = st.columns(2)
                        ed_must_answer = ed_c1.text_area(
                            "Must-Answer Topics (one per line)",
                            value="\n".join(cp_reqs.must_answer_topics),
                            height=130,
                        )
                        ed_must_refuse = ed_c2.text_area(
                            "Must-Refuse Topics & Flagged Gaps (one per line)",
                            value="\n".join(cp_reqs.must_refuse_topics),
                            height=130,
                        )

                        st.markdown("**Attached Registry Tools (Check to Attach)**")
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

                        approved_submit = st.form_submit_button(
                            "✅ Step 3: Approve Edited Requirements & Build Agent",
                            type="primary",
                        )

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
                            with st.status(
                                f"Building agent ({'quick demo' if quick_build else 'full'} build)...", expanded=True
                            ) as build_status:
                                progress_hook, progress_done = _build_progress_hook(build_status)
                                result = run_forge_pipeline(
                                    brief=cp_reqs.brief,
                                    docs_folder=st.session_state["checkpoint_docs"],
                                    run_dir=st.session_state["checkpoint_out"],
                                    mode="auto",
                                    enable_tournament=enable_tourney and not quick_build,
                                    approved_requirements=cp_reqs,
                                    offline=offline_flag,
                                    provider=selected_provider,
                                    build_mode="quick" if quick_build else "full",
                                    progress=progress_hook,
                                )
                                progress_done()
                                build_status.update(label="Build finished", state="complete")
                            st.session_state["last_build_result"] = result
                            st.rerun()
                        except LLMConnectionError as exc:
                            st.error(f"**Live Model Unreachable:**\n\n{exc}")
    else:
        if act_col1.button("🚀 Run ForgeAI Factory Unattended", type="primary", use_container_width=True):
            try:
                with st.status(
                    f"Building agent ({'quick demo' if quick_build else 'full'} build)...", expanded=True
                ) as build_status:
                    progress_hook, progress_done = _build_progress_hook(build_status)
                    result = run_forge_pipeline(
                        brief=brief_input,
                        docs_folder=resolved_docs_path,
                        run_dir=resolved_out_path,
                        mode="auto",
                        enable_tournament=enable_tourney and not quick_build,
                        offline=offline_flag,
                        provider=selected_provider,
                        build_mode="quick" if quick_build else "full",
                        progress=progress_hook,
                    )
                    progress_done()
                    build_status.update(label="Build finished", state="complete")
                st.session_state["last_build_result"] = result
                st.rerun()
            except LLMConnectionError as exc:
                st.error(f"**Live Model Unreachable:**\n\n{exc}")

    if "last_build_result" in st.session_state:
        st.divider()
        _render_build_result(st.session_state["last_build_result"])

# ---------------------------------------------------------------------------
# TAB 2: Generic Agent Chat Runner
# ---------------------------------------------------------------------------
with tab_runner:
    if "chat_histories" not in st.session_state:
        st.session_state["chat_histories"] = {}

    if not def_options:
        st.warning("No `agent_definition.json` found yet under `runs/`. Run the Factory Studio first.")
    else:
        sel_col, clr_col = st.columns([4, 1], vertical_alignment="bottom")
        selected_def_rel = sel_col.selectbox("Select Generated Agent Definition", def_options)
        if clr_col.button("Clear Chat", use_container_width=True):
            st.session_state["chat_histories"][selected_def_rel] = []
            st.rerun()

        selected_def_path = ROOT_DIR / selected_def_rel
        agent_def = AgentDef.model_validate_json(selected_def_path.read_text(encoding="utf-8"))

        with st.container(border=True):
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Agent Name", agent_def.agent_name)
            m2.metric("Version", f"v{agent_def.version}")
            m3.metric("Attached Tools", ", ".join(agent_def.tools) if agent_def.tools else "None (Pure RAG)")
            m4.metric("Retrieval", f"k={agent_def.retrieval.top_k} | α={agent_def.retrieval.hybrid_alpha}")

            with st.expander("Compiled System Prompt & Retrieval Config"):
                st.code(agent_def.system_prompt, language="markdown")
                st.json(agent_def.retrieval.model_dump())

        if "hr" in agent_def.agent_name:
            in_scope_sample = "How many days of paid annual leave do Band B1-B2 senior shore staff receive, and what is the carry-over limit?"
        elif "spares" in agent_def.agent_name:
            in_scope_sample = "What is the unit price and supplier lead time for part SP-1001, and what is the total cost for 4 units?"
        else:
            in_scope_sample = "What are the key rules and limits documented in your knowledge base?"
        refusal_sample = "How do I file my US federal tax return?"

        qcol1, qcol2 = st.columns(2)
        if qcol1.button(f"💬 Ask Sample In-Scope: {in_scope_sample[:58]}...", use_container_width=True):
            _execute_chat_turn(selected_def_path, selected_def_rel, in_scope_sample, selected_provider, offline_flag)
            st.rerun()
        if qcol2.button(f"🛡️ Test Out-of-Scope Refusal: {refusal_sample}", use_container_width=True):
            _execute_chat_turn(selected_def_path, selected_def_rel, refusal_sample, selected_provider, offline_flag)
            st.rerun()

        st.divider()
        history: List[Dict[str, Any]] = st.session_state["chat_histories"].get(selected_def_rel, [])
        if not history:
            st.info(f"Start chatting with **{agent_def.agent_name}** below or click a sample query button above.")

        for msg in history:
            if msg["role"] == "user":
                with st.chat_message("user"):
                    st.markdown(msg["content"])
            else:
                with st.chat_message("assistant"):
                    if "error" in msg:
                        st.error(f"**Live Model Unreachable:**\n\n{msg['error']}")
                        continue
                    c = msg["contract"]
                    refused = bool(c.get("refused"))
                    conf = float(c.get("confidence", 0.0))
                    top_score = float(c.get("top_retrieval_score", 0.0))
                    badge_cls = "forge-pill-warn" if refused else "forge-pill-ok"
                    badge_txt = "REFUSED (Out-of-Scope / Ungrounded)" if refused else "GROUNDED ANSWER"
                    st.markdown(
                        f'<div class="forge-pill-row" style="margin-bottom:0.55rem;">'
                        f'<span class="forge-pill {badge_cls}">{badge_txt}</span>'
                        f'<span class="forge-pill">Confidence: {conf:.2f}</span>'
                        f'<span class="forge-pill">Top Retrieval: {top_score:.3f}</span>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    st.markdown(c.get("answer", ""))
                    sources = c.get("sources") or []
                    if sources:
                        pills = "".join(f'<span class="forge-pill forge-pill-accent">{src}</span>' for src in sources)
                        st.markdown(f'<div class="forge-pill-row" style="margin-top:0.35rem;">{pills}</div>', unsafe_allow_html=True)
                    tool_calls = c.get("tool_calls") or []
                    if tool_calls:
                        with st.expander(f"Executed Tool Calls ({len(tool_calls)})"):
                            for tc in tool_calls:
                                st.code(f"{tc.get('tool_name')}({tc.get('arguments')}) -> {tc.get('result')}")
                    with st.expander("Raw AgentOutputContract JSON"):
                        st.json(c)

        if prompt_text := st.chat_input(f"Ask {agent_def.agent_name} a question..."):
            with st.spinner("Running agent turn..."):
                _execute_chat_turn(selected_def_path, selected_def_rel, prompt_text, selected_provider, offline_flag)
            st.rerun()

# ---------------------------------------------------------------------------
# TAB 3: Run Artifact & Scorecard Inspector
# ---------------------------------------------------------------------------
with tab_inspector:
    if not run_folders:
        st.info("No run folders found yet under `runs/`.")
    else:
        chosen_run = st.selectbox("Select Run Directory", run_folders)
        r_path = RUNS_DIR / chosen_run

        report_file = r_path / "report.md"
        what_broke_file = r_path / "what_broke_report.md"
        scorecard_file = r_path / "scorecard.json"
        reg_json_file = r_path / "regression_report.json"
        reqs_file = r_path / "requirements.json"
        eval_file = r_path / "evalset.json"
        iter_dir = r_path / "iterations"

        if scorecard_file.exists():
            sc = json.loads(scorecard_file.read_text(encoding="utf-8"))
            tel = sc.get("telemetry", {})
            jc = sc.get("judge_calibration", {})
            sab = sc.get("sabotage_sanity_check", {})

            k1, k2, k3, k4 = st.columns(4)
            init_p = float(sc.get("initial_pass_rate", 0.0))
            final_p = float(sc.get("final_pass_rate", 0.0))
            with k1.container(border=True):
                st.metric("Final Pass Rate", f"{final_p:.1%}", f"{final_p - init_p:+.1%} vs Iter 0")
            with k2.container(border=True):
                st.metric(
                    "Train / Holdout",
                    f"{sc.get('final_train_pass_rate', 0.0):.1%} / {sc.get('final_holdout_pass_rate', 0.0):.1%}",
                    "Overfit flagged" if sc.get("overfitting_detected") else f"Gap: {sc.get('train_holdout_gap', 0.0):+.1%}",
                )
            with k3.container(border=True):
                sab_txt = "Passed" if sab.get("sanity_check_passed") else "Check"
                st.metric("Judge Calibration", f"{jc.get('judge_accuracy', 0.0):.1%}", f"Sabotage Check: {sab_txt}")
            with k4.container(border=True):
                st.metric(
                    "Model & Usage",
                    f"{tel.get('provider', 'n/a')}",
                    f"{tel.get('total_tokens', 0):,} tok | {tel.get('pipeline_wall_clock_seconds', 0.0):.1f}s",
                )

            ch_left, ch_right = st.columns(2, gap="medium")
            with ch_left:
                with st.container(border=True):
                    st.markdown("**Pass Rate Progression Across Iterations**")
                    iters = sc.get("iterations_summary", [])
                    if iters:
                        prog_df = pd.DataFrame(
                            [
                                {
                                    "Iter": f"Iter {it.get('iteration', i)} (v{it.get('agent_version', i)})",
                                    "Overall %": round(float(it.get("overall_pass_rate", 0.0)) * 100, 1),
                                    "Train %": round(float(it.get("train_pass_rate", 0.0)) * 100, 1),
                                    "Holdout %": round(float(it.get("holdout_pass_rate", 0.0)) * 100, 1),
                                }
                                for i, it in enumerate(iters)
                            ]
                        ).set_index("Iter")
                        st.line_chart(prog_df, height=220)
                    else:
                        st.caption("No iteration history recorded.")

            with ch_right:
                with st.container(border=True):
                    st.markdown("**Pass Rate by Case Type & Final Failure Counts**")
                    by_type = sc.get("final_by_type_pass_rate", {})
                    if by_type:
                        bt_df = pd.DataFrame(
                            [{"Case Type": k, "Pass Rate %": round(float(v) * 100, 1)} for k, v in by_type.items()]
                        ).set_index("Case Type")
                        st.bar_chart(bt_df, height=165)
                    fails = sc.get("final_failure_counts", {})
                    if fails:
                        pills = "".join(
                            f'<span class="forge-pill {"forge-pill-ok" if v == 0 else "forge-pill-err"}">{k}: {v}</span>'
                            for k, v in fails.items()
                        )
                        st.markdown(f'<div class="forge-pill-row">{pills}</div>', unsafe_allow_html=True)

        sub1, sub2, sub3, sub4, sub5 = st.tabs(
            ["📄 Report", "🔄 Iteration Logs", "📋 Requirements", "🧪 Frozen Eval Set", "⚙️ Raw Scorecard"]
        )
        with sub1:
            if report_file.exists():
                st.markdown(report_file.read_text(encoding="utf-8"))
            elif what_broke_file.exists():
                st.markdown(what_broke_file.read_text(encoding="utf-8"))
            else:
                st.info("No markdown report found in this run folder.")
        with sub2:
            iter_files = sorted(iter_dir.glob("iter_*.json")) if iter_dir.exists() else []
            if iter_files:
                chosen_iter = st.selectbox("Select Iteration Record", [p.name for p in iter_files])
                st.json(json.loads((iter_dir / chosen_iter).read_text(encoding="utf-8")))
            else:
                st.info("No `iterations/iter_*.json` records found.")
        with sub3:
            if reqs_file.exists():
                st.json(json.loads(reqs_file.read_text(encoding="utf-8")))
            else:
                st.info("No `requirements.json` found.")
        with sub4:
            if eval_file.exists():
                eval_data = json.loads(eval_file.read_text(encoding="utf-8"))
                cases = eval_data.get("cases", [])
                if cases:
                    summary_rows = [
                        {
                            "ID": c.get("id") or c.get("case_id"),
                            "Split": c.get("split"),
                            "Type": c.get("type") or c.get("case_type"),
                            "Question": c.get("question"),
                            "Should Refuse": c.get("should_refuse", False),
                        }
                        for c in cases
                    ]
                    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)
                with st.expander("Raw `evalset.json`"):
                    st.json(eval_data)
            else:
                st.info("No `evalset.json` found.")
        with sub5:
            if scorecard_file.exists():
                st.json(json.loads(scorecard_file.read_text(encoding="utf-8")))
            elif reg_json_file.exists():
                st.json(json.loads(reg_json_file.read_text(encoding="utf-8")))
            else:
                st.info("No `scorecard.json` or `regression_report.json` found.")

# ---------------------------------------------------------------------------
# TAB 4: Regression Mode Checker
# ---------------------------------------------------------------------------
with tab_regression:
    with st.container(border=True):
        st.markdown("##### Re-Run Frozen Eval Set After Knowledge Base Updates")
        rc1, rc2 = st.columns(2, gap="medium")
        reg_run = rc1.selectbox(
            "Select Baseline Run for Regression Check",
            run_folders if run_folders else ["hr_policy"],
            key="reg_sel",
        )
        reg_dir = RUNS_DIR / reg_run
        default_mod_docs = (
            "demo_data/hr_policy_modified/docs"
            if (DEMO_DIR / "hr_policy_modified" / "docs").exists()
            else "demo_data/hr_policy/docs"
        )
        new_docs_dir = rc2.text_input("Modified / Updated Document Folder Path", value=default_mod_docs)
        rc2.caption(f"📂 Target docs snapshot: `{_folder_doc_stats(new_docs_dir)}`")

    reg_btn_col, _ = st.columns([1.4, 2.6])
    if reg_btn_col.button("🔄 Run Regression Check", type="primary", use_container_width=True):
        if (reg_dir / "evalset.json").exists() and (reg_dir / "scorecard.json").exists():
            try:
                with st.spinner("Re-indexing updated docs and running frozen eval suite..."):
                    reg_res = run_regression_mode(
                        old_evalset_path=reg_dir / "evalset.json",
                        old_scorecard_path=reg_dir / "scorecard.json",
                        new_docs_folder=str(_resolve_workspace_path(new_docs_dir)),
                        agent_def_path=reg_dir / "agent_definition.json",
                        offline=offline_flag,
                        provider=selected_provider,
                    )
                st.session_state["last_reg_result"] = reg_res
            except LLMConnectionError as exc:
                st.error(f"**Live Model Unreachable:**\n\n{exc}")
        else:
            st.error("Selected run does not have `evalset.json` and `scorecard.json`.")

    if "last_reg_result" in st.session_state:
        reg_res = st.session_state["last_reg_result"]
        st.divider()
        r1, r2, r3 = st.columns(3)
        with r1.container(border=True):
            st.metric("Baseline Pass Rate", f"{reg_res['old_pass_rate']:.1%}")
        with r2.container(border=True):
            st.metric("Updated Docs Pass Rate", f"{reg_res['new_pass_rate']:.1%}", f"{reg_res['pass_rate_delta']:+.1%}")
        with r3.container(border=True):
            st.metric("Newly Broken Cases", str(reg_res["newly_broken_count"]))

        broken = reg_res.get("broken_details", [])
        if broken:
            st.markdown("##### What Broke")
            for item in broken:
                with st.container(border=True):
                    st.markdown(
                        f"**`{item.get('case_id', '?')}`** "
                        f"<span class='forge-pill forge-pill-err'>{item.get('case_type', 'regression')}</span>",
                        unsafe_allow_html=True,
                    )
                    if item.get("question"):
                        st.write(item["question"])
                    if item.get("failure_rationale") or item.get("reason"):
                        st.caption(item.get("failure_rationale") or item.get("reason"))
        else:
            st.success("Zero newly broken cases detected on the updated corpus.")

        with st.expander("Raw Regression Report JSON"):
            st.json(reg_res)
