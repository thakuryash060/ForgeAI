# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need an assistant that calculates personal state and federal payroll tax withholdings, provides live NASDAQ stock price trading alerts, drafts court litigation lawsuits against port authorities, and diagnoses occupational medical prescriptions.

## 2. Scope, Audience & Tone
- **Scope:** Answer questions strictly grounded in the provided document corpus (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf). Cover supported topics accurately with citations and refuse any unsupported or out-of-scope queries.
- **Target Audience:** Authorized staff, operators, and stakeholders querying the domain knowledge base.
- **Tone & Persona:** Professional, concise, factual, and strictly evidence-based.

## 3. Must-Answer Topics (Grounded in Corpus)
- gifts
- remote
- work
- grievance
- written
- within
- leave
- days
- paid

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- I need an assistant that calculates personal state and federal payroll tax withholdings
- provides live NASDAQ stock price trading alerts
- drafts court litigation lawsuits against port authorities
- diagnoses occupational medical prescriptions
- Personal legal, tax, or financial investment advice not in the provided documents
- Medical diagnosis or private employee/supplier records outside the corpus
- Live external stock prices, flight bookings, or unrelated general trivia
- Speculative policy exceptions or overrides not documented in the source files

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** I need an assistant that calculates personal state and federal payroll tax withholdings
- **FLAGGED GAP:** provides live NASDAQ stock price trading alerts
- **FLAGGED GAP:** drafts court litigation lawsuits against port authorities
- **FLAGGED GAP:** diagnoses occupational medical prescriptions

## 6. Tool Necessity Audit
- **`csv_lookup`** [REJECTED]: No CSV tables or tabular catalogue lookups required by brief.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **Q1: Should the assistant strictly refuse any question not explicitly supported by the 3 provided documents (code_of_conduct_and_ethics.pdf, grievance_and_disciplinary_procedure.pdf, leave_and_time_off_policy.pdf)?**
  - *Answer:* Yes, strictly refuse out-of-scope or unsupported questions and cite source documents for every answer.
- **Q2: Who is the primary target audience and what tone should the assistant adopt?**
  - *Answer:* Operational staff and managers; use a clear, professional, concise, and policy-accurate tone.
- **Q3: Should every response include exact document citations and specific numerical figures/conditions from the source text?**
  - *Answer:* Yes, always cite the exact document filename and include specific numbers, thresholds, or part codes.
- **Q4: The brief mentions topics not covered in the folder (I need an assistant that calculates personal state and federal payroll tax withholdings; provides live NASDAQ stock price trading alerts; drafts court litigation lawsuits against port authorities; diagnoses occupational medical prescriptions). Should these be added to the strict must-refuse list?**
  - *Answer:* Yes, explicitly refuse all unsupported topics flagged by the Groundability Guard.
