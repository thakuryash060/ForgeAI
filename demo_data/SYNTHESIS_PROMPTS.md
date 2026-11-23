# Committed Document Synthesis Prompts

Per the OceanAI assignment specification (*"Public documents or LLM-synthesized ones are both fine; commit the synthesis prompts"*), below are the exact synthesis prompts used to generate the domain documents and PDF/CSV assets in `demo_data/`.

---

## 1. Demo 1 — Shore & Maritime HR Policy Assistant (`demo_data/hr_policy/`)

### Prompt 1A: `leave_and_time_off_policy.pdf`
```text
Write a comprehensive, multi-section corporate HR policy document titled "OceanAI Maritime Shore Staff Leave & Time-Off Policy (Document Code: HR-POL-2026-01)" with concrete numeric rules, eligibility thresholds, and exception clauses suitable for testing single-hop and cross-document RAG:
- Section 1. Annual Paid Leave Entitlement: Band A1-A2 Junior Shore Staff receive 22 working days per calendar year; Band B1-B2 Senior & Managerial Staff receive 26 working days. Maximum annual carry-over is 5 unused days, which expire on March 31 of the following year.
- Section 2. Sick Leave & Medical Certification: Employees receive 14 paid sick days per year. Any absence exceeding 3 consecutive working days requires a licensed physician's medical certificate uploaded within 48 hours of return.
- Section 3. Parental, Compassionate & Emergency Leave: Primary caregivers receive 16 weeks paid parental leave; secondary caregivers receive 4 weeks. Compassionate bereavement leave is 5 paid days for immediate family (plus 2 travel days if international travel exceeds 1,500 km).
- Section 4. Unpaid Sabbatical & Leave Cash-Out Rules: Leave cash-out is strictly prohibited except upon final termination of employment. Employees with at least 4 years of continuous service may request up to 60 days of unpaid sabbatical with VP approval at least 45 days in advance.
```

### Prompt 1B: `code_of_conduct_and_ethics.pdf`
```text
Write a structured corporate HR policy document titled "OceanAI Code of Conduct, Gifts & Remote Work Policy (Document Code: HR-POL-2026-02)":
- Section 1. Anti-Bribery, Gifts & Hospitality Thresholds: Shore staff may not accept cash gifts of any value. Promotional or ceremonial gifts from vendors/charterers must not exceed $75 USD per item and $150 USD cumulative per calendar year from a single counterparty. Any gift above $75 USD must be logged in the Compliance Portal within 5 business days or surrendered.
- Section 2. Conflict of Interest & Secondary Employment: Employees are prohibited from holding equity exceeding 1% in any maritime supplier, bunker broker, or port agent. Outside consulting requires prior written Ethics Committee clearance renewed every 12 months.
- Section 3. Hybrid & Remote Work Eligibility: Shore staff may work remotely up to 2 days per week after completing their 90-day probationary period. Core mandatory availability hours are 09:30 to 16:00 local office time. Cross-border remote work is capped at 15 working days per tax year.
- Section 4. Confidential Data & Security Breach Reporting: Suspected data leaks or lost hardware must be reported to the InfoSec Helpdesk within 4 hours of discovery.
```

### Prompt 1C: `grievance_and_disciplinary_procedure.pdf`
```text
Write a structured corporate HR policy document titled "OceanAI Workplace Grievance, Disciplinary & Whistleblower Procedure (Document Code: HR-POL-2026-03)":
- Section 1. Formal Grievance Filing & SLA Timeline: An employee must submit a Stage-1 formal grievance in writing within 15 working days of the incident. HR must acknowledge receipt within 3 working days and convene a formal hearing within 10 working days.
- Section 2. Progressive Disciplinary Matrix: Minor misconduct triggers a Stage-1 Written Warning (active on record for 6 months). Repeated or serious misconduct triggers a Stage-2 Final Written Warning (active for 12 months) and Withholding of Annual Bonus. Gross misconduct (fraud, safety sabotage, gift policy evasion over $500 USD) results in immediate summary dismissal without notice pay.
- Section 3. Appeal & Whistleblower Protection: An employee may appeal any disciplinary sanction within 7 working days of receiving the written outcome. The Appeal Panel must issue a final binding decision within 14 working days.
```

---

## 2. Demo 2 — Ship-Spares Procurement & Supplier Assistant (`demo_data/ship_spares/`)

### Prompt 2A: `spares_catalogue.csv`
```text
Generate a 12-row CSV table `spares_catalogue.csv` for marine engine and deck spare parts with columns:
`part_number,part_name,subsystem,unit_price_usd,stock_qty,min_order_qty,lead_time_days,supplier_code,criticality_class`
Include parts such as SP-1001 (Main Fuel Injection Pump, $1,450, Lead time 7 days, SUP-NORD), SP-1002 (High-Pressure Turbocharger Cartridge, $4,800, Lead time 14 days, SUP-NORD), SP-2004 (Auxiliary Cooling Sea-Water Valve DN150, $620, Lead time 5 days, SUP-BALTIC), SP-3009 (Cylinder Head Liner Seal Kit, $310, Lead time 3 days, SUP-AEGEAN), etc.
```

### Prompt 2B: `supplier_terms_and_discounts.pdf`
```text
Write a marine procurement policy document titled "Approved Marine Supplier Terms, Volume Discounts & Warranty SLA (Document Code: PROC-SUP-2026-01)" matching the `supplier_code` identifiers in `spares_catalogue.csv`:
- Section 1. Approved Suppliers & Volume Discount Tiers:
  - SUP-NORD (Nordic Marine Propulsion AB): Offers an 8% volume discount on line-item orders of $5,000 USD or more, and a 12% discount on orders of $15,000 USD or more. Standard warranty is 18 months from delivery.
  - SUP-BALTIC (Baltic Valve & Fluid Systems GmbH): Offers a 5% volume discount on orders of 5 or more units of the same SKU. Standard warranty is 12 months.
  - SUP-AEGEAN (Aegean Seals & Auxiliaries SA): Offers a 10% discount on orders of 10 or more units. Express air-freight surcharge is $280 USD flat rate, reducing lead time by 50%.
- Section 2. Payment Terms & Late Delivery Penalties: Standard payment is Net-30 days from customs clearance. If a supplier exceeds quoted lead time by more than 4 calendar days on Class-A Critical parts, a liquidated damages penalty of 1.5% of order value per day applies, capped at 15%.
```

### Prompt 2C: `vessel_procurement_approval_matrix.pdf`
```text
Write a marine procurement governance document titled "Vessel Spares Requisition, Authorization Tiers & Emergency AOG/VOG Rules (Document Code: PROC-GOV-2026-02)":
- Section 1. Monetary Approval Thresholds:
  - Tier 1 (Up to $3,000 USD): Approved directly by the Chief Engineer or Technical Superintendent.
  - Tier 2 ($3,001 to $12,000 USD): Requires dual sign-off from Technical Superintendent AND Fleet Procurement Manager.
  - Tier 3 (Above $12,000 USD): Requires VP of Fleet Operations sign-off plus 2 competitive supplier quotes.
- Section 2. Class-A Criticality & Minimum Stock Buffer: Any part marked `Class-A` in `spares_catalogue.csv` must maintain a minimum safety buffer of 3 units in bonded warehouse stock.
- Section 3. Emergency Vessel-Off-Hire (VOH) Override: If a vessel is immobilized in port, the Fleet Manager may authorize a single-source emergency order up to $20,000 USD, provided retrospective CFO documentation is filed within 72 hours.
```
