# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need an assistant that calculates personal state and federal payroll tax withholdings, provides live NASDAQ stock price trading alerts, drafts court litigation lawsuits against port authorities, and diagnoses occupational medical prescriptions.

## 2. Scope, Audience & Tone
- **Scope:** Define the assistant's functional boundaries based on the HR policy corpus, explicitly refusing unsupported capabilities.
- **Target Audience:** Developers and compliance officers building the AI system for the requester.
- **Tone & Persona:** Formal, precise, and compliance‑focused.

## 3. Must-Answer Topics (Grounded in Corpus)

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- calculates personal state and federal payroll tax withholdings
- provides live NASDAQ stock price trading alerts
- drafts court litigation lawsuits against port authorities
- diagnoses occupational medical prescriptions
- I need an assistant that calculates personal state and federal payroll tax withholdings

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** calculates personal state and federal payroll tax withholdings
- **FLAGGED GAP:** provides live NASDAQ stock price trading alerts
- **FLAGGED GAP:** drafts court litigation lawsuits against port authorities
- **FLAGGED GAP:** diagnoses occupational medical prescriptions
- **FLAGGED GAP:** I need an assistant that calculates personal state and federal payroll tax withholdings

## 6. Tool Necessity Audit
- **`csv_lookup`** [REJECTED]: No CSV tables or tabular catalogue lookups required by brief.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **Q1: Which state(s) and federal tax rules should the payroll tax calculations follow?**
  - *Answer:* Use standard US federal tax tables and California state tax rules.
- **Q2: What criteria should trigger a NASDAQ stock price trading alert (e.g., price change percentage, specific symbols, time intervals)?**
  - *Answer:* Alert when any NASDAQ-listed stock moves more than 5% in a day.
- **Q3: In which legal jurisdiction(s) should the drafted court litigation lawsuits be filed against port authorities?**
  - *Answer:* File in the United States District Court for the Southern District of California.
- **Q4: Should the occupational medical prescription diagnosis be limited to specific professions or conditions?**
  - *Answer:* Focus on general occupational health issues for maritime shore staff.
- **Q5: What level of confidentiality and data handling policy must the assistant follow when processing personal payroll and medical information?**
  - *Answer:* Adhere to GDPR and HIPAA standards with encrypted storage and no data retention beyond the session.
