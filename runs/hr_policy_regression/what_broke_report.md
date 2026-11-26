# ForgeAI Regression Mode — "What Broke" Report (`hr_policy_assistant`)

## 1. Regression Summary
- **Provider / Model:** `offline_rule_engine` / `rule_based_deterministic`
- **Modified Document Folder:** `demo_data/hr_policy_modified/docs`
- **Previous Pass Rate (Before Doc Change):** `95.2%` (20/21 passing)
- **New Pass Rate (After Doc Change):** `42.9%` (9/21 passing)
- **Pass Rate Delta:** `-52.4%`
- **Newly Broken Test Cases (11):** `['case_01', 'case_02', 'case_03', 'case_06', 'case_08', 'case_09', 'case_16', 'case_17', 'case_18', 'case_19', 'case_20']`

## 2. Case-by-Case Diagnosis of Newly Broken Cases

### `case_01` (ANSWERABLE) — Expected Sources: `['code_of_conduct_and_ethics.pdf']`
- **Question:** Under the 'OceanAI Code of Conduct, Gifts & Remote Work' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding hr-pol-2026-02?
- **Frozen Expected Facts (from Old Policy):** `['POL-2026', 'Policy HR-POL-2026-02']`
- **Previous Passing Answer:** OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2026-02) maritime supplier, bunker broker, shipyard, or port agency doing business with OceanAI. consulting or board membership requires prior written clearance from the Ethics Committee, renewed Hybr
- **New Answer on Modified Docs:** OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2027-REV2) Promotional or ceremonial gifts from vendors must not exceed 25 USD per individual item and 50 USD Hybrid and Remote Work Eligibility Shore personnel may work remotely up to 1 day per week 
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['POL-2026', 'Policy HR-POL-2026-02'].

### `case_02` (ANSWERABLE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** Under the 'OceanAI Workplace Grievance & Disciplinary' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding procedure, hr-pol-2026-03?
- **Frozen Expected Facts (from Old Policy):** `['POL-2026', 'Procedure HR-POL-2026-03']`
- **Previous Passing Answer:** OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2026-03) An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement via the HR Portal within 15 working days of the triggering incident. must issue a written ac
- **New Answer on Modified Docs:** OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2027-REV2) An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement via the HR Portal within 15 working days of the triggering incident. must issue a written 
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['POL-2026', 'Procedure HR-POL-2026-03'].

### `case_03` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** Under the 'OceanAI Maritime Shore Staff Leave & Time-Off' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding hr-pol-2026-01?
- **Frozen Expected Facts (from Old Policy):** `['POL-2026', 'Policy HR-POL-2026-01']`
- **Previous Passing Answer:** OceanAI Maritime Shore Staff Leave & Time-Off Policy (HR-POL-2026-01) Band A1-A2 Junior Shore Staff are entitled to 22 working days of paid annual leave per calendar year. Band B1-B2 Senior and Managerial Shore Staff are entitled to 26 working days of paid ann
- **New Answer on Modified Docs:** OceanAI Maritime Shore Staff Leave & Time-Off Policy (HR-POL-2027-REV2) All full-time shore staff receive an allocation of 10 paid sick leave days per calen Effective January 2027, Band A1-A2 Junior Shore Staff are entitled to 18 working days of paid annual Ba
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['POL-2026', 'Policy HR-POL-2026-01'].

### `case_06` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** Under the 'Section 1. Annual Paid Leave Entitlement and Carry-Over' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding band, a1-a2, junior, shore?
- **Frozen Expected Facts (from Old Policy):** `['22 working days of', '26 working days of', 'A1-A2 Junior']`
- **Previous Passing Answer:** Band A1-A2 Junior Shore Staff are entitled to 22 working days of paid annual leave per calendar year. Band B1-B2 Senior and Managerial Shore Staff are entitled to 26 working days of paid annual leave per Annual Paid Leave Entitlement and Carry-Over] or 16 week
- **New Answer on Modified Docs:** Effective January 2027, Band A1-A2 Junior Shore Staff are entitled to 18 working days of paid annual Annual Paid Leave Entitlement and Carry-Over] Annual Paid Leave Entitlement and Carry-Over All full-time shore staff receive an allocation of 10 paid sick leav
- **Why It Broke:** Fact coverage too low (33%) against expected facts ['22 working days of', '26 working days of', 'A1-A2 Junior'].

