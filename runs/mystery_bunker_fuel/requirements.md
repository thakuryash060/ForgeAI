# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> Build an assistant for fleet bunker operators that checks ISO-8217 marine fuel sulfur limits, drip sample retention durations, and port fuel grade prices from our bunker table.

## 2. Scope, Audience & Tone
- **Scope:** fleet bunker operators
- **Target Audience:** fleet bunker operators
- **Tone & Persona:** informative

## 3. Must-Answer Topics (Grounded in Corpus)
- 1. MARPOL Annex VI Sulfur Limits
- drip sample retention durations
- port fuel grade prices

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- out-of-scope
- unsupported claims

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** out-of-scope
- **FLAGGED GAP:** unsupported claims

## 6. Tool Necessity Audit
- **`csv_lookup`** [ATTACHED]: Corpus contains CSV table(s) (port_bunker_prices.csv) requiring exact row/column lookup.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **context: Could you provide a brief overview of the MARPOL Annex VI Sulfur Limits and their application in the context of marine fuel sulfur content?**
  - *Answer:* The MARPOL Annex VI Sulfur Limits regulate the sulfur content of marine fuels to reduce air pollution. Globally, VLSFO must not exceed 0.50 percent mass-by-mass sulfur content, and in Emission Control Areas (ECA), Marine Gas Oil (LSMGO) must not exceed 0.10 percent mass-by-mass sulfur content.
- **context: What is the difference between VLSFO and Marine Gas Oil (LSMGO) in terms of sulfur content and their application in the bunker table?**
  - *Answer:* VLSFO (Very Low Sulfur Fuel Oil) must not exceed 0.50 percent mass-by-mass sulfur content globally, while LSMGO (Marine Gas Oil) must not exceed 0.10 percent mass-by-mass sulfur content in Emission Control Areas (ECA).
- **context: How do the drip sample retention durations affect the fuel quality inspection process in the bunker table?**
  - *Answer:* The drip sample retention duration is crucial for ensuring that the fuel sample is representative of the actual fuel in the bunker. It helps in detecting any contamination or degradation of the fuel.
- **context: What is the significance of the port code and port name in the port bunker prices dataset?**
  - *Answer:* The port code and port name are used to identify the specific location and fuel grade of the bunker. This information is crucial for determining the correct price per metric ton of the fuel.
- **context: How does the price per metric ton of the fuel grade affect the overall cost of the fuel in the bunker table?**
  - *Answer:* The price per metric ton of the fuel grade directly affects the overall cost of the fuel in the bunker table. Higher fuel grades can increase the cost per metric ton, which is a significant factor in the pricing of the fuel.
