# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures, cold brew steeping ratios, milk steaming hygiene, croissant dough lamination folds and baking temperatures, and closing cash drawer drops.

## 2. Scope, Audience & Tone
- **Scope:** The document corpus contains recipes and operations manuals related to cafés and bakeries.
- **Target Audience:** Baristas
- **Tone & Persona:** Informative

## 3. Must-Answer Topics (Grounded in Corpus)
- Espresso / Grams / Seconds (Part 1)
- Cold / Brew / Concentrate (Part 2)
- Degrees / Celsius / Steamed (Part 3)
- Artisanal Butter Croissant Dough Recipe
- Croissant Dough Lamination Folds and Baking Temperatures
- Closing Cash Drawer Drops

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures
- cold brew steeping ratios
- milk steaming hygiene
- croissant dough lamination folds and baking temperatures
- closing cash drawer drops

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** I need a café operations and recipe assistant for our baristas that answers questions about espresso extraction doses and brew temperatures
- **FLAGGED GAP:** milk steaming hygiene

## 6. Tool Necessity Audit
- **`csv_lookup`** [REJECTED]: No CSV tables or tabular catalogue lookups required by brief.
- **`calculator`** [REJECTED]: Prose policy/documentation domain does not require arithmetic tool calls.
- **`http_api`** [REJECTED]: Brief does not ask for live weather data; attaching weather API would be a tool-hygiene defect.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **context: Could you provide a summary of the café operations and recipe assistant document?**
  - *Answer:* The document is a guide for baristas, covering espresso extraction doses and brew temperatures, cold brew steeping ratios, milk steaming hygiene, croissant dough lamination folds, and closing cash drawer drops.
- **context: What is the primary focus of the document corpus?**
  - *Answer:* The corpus primarily consists of recipes and operations manuals related to café and bakery.
- **context: How many documents are included in the corpus?**
  - *Answer:* The corpus contains 2 documents.
- **context: What is the average number of characters per document in the corpus?**
  - *Answer:* The average document length is 1230 characters.
- **context: Are there any tables in the corpus?**
  - *Answer:* The corpus is not table-heavy.
