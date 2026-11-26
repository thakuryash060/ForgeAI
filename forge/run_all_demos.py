"""Execute all required, stretch, regression, and 4 unseen-brief robustness demo runs, and auto-sync README.md tables directly from scorecards."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from forge.build import run_forge_pipeline, run_regression_mode
from forge.generate_demo_assets import generate_all_demo_data
from forge.schemas import AgentDef, OutputContractSpec, PromptSlots, RetrievalConfig


def build_handwritten_hr_baseline(docs_folder: str) -> AgentDef:
    """
    Stretch Goal 4: A hand-written human baseline agent definition for the HR Policy assistant.
    Uses standard human defaults (top_k=2, simple generic prompt without strict multi-chunk citation rules)
    so we can compare it head-to-head against the ForgeAI factory's optimized agent on the exact same 20+ eval set.
    """
    slots = PromptSlots(
        role="You are a helpful HR assistant for OceanAI shore staff.",
        scope="Answer employee questions about leave, code of conduct, and grievances using the HR PDFs.",
        tone="Friendly and professional.",
        refusal_rules="Refuse questions that are not about HR policy.",
        citation_rules="Cite the document name you used.",
        tool_rules="No tools attached.",
    )
    return AgentDef(
        agent_name="hr_policy_human_baseline",
        version=1,
        docs_folder=docs_folder,
        prompt_slots=slots,
        system_prompt=slots.compile_prompt(),
        retrieval=RetrievalConfig(
            chunk_size=620,
            overlap=110,
            top_k=2,
            hybrid_alpha=0.50,
            rerank=False,
            min_retrieval_score=0.22,
            enable_query_rewrite=False,
        ),
        tools=[],
        output_contract=OutputContractSpec(),
        refusal_policy="Basic refusal when retrieval score < 0.22.",
        temperature=0.2,
    )


def sync_readme_from_scorecards(root_dir: Path) -> None:
    """
    Automatically synchronize the summary tables in `README.md` from the committed `runs/*/scorecard.json`
    and `runs/hr_policy_regression/regression_report.json` files so README numbers can never drift from the reports.
    """
    readme_path = root_dir / "README.md"
    if not readme_path.exists():
        return

    runs_dir = root_dir / "runs"
    run_Configs = [
        ("hr_policy", "3 Prose HR Policy PDFs (`leave`, `code_of_conduct`, `grievance`)"),
        ("ship_spares", "`spares_catalogue.csv` + 2 Supplier/Approval PDFs"),
        ("groundability_halt_demo", "Ungroundable tax/stock/litigation brief over HR PDFs"),
        ("mystery_charter_legal", "Unseen Brief 1: Voyage Charterparty Legal Rules (`.md`)"),
        ("mystery_bunker_fuel", "Unseen Brief 2: ISO-8217 Bunker Fuel & Port Prices (`.txt` + `.csv`)"),
        ("unseen_cafe_handbook", "Unseen Brief 3: Café Barista Manual (heading-less `.txt` + recipe `.pdf` + corrupt `.pdf`)"),
        ("unseen_cloud_api_docs", "Unseen Brief 4: NimbusPay Cloud REST API Docs (`.md` + error SLA `.csv`)"),
    ]

    table_lines = [
        "<!-- AUTO-GENERATED-SCORECARD-TABLE-START -->",
        "| Run Directory | Provider / Model | Domain & Documents | Attached Tools | Groundability Audit | Iter 0 $\\rightarrow$ Final Pass Rate (Train / Holdout) | Wall-Clock / Tokens |",
        "| :--- | :--- | :--- | :--- | :--- | :---: | :---: |",
    ]

    for r_name, desc in run_Configs:
        r_dir = runs_dir / r_name
        sc_path = r_dir / "scorecard.json"
        gr_path = r_dir / "groundability_report.json"
        def_path = r_dir / "agent_definition.json"

        if r_name == "groundability_halt_demo" and gr_path.exists():
            gr = json.loads(gr_path.read_text(encoding="utf-8"))
            unsup = gr.get("unsupported_count", 4)
            tot = len(gr.get("claims", [])) or 4
            table_lines.append(
                f"| **`runs/{r_name}`** | `halted_at_guard` | {desc} | `[]` (Halted) | "
                f"**{unsup}/{tot} (`{gr.get('unsupported_ratio', 1.0):.0%}`) UNSUPPORTED** | **HALTED** | `< 1.0s` |"
            )
            continue

        if not sc_path.exists():
            continue

        sc = json.loads(sc_path.read_text(encoding="utf-8"))
        tel = sc.get("telemetry", {})
        prov = f"`{tel.get('provider', 'unknown')}` / `{tel.get('model', 'unknown')}`"
        tools_str = "`[]`"
        if def_path.exists():
            ad = json.loads(def_path.read_text(encoding="utf-8"))
            tools_str = f"`{ad.get('tools', [])}`"

        gr_str = "Supported"
        if gr_path.exists():
            gr = json.loads(gr_path.read_text(encoding="utf-8"))
            gr_str = (
                f"{gr.get('supported_count', 0)} sup, {gr.get('partial_count', 0)} part, "
                f"{gr.get('unsupported_count', 0)} unsup"
            )

        i0 = sc.get("initial_pass_rate", 0.0)
        fin = sc.get("final_pass_rate", 0.0)
        tr = sc.get("final_train_pass_rate", fin)
        ho = sc.get("final_holdout_pass_rate", fin)
        sec = tel.get("pipeline_wall_clock_seconds", 0.0)
        toks = tel.get("total_tokens", 0)

        table_lines.append(
            f"| **`runs/{r_name}`** | {prov} | {desc} | {tools_str} | {gr_str} | "
            f"**`{i0:.1%}` $\\rightarrow$ `{fin:.1%}`** (`{tr:.1%}` / `{ho:.1%}`) | `{sec:.1f}s` / `{toks:,}` tok |"
        )

    table_lines.append("<!-- AUTO-GENERATED-SCORECARD-TABLE-END -->")
    new_table_block = "\n".join(table_lines)

    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"<!-- AUTO-GENERATED-SCORECARD-TABLE-START -->.*?<!-- AUTO-GENERATED-SCORECARD-TABLE-END -->",
        re.DOTALL,
    )
    if pattern.search(content):
        updated = pattern.sub(lambda _: new_table_block, content)
        readme_path.write_text(updated, encoding="utf-8")
        print("[ForgeAI] Synchronized README.md scorecard summary table from committed runs/*/scorecard.json.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run all ForgeAI demo, unseen-brief, and regression suites.")
    parser.add_argument(
        "--provider",
        choices=["auto", "gemini", "openai_compatible", "ollama"],
        default=None,
        help="Explicitly choose LLM provider (default: auto = Gemini -> Groq/OpenAI -> Ollama)",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Explicitly run with the offline rule-based engine (default requires a live model)",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    generate_all_demo_data(root / "demo_data")

    # 1. Demo 1: HR Policy Assistant (with Factory vs. Human Baseline comparison)
    print("\n" + "=" * 75)
    print("RUNNING DEMO 1: HR POLICY ASSISTANT (runs/hr_policy)")
    print("=" * 75)
    hr_docs = "demo_data/hr_policy/docs"
    hr_brief = (root / "demo_data" / "hr_policy" / "brief.txt").read_text(encoding="utf-8").strip()
    human_baseline = build_handwritten_hr_baseline(hr_docs)
    run_forge_pipeline(
        brief=hr_brief,
        docs_folder=hr_docs,
        run_dir="runs/hr_policy",
        mode="auto",
        agent_name="hr_policy_assistant",
        enable_tournament=True,
        human_baseline_def=human_baseline,
        offline=args.offline,
        provider=args.provider,
    )

    # 2. Stretch Goal 5 Committed Demo: Regression Mode on Modified HR Policy Docs
    print("\n" + "=" * 75)
    print("RUNNING COMMITTED REGRESSION MODE DEMO (runs/hr_policy_regression)")
    print("=" * 75)
    reg_dir = root / "runs" / "hr_policy_regression"
    reg_dir.mkdir(parents=True, exist_ok=True)
    run_regression_mode(
        old_evalset_path="runs/hr_policy/evalset.json",
        old_scorecard_path="runs/hr_policy/scorecard.json",
        new_docs_folder="demo_data/hr_policy_modified/docs",
        agent_def_path="runs/hr_policy/agent_definition.json",
        output_report_path=reg_dir / "regression_report.json",
        output_markdown_path=reg_dir / "what_broke_report.md",
        offline=args.offline,
        provider=args.provider,
    )

    # 3. Demo 2: Ship-Spares Procurement Assistant (Catalogue CSV + Supplier PDFs)
    print("\n" + "=" * 75)
    print("RUNNING DEMO 2: SHIP-SPARES PROCUREMENT ASSISTANT (runs/ship_spares)")
    print("=" * 75)
    sp_docs = "demo_data/ship_spares/docs"
    sp_brief = (root / "demo_data" / "ship_spares" / "brief.txt").read_text(encoding="utf-8").strip()
    run_forge_pipeline(
        brief=sp_brief,
        docs_folder=sp_docs,
        run_dir="runs/ship_spares",
        mode="auto",
        agent_name="ship_spares_procurement_assistant",
        enable_tournament=True,
        offline=args.offline,
        provider=args.provider,
    )

    # 4. Phase 3 Mini-Demo: Deliberately Ungroundable Brief (Groundability Guard Halt)
    print("\n" + "=" * 75)
    print("RUNNING MINI-DEMO 3: GROUNDABILITY GUARD HALT (runs/groundability_halt_demo)")
    print("=" * 75)
    bad_brief = (root / "demo_data" / "hr_policy" / "bad_brief_ungroundable.txt").read_text(encoding="utf-8").strip()
    run_forge_pipeline(
        brief=bad_brief,
        docs_folder=hr_docs,
        run_dir="runs/groundability_halt_demo",
        mode="auto",
        agent_name="ungroundable_bot",
        offline=args.offline,
        provider=args.provider,
    )

    # 5. Phase 11 Robustness Check: 4 Truly Diverse Unseen Briefs
    unseen_suites = [
        "mystery_charter_legal",
        "mystery_bunker_fuel",
        "unseen_cafe_handbook",
        "unseen_cloud_api_docs",
    ]
    for m_name in unseen_suites:
        print("\n" + "=" * 75)
        print(f"RUNNING UNSEEN BRIEF ROBUSTNESS SUITE: {m_name}")
        print("=" * 75)
        m_dir = root / "demo_data" / m_name
        run_forge_pipeline(
            brief=(m_dir / "brief.txt").read_text(encoding="utf-8").strip(),
            docs_folder=f"demo_data/{m_name}/docs",
            run_dir=f"runs/{m_name}",
            mode="auto",
            agent_name=f"{m_name}_agent",
            enable_tournament=True,
            offline=args.offline,
            provider=args.provider,
        )

    sync_readme_from_scorecards(root)


if __name__ == "__main__":
    main()
