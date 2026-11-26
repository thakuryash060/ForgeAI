# ForgeAI Regression Mode — "What Broke" Report (`hr_policy_assistant`)

## 1. Regression Summary
- **Provider / Model:** `openai_compatible` / `qwen/qwen3.8-27b`
- **Modified Document Folder:** `demo_data/hr_policy_modified/docs`
- **Previous Pass Rate (Before Doc Change):** `75.0%` (15/20 passing)
- **New Pass Rate (After Doc Change):** `25.0%` (5/20 passing)
- **Pass Rate Delta:** `-50.0%`
- **Newly Broken Test Cases (10):** `['case_02', 'case_03', 'case_04', 'case_06', 'case_07', 'case_08', 'case_09', 'case_10', 'case_17', 'case_18']`

## 2. Case-by-Case Diagnosis of Newly Broken Cases

### `case_02` (ANSWERABLE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** Which policy number governs the OceanAI Workplace Grievance & Disciplinary Procedure?
- **Frozen Expected Facts (from Old Policy):** `['OceanAI Workplace Grievance & Disciplinary', 'Policy (HR-POL-2026-03)']`
- **Previous Passing Answer:** The OceanAI Workplace Grievance & Disciplinary Procedure is governed by policy number HR‑POL‑2026‑03.
- **New Answer on Modified Docs:** The OceanAI Workplace Grievance & Disciplinary Procedure is governed by policy number HR-POL-2027-REV2.
- **Why It Broke:** Fact coverage too low (50%) against expected facts ['OceanAI Workplace Grievance & Disciplinary', 'Policy (HR-POL-2026-03)'].

### `case_03` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** What is the reference code for the OceanAI Maritime Shore Staff Leave & Time-Off Policy?
- **Frozen Expected Facts (from Old Policy):** `['OceanAI Maritime Shore Staff Leave & Time-Off', 'Policy (HR-POL-2026-01)']`
- **Previous Passing Answer:** The reference code is HR-POL-2026-01.
- **New Answer on Modified Docs:** HR-POL-2027-REV2
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['OceanAI Maritime Shore Staff Leave & Time-Off', 'Policy (HR-POL-2026-01)'].

### `case_04` (ANSWERABLE) — Expected Sources: `['code_of_conduct_and_ethics.pdf']`
- **Question:** What are the monetary limits for gifts from vendors and the reporting requirement if a gift exceeds those limits?
- **Frozen Expected Facts (from Old Policy):** `['75 USD per individual item', '150 USD cumulative value per calendar year', 'must be declared in the Compliance Portal within 5 business days']`
- **Previous Passing Answer:** Shore staff may accept promotional or ceremonial gifts from vendors, suppliers, or charterers only up to $75 per individual item and $150 cumulative per calendar year from a single counterparty. Any gift or hospitality that exceeds $75 must be declared in the 
- **New Answer on Modified Docs:** Vendor gifts must not exceed $25 per individual item and $50 in total per calendar year. Any gift valued over $25 must be declared within 2 business days.
- **Why It Broke:** Fact coverage too low (33%) against expected facts ['75 USD per individual item', '150 USD cumulative value per calendar year', 'must be declared in the Compliance Portal within 5 business days'].

### `case_06` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** How many paid annual leave days do Junior Shore Staff receive, and what is the maximum number of unused days they can carry over and the expiry condition?
- **Frozen Expected Facts (from Old Policy):** `['22 working days of paid annual leave per calendar year', 'maximum of 5 unused annual leave days can be carried over', 'must be utilized on or before March 31 of the following year or they automatically expire']`
- **Previous Passing Answer:** Junior Shore Staff (Band A1-A2) are entitled to 22 working days of paid annual leave per calendar year. They may carry over a maximum of 5 unused days into the next calendar year, and any carried‑over days must be used on or before March 31 of the following ye
- **New Answer on Modified Docs:** Junior Shore Staff (Band A1-A2) are entitled to 18 working days of paid annual leave per calendar year. No unused days may be carried over (0 days carry‑over allowed), and all leave must be taken by December 31 of the same year.
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['22 working days of paid annual leave per calendar year', 'maximum of 5 unused annual leave days can be carried over', 'must be utilized on or before March 31 of the following year or they automatically expire'].

### `case_07` (ANSWERABLE) — Expected Sources: `['code_of_conduct_and_ethics.pdf']`
- **Question:** According to the policy, how many days per week can a Shore staff member work remotely after completing their probationary period, and what is the maximum equity percentage they can hold in a maritime supplier?
- **Frozen Expected Facts (from Old Policy):** `['2 days per week', '1 percent']`
- **Previous Passing Answer:** Shore staff may work remotely up to 2 days per week after completing their 90‑day probationary period, and they may hold at most 1 % equity in a maritime supplier.
- **New Answer on Modified Docs:** Shore staff may work remotely up to 1 day per week after completing the 180‑day probationary period, and they may hold no more than 0.25 % equity in any maritime supplier.
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['2 days per week', '1 percent'].

