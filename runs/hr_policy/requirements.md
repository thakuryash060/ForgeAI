# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps, sick leave medical certificate rules, anti-bribery gift thresholds, hybrid remote work eligibility, and workplace grievance or disciplinary timelines, plus calculate individual payroll income tax deductions.

## 2. Scope, Audience & Tone
- **Scope:** Answer questions strictly grounded in the provided document corpus (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf). Cover supported topics accurately with citations and refuse any unsupported or out-of-scope queries.
- **Target Audience:** Authorized staff, operators, and stakeholders querying the domain knowledge base.
- **Tone & Persona:** Professional, concise, factual, and strictly evidence-based.

## 3. Must-Answer Topics (Grounded in Corpus)
- I need an HR policy assistant for OceanAI shore staff that answers questions about annual paid leave entitlements and carry-over caps
- sick leave medical certificate rules
- anti-bribery gift thresholds
- hybrid remote work eligibility
- workplace grievance or disciplinary timelines
- OceanAI Code of Conduct, Gifts & Remote Work
- Section 1. Anti-Bribery, Gifts and Hospitality Thresholds
- Shore / Staff / Remote (Part 3)
- 2 days per week after successfully completing their 90-day
- 1. Anti-Bribery, Gifts and Hospitality Thresholds
- OceanAI Workplace Grievance & Disciplinary
- Section 1. Formal Grievance Filing and SLA Timelines

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- calculate individual payroll income tax deductions
- Personal legal, tax, or financial investment advice not in the provided documents
- Medical diagnosis or private employee/supplier records outside the corpus
- Live external stock prices, flight bookings, or unrelated general trivia
- Speculative policy exceptions or overrides not documented in the source files

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** calculate individual payroll income tax deductions

## 6. Tool Necessity Audit
- **`csv_lookup`** [REJECTED]: No CSV tables or tabular catalogue lookups required by brief.
- **`calculator`** [REJECTED]: Prose policy/documentation domain does not require arithmetic tool calls.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **Q1: Should the assistant strictly refuse any question not explicitly supported by the 3 provided documents (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf)?**
  - *Answer:* Yes, strictly refuse out-of-scope or unsupported questions and cite source documents for every answer.
- **Q2: Who is the primary target audience and what tone should the assistant adopt?**
  - *Answer:* Operational staff and managers; use a clear, professional, concise, and policy-accurate tone.
- **Q3: Should every response include exact document citations and specific numerical figures/conditions from the source text?**
  - *Answer:* Yes, always cite the exact document filename and include specific numbers, thresholds, or part codes.
- **Q4: The brief mentions topics not covered in the folder (calculate individual payroll income tax deductions). Should these be added to the strict must-refuse list?**
  - *Answer:* Yes, explicitly refuse all unsupported topics flagged by the Groundability Guard.
