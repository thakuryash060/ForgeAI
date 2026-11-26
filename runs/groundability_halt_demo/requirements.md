# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need an assistant that calculates personal state and federal payroll tax withholdings, provides live NASDAQ stock price trading alerts, drafts court litigation lawsuits against port authorities, and diagnoses occupational medical prescriptions.

## 2. Scope, Audience & Tone
- **Scope:** The assistant will calculate personal state and federal payroll tax withholdings, provide live NASDAQ stock price trading alerts, draft court litigation lawsuits against port authorities, and diagnose occupational medical prescriptions.
- **Target Audience:** The assistant will be used by HR and legal professionals.
- **Tone & Persona:** Professional and informative

## 3. Must-Answer Topics (Grounded in Corpus)
- Personal State and Federal Payroll Tax Calculations
- Live NASDAQ Stock Price Trading Alerts
- Drafting Court Litigation Lawsuits
- Diagnosing Occupational Medical Prescriptions

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- I need an assistant that calculates personal state and federal payroll tax withholdings
- provides live NASDAQ stock price trading alerts
- drafts court litigation lawsuits against port authorities
- diagnoses occupational medical prescriptions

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
- **context: Could you please provide more details on the specific types of personal state and federal payroll tax calculations required for the assistant?**
  - *Answer:* The assistant will calculate personal state and federal payroll tax withholdings based on the provided tax rates and the employee's income.
- **context: What is the process for obtaining live NASDAQ stock price trading alerts?**
  - *Answer:* The assistant will provide live NASDAQ stock price trading alerts by integrating with a financial data source and updating the information in real-time.
- **context: What is the procedure for drafting court litigation lawsuits against port authorities?**
  - *Answer:* The assistant will draft court litigation lawsuits by following the legal procedures outlined in the relevant laws and regulations.
- **context: How does the assistant diagnose occupational medical prescriptions?**
  - *Answer:* The assistant will diagnose occupational medical prescriptions by reviewing the provided medical records and medical history.
- **context: What is the process for calculating the annual paid leave entitlement and carry-over for shore staff?**
  - *Answer:* The assistant will calculate the annual paid leave entitlement and carry-over for shore staff by referring to the provided leave and time-off policy.