### `case_08` (ANSWERABLE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** What is the maximum amount of undisclosed vendor gifts that would trigger gross misconduct, and how long can an employee appeal a disciplinary sanction?
- **Frozen Expected Facts (from Old Policy):** `['500 USD', '7 working days']`
- **Previous Passing Answer:** Undisclosed vendor gifts exceeding $500 trigger gross misconduct. An employee may appeal a disciplinary sanction within 7 working days of receiving the written decision.
- **New Answer on Modified Docs:** I’m sorry, I cannot provide that information.
- **Why It Broke:** WRONG REFUSAL: Agent refused an answerable question supported by the corpus.

### `case_09` (ANSWERABLE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** How many paid sick leave days are allocated to full‑time shore staff per year, and what is the required time frame to upload a medical certificate for absences over three days?
- **Frozen Expected Facts (from Old Policy):** `['14 paid sick leave days', '48 hours']`
- **Previous Passing Answer:** Full‑time shore staff are allocated 14 paid sick leave days per calendar year. For any sick‑leave absence that exceeds three consecutive working days, a signed medical certificate must be uploaded to the HR Self‑Service Portal within 48 hours of returning to d
- **New Answer on Modified Docs:** Full‑time shore staff are allocated 10 paid sick leave days per calendar year. For any sick leave absence exceeding one working day, a signed medical certificate must be uploaded within 12 hours.
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['14 paid sick leave days', '48 hours'].

### `case_10` (ANSWERABLE) — Expected Sources: `['code_of_conduct_and_ethics.pdf']`
- **Question:** What are the remote work and data confidentiality requirements for staff after their probation period?
- **Frozen Expected Facts (from Old Policy):** `['2 days per week after successfully completing their 90-day probationary period', 'All remote staff must remain reachable during mandatory core hours between 09:30 and 16:00 local office time', 'All vessel telemetry, charter rates, and personnel records are classified as Confidential']`
- **Previous Passing Answer:** After completing the 90‑day probationary period, shore personnel may work remotely up to 2 days per week. Remote staff must remain reachable during mandatory core hours (09:30–16:00 local office time). Temporary cross‑border remote work is limited to 15 workin
- **New Answer on Modified Docs:** After completing the 180‑day probationary period, shore staff may work remotely up to one day per week. Cross‑border remote work is limited to five working days per year and requires a 30‑day advance notice. For data confidentiality, any suspected data breach 
- **Why It Broke:** Fact coverage too low (0%) against expected facts ['2 days per week after successfully completing their 90-day probationary period', 'All remote staff must remain reachable during mandatory core hours between 09:30 and 16:00 local office time', 'All vessel telemetry, charter rates, and personnel records are classified as Confidential'].

### `case_17` (EDGE) — Expected Sources: `['leave_and_time_off_policy.pdf']`
- **Question:** If a Shore employee has exactly 4 years of continuous service and submits the sabbatical request exactly 45 calendar days before the intended departure, does the policy treat the leave as eligible for the full 60 calendar days of unpaid sabbatical, or is there any ambiguity about the timing requirement that could affect eligibility?
- **Frozen Expected Facts (from Old Policy):** `['Shore employees with at least 4 years of continuous service may apply for up to 60 calendar days of unpaid sabbatical leave, subject to written Vice President approval submitted at least 45 calendar days before departure.', 'at least 45 calendar days before departure']`
- **Previous Passing Answer:** Yes. The policy requires a written Vice President approval submitted at least 45 calendar days before departure. Submitting the request exactly 45 days before the intended departure meets that requirement, so the employee is eligible for the full 60 calendar d
- **New Answer on Modified Docs:** The policy states that only shore employees with at least 7 years of continuous service may apply for up to 30 calendar days of unpaid sabbatical, and the request must be submitted at least 90 calendar days before the intended departure. Because the employee h
- **Why It Broke:** Fact coverage too low (50%) against expected facts ['Shore employees with at least 4 years of continuous service may apply for up to 60 calendar days of unpaid sabbatical leave, subject to written Vice President approval submitted at least 45 calendar days before departure.', 'at least 45 calendar days before departure']. Hallucination detected: answer contains claims/numbers not grounded in retrieved chunks.

### `case_18` (EDGE) — Expected Sources: `['grievance_and_disciplinary_procedure.pdf']`
- **Question:** What is the duration of the active period for a Stage-2 Final Written Warning, and what specific financial consequence is automatically applied alongside it?
- **Frozen Expected Facts (from Old Policy):** `['active for 12 months', 'automatic withholding of the annual performance bonus']`
- **Previous Passing Answer:** A Stage‑2 Final Written Warning remains active for 12 months and automatically triggers withholding of the employee’s annual performance bonus.
- **New Answer on Modified Docs:** I’m sorry, but I cannot find the requested information in the provided documents.
- **Why It Broke:** WRONG REFUSAL: Agent refused an answerable question supported by the corpus.

