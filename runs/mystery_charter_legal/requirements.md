# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need a charterparty legal assistant that answers questions on laytime commencement, demurrage rates, despatch discounts, and force majeure notice deadlines from our standard voyage charter handbook.

## 2. Scope, Audience & Tone
- **Scope:** legal assistant for charterparty questions
- **Target Audience:** charterers and lessors
- **Tone & Persona:** informative

## 3. Must-Answer Topics (Grounded in Corpus)
- Standard Voyage Charterparty Laytime & Demurrage Rules
- 1. Notice of Readiness (NOR) and Laytime Commencement
- 2. Demurrage Rates and Despatch Settlement
- 3. Force Majeure Notice Deadlines

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- out-of-scope domains
- unsupported claims

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** claims

## 6. Tool Necessity Audit
- **`csv_lookup`** [REJECTED]: No CSV tables or tabular catalogue lookups required by brief.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **default: Could you provide an example of a laytime commencement clause from the standard voyage charterparty?**
  - *Answer:* Certainly, a typical laytime commencement clause might look like this: 'The laytime shall commence on the first day of the voyage and shall be calculated from the time of the vessel's departure from the port of loading until the vessel's arrival at the port of discharge.'
- **default: What is the difference between demurrage rates and despatch settlement, and how are they calculated?**
  - *Answer:* Demurrage rates are the charges for delay in loading or unloading, while despatch settlement is the payment for the time and expenses incurred in the delivery of goods. The rates are typically calculated based on a percentage of the freight or a fixed amount per hour.
- **default: What is the significance of force majeure notice deadlines in a charterparty, and how are they determined?**
  - *Answer:* Force majeure notice deadlines are the time limits within which the charterer must provide a notice of force majeure to the lessor. These deadlines are determined by the charterparty and are crucial for the charterer's rights to claim force majeure.
- **default: How are laytime and demurrage rates typically determined in a standard voyage charterparty?**
  - *Answer:* Laytime and demurrage rates are usually determined based on the terms specified in the charterparty, which may include a fixed period of laytime and a rate for demurrage. The rates are often calculated based on the vessel's speed and the distance of the voyage.
- **default: What is the process for tendering a notice of readiness (NOR) in a standard voyage charterparty?**
  - *Answer:* The process for tendering a notice of readiness (NOR) typically involves the charterer providing the lessor with a written notice that the vessel is ready for loading or unloading. The notice must be tendered between 08:00 and 17:00 local port time Monday through Friday.
