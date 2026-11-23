"""Execute all required and stretch demo runs:
1. runs/hr_policy (Demo 1: Prose HR PDFs + Hand-Written Human Baseline comparison + Groundability gap flagging)
2. runs/ship_spares (Demo 2: Catalogue CSV + Supplier PDFs + Tool Selection csv_lookup & calculator)
3. runs/groundability_halt_demo (Phase 3 Mini-Demo: Ungroundable brief automatically halted at requirements stage)
4. runs/mystery_charter_legal & runs/mystery_bunker_fuel (Phase 11 Unseen-brief robustness verification)
"""

from __future__ import annotations

from pathlib import Path

from forge.build import run_forge_pipeline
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


def main() -> None:
    root = Path(__file__).resolve().parent.parent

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
    )

    # 2. Demo 2: Ship-Spares Procurement Assistant (Catalogue CSV + Supplier PDFs)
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
    )

    # 3. Phase 3 Mini-Demo: Deliberately Ungroundable Brief (Groundability Guard Halt)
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
    )

    # 4. Phase 11 Robustness Check: Unseen Mystery Briefs
    for m_name in ("mystery_charter_legal", "mystery_bunker_fuel"):
        print("\n" + "=" * 75)
        print(f"RUNNING PHASE 11 MYSTERY BRIEF: {m_name}")
        print("=" * 75)
        m_dir = root / "demo_data" / m_name
        run_forge_pipeline(
            brief=(m_dir / "brief.txt").read_text(encoding="utf-8").strip(),
            docs_folder=f"demo_data/{m_name}/docs",
            run_dir=f"runs/{m_name}",
            mode="auto",
            agent_name=f"{m_name}_agent",
        )


if __name__ == "__main__":
    main()