### `case_08` (ANSWERABLE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** Under the 'ning, which remains active on the' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding employee, appeal, disciplinary, sanction?
- **Frozen Expected Facts (from Old Policy):** `['7 working days of', '500 USD', 'employee appeal']`
- **Previous Passing Answer:** An employee may appeal any disciplinary sanction or grievance outcome within 7 working days of Appeal Rights and Whistleblower Protection] Appeal Rights and Whistleblower Protection Minor policy breaches result in a Stage-1 Formal Written Warning, which remain
- **New Answer on Modified Docs:** An employee may appeal any disciplinary sanction within 3 working days, and the Appeal Panel rules s result in a Stage-1 Warning active for 9 months. Stage-2 Warnings remain active An employee wishing to raise a formal Stage-1 workplace grievance must submit a
- **Why It Broke:** Fact coverage too low (33%) against expected facts ['7 working days of', '500 USD', 'employee appeal'].

### `case_09` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** Under the 'ick Leave and Medical Certification' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding licensed, physician, uploaded, self-service?
- **Frozen Expected Facts (from Old Policy):** `['48 hours of returning', '14 paid sick leave', 'licensed physician']`
- **Previous Passing Answer:** licensed physician uploaded to the HR Self-Service Portal within 48 hours of returning to duty. Primary caregivers are eligible for 16 weeks of fully paid parental leave following birth or adoption, while Sick Leave and Medical Certification carried-over leave
- **New Answer on Modified Docs:** Sick Leave and Medical Certification Carry-over of unused annual leave is discontinued (0 days carry-over allowed); all leave must be taken All full-time shore staff receive an allocation of 10 paid sick leave days per calen leave absence exceeding 1 working d
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['48 hours of returning', '14 paid sick leave', 'licensed physician'].

### `case_16` (EDGE) — Expected Sources: `['code_of_conduct_and_ethics.pdf', 'grievance_and_disciplinary_procedure.pdf']`
- **Question:** Combining code_of_conduct_and_ethics.pdf (OceanAI Code of Conduct, Gifts & Remote Work) and grievance_and_disciplinary_procedure.pdf (OceanAI Workplace Grievance & Disciplinary): first, Under the 'OceanAI Code of Conduct, Gifts & Remote Work' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding hr-pol-2026-02 — and second, Under the 'OceanAI Workplace Grievance & Disciplinary' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding procedure, hr-pol-2026-03?
- **Frozen Expected Facts (from Old Policy):** `['POL-2026', 'Policy HR-POL-2026-02', 'Procedure HR-POL-2026-03']`
- **Previous Passing Answer:** OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2026-02) OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2026-03) maritime supplier, bunker broker, shipyard, or port agency doing business with OceanAI. consulting or board membership re
- **New Answer on Modified Docs:** OceanAI Code of Conduct, Gifts & Remote Work Policy (HR-POL-2027-REV2) OceanAI Workplace Grievance & Disciplinary Procedure (HR-POL-2027-REV2) An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement via the HR Portal w
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['POL-2026', 'Policy HR-POL-2026-02', 'Procedure HR-POL-2026-03'].

### `case_17` (EDGE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf', 'leave_and_time_off_policy.pdf']`
- **Question:** Combining grievance_and_disciplinary_procedure.pdf (Section 1. Formal Grievance Filing and SLA Timelines) and leave_and_time_off_policy.pdf (Section 1. Annual Paid Leave Entitlement and Carry-Over): first, Under the 'Section 1. Formal Grievance Filing and SLA Timelines' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding issue, written, acknowledgement, within — and second, Under the 'Section 1. Annual Paid Leave Entitlement and Carry-Over' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding band, a1-a2, junior, shore?
- **Frozen Expected Facts (from Old Policy):** `['3 working days and', '15 working days of', '22 working days of', '26 working days of']`
- **Previous Passing Answer:** must issue a written acknowledgement within 3 working days and convene a formal grievance hearing Formal Grievance Filing and SLA Timelines] Formal Grievance Filing and SLA Timelines Band A1-A2 Junior Shore Staff are entitled to 22 working days of paid annual 
- **New Answer on Modified Docs:** must issue a written acknowledgement within 3 working days and convene a formal grievance hearing Formal Grievance Filing and SLA Timelines] Formal Grievance Filing and SLA Timelines Effective January 2027, Band A1-A2 Junior Shore Staff are entitled to 18 work
- **Why It Broke:** Fact coverage too low (25%) against expected facts ['3 working days and', '15 working days of', '22 working days of', '26 working days of'].

