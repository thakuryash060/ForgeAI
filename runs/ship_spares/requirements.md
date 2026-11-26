# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV, calculates multi-unit order totals and supplier volume discounts, checks lead times and late-delivery penalties, and enforces our monetary procurement approval tiers.

## 2. Scope, Audience & Tone
- **Scope:** The requirements are for a ship-spares procurement assistant that looks up marine engine and deck spare parts from a catalogue CSV, calculates multi-unit order totals and supplier volume discounts, checks lead times and late-delivery penalties, and enforces monetary procurement approval tiers.
- **Target Audience:** Fleet technical superintendents
- **Tone & Persona:** Business

## 3. Must-Answer Topics (Grounded in Corpus)
- marine engine spare parts
- deck spare parts
- catalogue CSV lookup
- multi-unit order totals
- supplier volume discounts
- lead times
- late-delivery penalties
- monetary procurement approval tiers

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV
- checks lead times and late-delivery penalties

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** I need a ship-spares procurement assistant for our fleet technical superintendents that looks up marine engine and deck spare parts from our catalogue CSV
- **FLAGGED GAP:** checks lead times and late-delivery penalties

## 6. Tool Necessity Audit
- **`csv_lookup`** [ATTACHED]: Corpus contains CSV table(s) (spares_catalogue.csv) requiring exact row/column lookup.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **context: What specific parts and subsystems do the ship-spares procurement assistant need to look up from the catalogue CSV?**
  - *Answer:* The assistant needs to look up marine engine and deck spare parts from the catalogue CSV.
- **context: How does the assistant calculate multi-unit order totals and supplier volume discounts?**
  - *Answer:* The assistant calculates multi-unit order totals by summing the quantities of the parts ordered. Volume discounts are applied based on the supplier's approved volume discount tiers.
- **context: What is the process for checking lead times and late-delivery penalties?**
  - *Answer:* The assistant checks the lead times and late-delivery penalties by reviewing the lead time days and any applicable late-delivery penalties in the supplier terms and discounts document.
- **context: How does the assistant enforce monetary procurement approval tiers?**
  - *Answer:* The assistant enforces monetary procurement approval tiers by reviewing the monetary requisition approval tiers and ensuring that the orders meet the specified approval criteria.
- **context: What is the process for checking the criticality class of parts in the catalogue CSV?**
  - *Answer:* The assistant checks the criticality class of parts in the catalogue CSV to ensure that the parts are appropriately prioritized and ordered.
