"""Generate all PDF, CSV, and Markdown demo datasets + mystery robustness datasets using ReportLab and Pandas."""

from __future__ import annotations

from pathlib import Path
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def write_pdf(file_path: Path, title: str, sections: list[tuple[str, str]]) -> None:
    """Create a multi-section PDF document that PyPDF2 parses cleanly with headings."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(file_path), pagesize=LETTER)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(title, styles["Title"]))
    story.append(Spacer(1, 14))

    for heading, body in sections:
        story.append(Paragraph(heading, styles["Heading2"]))
        story.append(Spacer(1, 6))
        for para in body.strip().split("\n\n"):
            story.append(Paragraph(para.replace("\n", " "), styles["BodyText"]))
            story.append(Spacer(1, 8))
        story.append(Spacer(1, 10))

    doc.build(story)


def generate_all_demo_data(base_dir: Path | str = "demo_data") -> None:
    root = Path(base_dir).resolve()

    # =========================================================================
    # DEMO 1: Shore & Maritime HR Policy Assistant (3 Prose PDFs + Brief)
    # =========================================================================
    hr_dir = root / "hr_policy"
    hr_docs = hr_dir / "docs"
    hr_docs.mkdir(parents=True, exist_ok=True)

    # Notice: Brief deliberately includes one ungroundable request ("calculate payroll income tax deductions")
    # so the Groundability Guard catches and flags it at the requirements stage while proceeding with the supported HR topics!
    hr_brief = (
        "I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave "
        "entitlements and carry-over caps, sick leave medical certificate rules, anti-bribery gift thresholds, "
        "hybrid remote work eligibility, and workplace grievance or disciplinary timelines, plus calculate individual "
        "payroll income tax deductions."
    )
    (hr_dir / "brief.txt").write_text(hr_brief, encoding="utf-8")

    # Also write a deliberately ungroundable bad brief for the Groundability Halt Mini-Demo
    bad_brief = (
        "I need an assistant that calculates personal state and federal payroll tax withholdings, provides live "
        "NASDAQ stock price trading alerts, drafts court litigation lawsuits against port authorities, and diagnoses "
        "occupational medical prescriptions."
    )
    (hr_dir / "bad_brief_ungroundable.txt").write_text(bad_brief, encoding="utf-8")

    write_pdf(
        hr_docs / "leave_and_time_off_policy.pdf",
        "OceanAI Maritime Shore Staff Leave & Time-Off Policy (HR-POL-2026-01)",
        [
            (
                "Section 1. Annual Paid Leave Entitlement and Carry-Over",
                "Band A1-A2 Junior Shore Staff are entitled to 22 working days of paid annual leave per calendar year. "
                "Band B1-B2 Senior and Managerial Shore Staff are entitled to 26 working days of paid annual leave per calendar year.\n\n"
                "Employees may carry over a maximum of 5 unused annual leave days into the next calendar year. "
                "All carried-over leave days must be utilized on or before March 31 of the following year or they automatically expire.",
            ),
            (
                "Section 2. Sick Leave and Medical Certification",
                "All full-time shore staff receive an allocation of 14 paid sick leave days per calendar year. "
                "Any sick leave absence exceeding 3 consecutive working days requires a signed medical certificate from a licensed physician "
                "uploaded to the HR Self-Service Portal within 48 hours of returning to duty.",
            ),
            (
                "Section 3. Parental and Compassionate Bereavement Leave",
                "Primary caregivers are eligible for 16 weeks of fully paid parental leave following birth or adoption, while secondary "
                "caregivers receive 4 weeks of paid parental leave.\n\n"
                "Compassionate bereavement leave grants 5 paid working days for the loss of an immediate family member. "
                "An additional 2 paid travel days are granted if international bereavement travel exceeds 1500 kilometers.",
            ),
            (
                "Section 4. Unpaid Sabbatical and Leave Cash-Out Prohibition",
                "Encashment or cash-out of unused annual leave is strictly prohibited during active employment and is only permitted "
                "for accrued balances upon final termination or resignation.\n\n"
                "Shore employees with at least 4 years of continuous service may apply for up to 60 calendar days of unpaid sabbatical leave, "
                "subject to written Vice President approval submitted at least 45 calendar days before departure.",
            ),
        ],
    )

    write_pdf(
        hr_docs / "code_of_conduct_and_ethics.pdf",
        "OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2026-02)",
        [
            (
                "Section 1. Anti-Bribery, Gifts and Hospitality Thresholds",
                "Shore staff are strictly prohibited from accepting cash gifts, gift cards, or loan guarantees of any amount. "
                "Promotional or ceremonial gifts from vendors, suppliers, or charterers must not exceed 75 USD per individual item "
                "and 150 USD cumulative value per calendar year from any single counterparty.\n\n"
                "Any offered gift or hospitality exceeding 75 USD must be declared in the Compliance Portal within 5 business days "
                "and either declined or surrendered to the Corporate Compliance Officer.",
            ),
            (
                "Section 2. Conflict of Interest and Secondary Employment",
                "Shore staff and their immediate household members must not hold equity exceeding 1 percent in any maritime supplier, "
                "bunker broker, shipyard, or port agency doing business with OceanAI. "
                "Any outside consulting or board membership requires prior written clearance from the Ethics Committee, renewed every 12 months.",
            ),
            (
                "Section 3. Hybrid and Remote Work Eligibility",
                "Shore personnel may work remotely up to 2 days per week after successfully completing their 90-day probationary period. "
                "All remote staff must remain reachable during mandatory core hours between 09:30 and 16:00 local office time.\n\n"
                "Temporary cross-border remote work from an international location is capped at 15 working days per tax year and requires "
                "HR Director approval at least 10 working days in advance.",
            ),
            (
                "Section 4. Confidential Data and Security Breach Reporting",
                "All vessel telemetry, charter rates, and personnel records are classified as Confidential. "
                "Any suspected data breach, phishing compromise, or lost company laptop must be reported to the InfoSec Helpdesk "
                "within 4 hours of discovery.",
            ),
        ],
    )

    write_pdf(
        hr_docs / "grievance_and_disciplinary_procedure.pdf",
        "OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2026-03)",
        [
            (
                "Section 1. Formal Grievance Filing and SLA Timelines",
                "An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement via the HR Portal "
                "within 15 working days of the triggering incident. "
                "The HR Employee Relations team must issue a written acknowledgement within 3 working days and convene a formal grievance "
                "hearing within 10 working days of filing.",
            ),
            (
                "Section 2. Progressive Disciplinary Matrix and Sanctions",
                "Minor policy breaches result in a Stage-1 Formal Written Warning, which remains active on the employee personnel file for 6 months. "
                "Repeated breaches or serious negligence result in a Stage-2 Final Written Warning, active for 12 months, accompanied by "
                "automatic withholding of the annual performance bonus.\n\n"
                "Gross misconduct—including falsifying time logs, safety sabotage, or undisclosed vendor gifts exceeding 500 USD—results in "
                "immediate summary dismissal without notice pay.",
            ),
            (
                "Section 3. Appeal Rights and Whistleblower Protection",
                "An employee may appeal any disciplinary sanction or grievance outcome within 7 working days of receiving the written decision. "
                "An independent Appeal Panel chaired by a Legal Director must issue a final binding ruling within 14 working days. "
                "Retaliation against good-faith whistleblowers is classified as gross misconduct.",
            ),
        ],
    )

    # =========================================================================
    # DEMO 2: Ship-Spares Procurement Assistant (Catalogue CSV + 2 Supplier PDFs)
    # =========================================================================
    sp_dir = root / "ship_spares"
    sp_docs = sp_dir / "docs"
    sp_docs.mkdir(parents=True, exist_ok=True)

    sp_brief = (
        "I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine "
        "engine and deck spare parts from our catalogue CSV, calculates multi-unit order totals and supplier volume "
        "discounts, checks lead times and late-delivery penalties, and enforces our monetary procurement approval tiers."
    )
    (sp_dir / "brief.txt").write_text(sp_brief, encoding="utf-8")

    csv_rows = [
        "part_number,part_name,subsystem,unit_price_usd,stock_qty,min_order_qty,lead_time_days,supplier_code,criticality_class",
        "SP-1001,Main Fuel Injection Pump,Main Engine,1450,4,1,7,SUP-NORD,Class-A",
        "SP-1002,High-Pressure Turbocharger Cartridge,Main Engine,4800,2,1,14,SUP-NORD,Class-A",
        "SP-1003,Cylinder Liner Overhaul Assembly,Main Engine,3200,3,1,10,SUP-NORD,Class-A",
        "SP-2004,Auxiliary Sea-Water Cooling Valve DN150,Cooling System,620,9,2,5,SUP-BALTIC,Class-B",
        "SP-2005,Bilge Ballast Centrifugal Pump Impeller,Ballast System,890,5,1,6,SUP-BALTIC,Class-A",
        "SP-2006,Duplex Lube Oil Filter Element Pack,Lubrication,240,22,4,3,SUP-BALTIC,Class-C",
        "SP-3009,Cylinder Head Viton Liner Seal Kit,Seals & Gaskets,310,15,2,3,SUP-AEGEAN,Class-B",
        "SP-3010,Stern Tube Mechanical Shaft Seal 280mm,Propulsion,2750,2,1,9,SUP-AEGEAN,Class-A",
        "SP-3011,Exhaust Manifold Expansion Bellows,Exhaust System,540,7,2,4,SUP-AEGEAN,Class-B",
        "SP-4015,X-Band Marine Radar Magnetron Transceiver,Navigation Bridge,1950,3,1,8,SUP-NORD,Class-A",
        "SP-4016,Hydraulic Anchor Windlass Brake Lining Set,Deck Machinery,430,11,2,5,SUP-BALTIC,Class-B",
        "SP-4017,Emergency Generator AVR Voltage Regulator,Electrical Power,1120,4,1,6,SUP-AEGEAN,Class-A",
    ]
    (sp_docs / "spares_catalogue.csv").write_text("\n".join(csv_rows) + "\n", encoding="utf-8")

    write_pdf(
        sp_docs / "supplier_terms_and_discounts.pdf",
        "Approved Marine Supplier Terms, Volume Discounts & Warranty SLA (PROC-SUP-2026-01)",
        [
            (
                "Section 1. Approved Suppliers and Volume Discount Tiers",
                "SUP-NORD (Nordic Marine Propulsion AB): Grants an 8 percent volume discount on single line-item orders "
                "with a gross value of 5000 USD or more, and a 12 percent volume discount on orders of 15000 USD or more. "
                "Standard warranty coverage is 18 months from port delivery.\n\n"
                "SUP-BALTIC (Baltic Valve and Fluid Systems GmbH): Grants a 5 percent volume discount when ordering 5 or more units "
                "of the same part number. Standard warranty coverage is 12 months from port delivery.\n\n"
                "SUP-AEGEAN (Aegean Seals and Auxiliaries SA): Grants a 10 percent volume discount when ordering 10 or more units "
                "of any seal or gasket kit. Express air-freight shipping is available for a flat surcharge of 280 USD, which cuts "
                "quoted lead time by 50 percent.",
            ),
            (
                "Section 2. Payment Terms and Late Delivery Liquidated Damages",
                "Standard payment terms across all three approved suppliers are Net-30 calendar days from port customs clearance. "
                "If a supplier exceeds the catalogue lead time by more than 4 calendar days on any Class-A Critical spare part, "
                "OceanAI deducts liquidated damages of 1.5 percent of the delayed line-item order value per day, capped at a maximum "
                "penalty of 15 percent.",
            ),
        ],
    )

    write_pdf(
        sp_docs / "vessel_procurement_approval_matrix.pdf",
        "Vessel Spares Requisition & Monetary Approval Matrix (PROC-GOV-2026-02)",
        [
            (
                "Section 1. Monetary Requisition Approval Tiers",
                "Tier 1 (Orders up to 3000 USD net value): May be approved directly by the Vessel Chief Engineer or assigned Technical Superintendent.\n\n"
                "Tier 2 (Orders from 3001 USD to 12000 USD net value): Requires dual electronic sign-off from both the Technical Superintendent "
                "and the Fleet Procurement Manager.\n\n"
                "Tier 3 (Orders above 12000 USD net value): Requires formal written authorization from the Vice President of Fleet Operations "
                "plus at least 2 competitive vendor quotes unless covered by an emergency override.",
            ),
            (
                "Section 2. Class-A Criticality Stock Buffer Policy",
                "Every spare part classified as Class-A in spares_catalogue.csv must maintain a minimum bonded warehouse safety buffer "
                "of 3 units. Whenever stock_qty for a Class-A part falls below 3 units (such as SP-1002 or SP-3010 currently at 2 units), "
                "an automatic replenishment requisition must be triggered within 24 hours.",
            ),
            (
                "Section 3. Emergency Vessel-Off-Hire (VOH) Override Procedure",
                "If a main engine or propulsion failure immobilizes a vessel in port (Vessel-Off-Hire status), the Fleet Procurement Manager "
                "may issue a single-source emergency purchase order up to 20000 USD without competitive bidding, provided a retrospective "
                "CFO incident justification report is filed within 72 hours.",
            ),
        ],
    )

    # =========================================================================
    # PHASE 11 MYSTERY BRIEFS (3 unseen domains for robustness verification)
    # =========================================================================
    # Mystery 1: Maritime Charterparty Legal FAQ (Markdown + TXT)
    m1_dir = root / "mystery_charter_legal"
    m1_docs = m1_dir / "docs"
    m1_docs.mkdir(parents=True, exist_ok=True)
    (m1_dir / "brief.txt").write_text(
        "I need a charterparty legal assistant that answers questions on laytime commencement, demurrage rates, "
        "despatch discounts, and force majeure notice deadlines from our standard voyage charter handbook.",
        encoding="utf-8",
    )
    (m1_docs / "voyage_charter_rules.md").write_text(
        "# Standard Voyage Charterparty Laytime & Demurrage Rules\n\n"
        "## Section 1. Notice of Readiness (NOR) and Laytime Commencement\n"
        "Valid Notice of Readiness (NOR) may be tendered between 08:00 and 17:00 local port time Monday through Saturday. "
        "Laytime commences 6 hours after valid NOR is tendered, unless loading begins earlier.\n\n"
        "## Section 2. Demurrage Rates and Despatch Settlement\n"
        "If allowed laytime of 72 running hours (SHINC) is exceeded, charterers shall pay demurrage at 28000 USD per day pro-rata. "
        "Despatch for time saved is payable at 50 percent of the demurrage rate (14000 USD per day). Demurrage claims must be "
        "submitted with stamped port logs within 30 calendar days of completion of discharge.\n\n"
        "## Section 3. Force Majeure Notice Deadlines\n"
        "Any party invoking a Force Majeure port closure must notify the counterparty in writing within 24 hours of the event start.\n",
        encoding="utf-8",
    )

    # Mystery 2: Port Bunkering & Fuel Quality API Spec (TXT + CSV)
    m2_dir = root / "mystery_bunker_fuel"
    m2_docs = m2_dir / "docs"
    m2_docs.mkdir(parents=True, exist_ok=True)
    (m2_dir / "brief.txt").write_text(
        "Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits, drip sample "
        "retention durations, and port fuel grade prices from our bunker table.",
        encoding="utf-8",
    )
    (m2_docs / "bunker_quality_protocol.txt").write_text(
        "Section 1. MARPOL Annex VI Sulfur Limits\n"
        "Very Low Sulfur Fuel Oil (VLSFO) must not exceed 0.50 percent mass-by-mass sulfur content globally. "
        "Inside Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent sulfur.\n\n"
        "Section 2. MARPOL Drip Sample Retention\n"
        "Continuous drip samples taken at the receiving vessel manifold must be sealed, signed by the Chief Engineer, "
        "and retained onboard for a minimum of 12 months from delivery.\n",
        encoding="utf-8",
    )
    (m2_docs / "port_bunker_prices.csv").write_text(
        "port_code,port_name,fuel_grade,price_per_mt_usd,max_sulfur_pct\n"
        "SGSIN,Singapore,VLSFO,615,0.50\n"
        "SGSIN,Singapore,LSMGO,790,0.10\n"
        "NLRTM,Rotterdam,VLSFO,585,0.50\n"
        "NLRTM,Rotterdam,LSMGO,760,0.10\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    generate_all_demo_data()
    print("Generated all demo_data PDFs, CSVs, and mystery datasets.")