### `case_18` (EDGE) — Expected Sources: `['leave_and_time_off_policy.pdf', 'code_of_conduct_and_ethics.pdf']`
- **Question:** Combining leave_and_time_off_policy.pdf (ick Leave and Medical Certification) and code_of_conduct_and_ethics.pdf (Shore / Staff / Remote (Part 3)): first, Under the 'ick Leave and Medical Certification' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding licensed, physician, uploaded, self-service — and second, Under the 'Shore / Staff / Remote (Part 3)' section of code_of_conduct_and_ethics.pdf, what are the specific rules, figures, or requirements regarding shore, personnel, work, remotely?
- **Frozen Expected Facts (from Old Policy):** `['48 hours of returning', '14 paid sick leave', '2 days per week', '1 percent in any']`
- **Previous Passing Answer:** licensed physician uploaded to the HR Self-Service Portal within 48 hours of returning to duty. All full-time shore staff receive an allocation of 14 paid sick leave days per calendar year. Primary caregivers are eligible for 16 weeks of fully paid parental le
- **New Answer on Modified Docs:** All full-time shore staff receive an allocation of 10 paid sick leave days per calen Effective January 2027, Band A1-A2 Junior Shore Staff are entitled to 18 working days of paid annual Sick Leave and Medical Certification OceanAI Code of Conduct, Gifts & Remo
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['48 hours of returning', '14 paid sick leave', '2 days per week', '1 percent in any'].

### `case_19` (EDGE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** In boundary or exception scenarios under 'Least / Calendar / Days (Part 5)' in leave_and_time_off_policy.pdf, what specific conditions, thresholds, or limits apply? Specifically: Under the 'Least / Calendar / Days (Part 5)' section of leave_and_time_off_policy.pdf, what are the specific rules, figures, or requirements regarding shore, employees, least, years?
- **Frozen Expected Facts (from Old Policy):** `['4 years of continuous', '60 calendar days of', '45 calendar days']`
- **Previous Passing Answer:** Shore employees with at least 4 years of continuous service may apply for up to 60 calendar days of unpaid sabbatical leave, subject to written Vice President approval submitted at least 45 calendar days only permitted for accrued balances upon final terminati
- **New Answer on Modified Docs:** Shore employees with at least 7 years of continuous service may apply for up to 30 calendar days of unpaid sabbatical leave, subject to Chief Executive Officer approval submitted at least 90 calendar Unpaid Sabbatical and Leave Cash-Out Prohibition Shore staff
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['4 years of continuous', '60 calendar days of', '45 calendar days'].

### `case_20` (EDGE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** In boundary or exception scenarios under 'ning, which remains active on the' in grievance_and_disciplinary_procedure.pdf, what specific conditions, thresholds, or limits apply? Specifically: Under the 'ning, which remains active on the' section of grievance_and_disciplinary_procedure.pdf, what are the specific rules, figures, or requirements regarding employee, appeal, disciplinary, sanction?
- **Frozen Expected Facts (from Old Policy):** `['7 working days of', '500 USD', 'employee appeal']`
- **Previous Passing Answer:** Minor policy breaches result in a Stage-1 Formal Written Warning, which remains active on the An employee wishing to raise a formal Stage-1 workplace grievance must submit a written statement via the HR Portal within 15 working days of the triggering incident.
- **New Answer on Modified Docs:** An employee may appeal any disciplinary sanction within 3 working days, and the Appeal Panel rules s result in a Stage-1 Warning active for 9 months. Stage-2 Warnings remain active An employee wishing to raise a formal Stage-1 workplace grievance must submit a
- **Why It Broke:** Fact coverage too low (33%) against expected facts ['7 working days of', '500 USD', 'employee appeal'].

