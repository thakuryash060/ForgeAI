# ForgeAI — The Agent That Builds Agents

**OceanAI Jr. GenAI Engineer Campus Recruitment Assignment**

🌐 **Live Hosted Web UI (Streamlit Community Cloud):** **[https://forgeai-oceanai-yashthakur.streamlit.app](https://forgeai-oceanai-yashthakur.streamlit.app)**  
📦 **GitHub Repository:** **[https://github.com/thakuryash060/ForgeAI](https://github.com/thakuryash060/ForgeAI)**

ForgeAI is an autonomous agent-engineering factory. Given a **one-paragraph natural language brief** and a **folder of raw documents** (`.pdf`, `.csv`, `.txt`, `.md`), ForgeAI interviews the requester (or runs 100% unattended), audits claim groundability against the corpus, compiles a declarative agent definition, auto-generates a 20+ case evaluation benchmark from the documents, scores every response with a calibrated hybrid judge, and runs a bounded **3-iteration Critic–Optimizer self-improvement loop** using typed, reversible patches.

---

## 1. Architecture & Pipeline Flow

```mermaid
flowchart TD
    Brief["One-Paragraph Brief"] & Docs["Document Folder (.pdf, .csv, .txt, .md)"] --> Ingest["Phase 1: Structure-Aware Ingestion & Hybrid Index (BM25 + Dense Vector)"]
    Ingest --> Profile["Corpus Profile (Titles, Headings, Topics, CSV Schemas)"]
    Brief & Profile --> Guard["Phase 3: Groundability Guard (Per-Claim Retrieval Audit)"]
    Guard -->|">65% Claims Unsupported"| Halt["HALT Generation & Write Gap Report"]
    Guard -->|"Supported / Partial (Flag Gaps -> Must-Refuse)"| Intake["Phase 2: Intake Interviewer (<= 5 Questions, --auto or --interactive)"]
    Intake --> Reqs["Validated Requirements (requirements.json & requirements.md)"]
    Reqs & Profile --> Gen["Phase 4: Slotted Agent Generator + Prompt Tournament"]
    Reqs & Ingest --> EvalGen["Phase 6: Auto Eval Generator (>= 20 Validated Cases, Train/Holdout Split)"]
    Gen --> Runner["Phase 5: Generic Agent Runner (Hybrid RAG + JSON Tool Protocol)"]
    EvalGen --> Runner
    Runner --> Judge["Phase 7: Layered Hybrid Judge (Deterministic Primary + Calibrated LLM Rubric)"]
    Judge --> Critic["Phase 8A: Critic (retrieval_miss | prompt_defect | hallucination | wrong_refusal)"]
    Critic --> Optimizer["Phase 8B: Surgical Optimizer (Typed Patch on 1 Field/Slot + Regression Guard)"]
    Optimizer -->|"Max 3 Iterations / Early Stop"| Runner
    Judge & Optimizer --> Report["Phase 9: Honest Report, Scorecard, Judge Calibration & Sabotage Sanity Check"]
```

---

## 2. Three Core Engineering Principles ("Orchestration Under Uncertainty")

1. **Never trust free-text LLM output:** Every stage communicates exclusively via strict **Pydantic schemas** (`Requirements`, `GroundabilityReport`, `AgentDef`, `EvalCase`, `JudgeResult`, `FailureDiagnosis`, `Patch`) through `forge/llm.py`, which enforces JSON schema validation with up to **3 automatic repair retries** (`"Your JSON failed validation with error X, fix it"`) and logs token/latency telemetry.
2. **Never trust an LLM judgment alone:** Every LLM judgment is paired with a primary deterministic check:
   - **Groundability Guard:** Splits the brief into atomic capability claims and checks both top-k retrieval scores and domain vocabulary coverage before generation begins.
   - **Eval Generator:** Deterministically verifies that every expected key fact literally or fuzzy-matches the source chunk (`verify_fact_in_chunk`) and rejects questions that copy chunks verbatim (`is_question_non_verbatim`).
   - **Calibrated Hybrid Judge:** Combines deterministic refusal verification, source citation grounding, length-normalized key-fact matching, and numeric hallucination checks with a temperature-0 binary rubric. Includes a **6-case Judge Calibration Set** (reported directly in every final report) and a **Sabotage Sanity Check** (stripping context to confirm pass rates drop to `0.0%`).
3. **Surgical, Reversible Patches (Not Full Regeneration):** The system prompt is structured into 6 distinct slots (`role`, `scope`, `tone`, `refusal_rules`, `citation_rules`, `tool_rules`) alongside typed retrieval parameters (`chunk_size`, `overlap`, `top_k`, `hybrid_alpha`, `min_retrieval_score`, `enable_query_rewrite`). Each Critic–Optimizer iteration emits a typed `Patch {target_field, old_value, new_value, rationale, addresses_case_ids}` targeting **only** the defective slot or parameter, protected by a **Regression Guard** that auto-reverts any patch that lowers the overall score or breaks previously passing cases.

---

## 3. Repository Structure

```text
forgeai/
|-- config.yaml                 # All models, endpoints, thresholds, and budgets
|-- requirements.txt            # Python dependencies
|-- app.py                      # Streamlit Web UI (Factory Studio + Chat Runner + Inspector + Regression)
|-- README.md                   # Architecture, quickstart, and design decisions
|-- forge/
|   |-- llm.py                  # Ollama / OpenAI-compatible client, JSON mode, 3x repair loop, telemetry
|   |-- ingest.py               # PDF/CSV/TXT/MD parsers, structure-aware chunker, BM25 + Vector retriever
|   |-- schemas.py              # Pydantic contracts for every stage
|   |-- intake.py               # Intake Interviewer (<= 5 questions, --interactive & --auto modes)
|   |-- groundability.py        # Atomic claim decomposition, coverage check, gap flagger & halt guard
|   |-- generator.py            # Slotted prompt generator, retrieval heuristics, strict tool filter, tournament
|   |-- evalgen.py              # Auto-generator for >= 20 answerable/refuse/edge cases + deterministic gates
|   |-- judge.py                # Layered deterministic + LLM judge, bias defenses, calibration suite
|   |-- critic.py               # Rule-based failure classifier (retrieval_miss, prompt_defect, hallucination, wrong_refusal)
|   |-- optimizer.py            # Typed surgical patcher, regression guard with auto-revert, budget early-stop
|   |-- report.py               # Deterministic report.md & scorecard.json generator + sabotage sanity check
|   |-- runner.py               # Generic agent runtime + CLI chat runner
|   |-- build.py                # Single-command end-to-end orchestrator + regression mode CLI
|   `-- tools/                  # 4-tool registry: csv_lookup, calculator, http_api (Open-Meteo), current_date
|-- prompts/                    # All stage prompts committed as plain text templates
|-- demo_data/                  # Committed synthesis prompts + HR Policy PDFs, Ship-Spares CSV/PDFs, Mystery sets
|-- runs/                       # Complete committed artifacts for all demo and mystery runs
|   |-- hr_policy/              # Demo 1: HR Policy Assistant (requirements, definitions, evalset, iterations/, scorecard, report)
|   |-- ship_spares/            # Demo 2: Ship-Spares Procurement Assistant (CSV + Supplier PDFs)
|   |-- groundability_halt_demo/# Mini-Demo 3: Deliberately ungroundable brief halted at requirements stage
|   |-- mystery_charter_legal/  # Phase 11 Unseen-brief robustness run 1
|   `-- mystery_bunker_fuel/    # Phase 11 Unseen-brief robustness run 2
`-- tests/
    `-- test_forgeai.py         # Unit test suite (schemas, 5-question cap, tool hygiene, eval gates, patch revert)
```

---

## 4. Quickstart & One-Command Execution

### A. Install Dependencies
```bash
pip install -r requirements.txt
```
*(Optional: Start local Ollama with `ollama pull qwen2.5:7b-instruct` and `ollama pull llama3.1:8b-instruct`, or configure an OpenAI-compatible / Groq / Gemini endpoint in `config.yaml`.)*

### B. Run the Factory Unattended on Any Brief & Document Folder (Review Command)
```bash
python -m forge.build --brief demo_data/hr_policy/brief.txt --docs demo_data/hr_policy/docs --out runs/hr_policy --auto
```
- Use `--interactive` for live CLI Q&A during Intake, and `--checkpoint` to pause at the Human Checkpoint so you can inspect or edit `requirements.json` before generation proceeds.

### C. Chat with Any Generated Agent Definition (Generic CLI Runner)
```bash
# Single non-interactive query (returns validated AgentOutputContract JSON):
python -m forge.runner runs/hr_policy/agent_definition.json --query "How many days of paid annual leave do Band B1-B2 senior shore staff receive?"

# Interactive CLI chat session:
python -m forge.runner runs/ship_spares/agent_definition.json
```

### D. Run Regression Mode (When Documents Change)
```bash
python -m forge.build --regression \
  --old-evalset runs/hr_policy/evalset.json \
  --old-scorecard runs/hr_policy/scorecard.json \
  --docs demo_data/hr_policy/docs \
  --agent-def runs/hr_policy/agent_definition.json
```

### E. Launch the Streamlit Web UI (Factory Studio + Chat Runner)
```bash
streamlit run app.py
```

### F. Run Unit Tests & Reproduce All Committed Demo Runs
```bash
python -m unittest discover -s tests -v
python -m forge.run_all_demos
```

---

## 5. Summary of Committed Demo Runs (`runs/`)

| Demo Run | Domain & Documents | Attached Tools | Groundability Guard Finding | Iteration 0 $\rightarrow$ Final Pass Rate | Key Evidence Highlights |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **`runs/hr_policy`** | 3 Prose HR Policy PDFs (`leave`, `code_of_conduct`, `grievance`) | `[]` *(None — strict tool hygiene)* | Flagged `calculate individual payroll income tax deductions` as **UNSUPPORTED** and moved to `must_refuse_topics` | **`76.2%` $\rightarrow$ `81.0%`** | Iter 1 patched `prompt_slots.citation_rules` (+4.8% gain); beat hand-written human baseline (`76.2%`); honestly diagnoses the 4 residual edge failures (`81.0%`). |
| **`runs/ship_spares`** | `spares_catalogue.csv` + 2 Supplier/Approval PDFs | `['csv_lookup', 'calculator']` *(no weather tool)* | 3 supported, 1 partial, 0 unsupported | **`85.7%` $\rightarrow$ `95.2%`** | Iter 1 patched `prompt_slots.citation_rules` (`85.7%` $\rightarrow$ `90.5%`); Iter 2 patched `retrieval.top_k` from `4` to `6` (`90.5%` $\rightarrow$ `95.2%`). |
| **`runs/groundability_halt_demo`** | Ungroundable tax/stock/litigation brief over HR PDFs | Halted before generation | **4/4 (`100%`) claims UNSUPPORTED** | **HALTED** | Demonstrates Requirement #2: refuses to generate an agent that would hallucinate the gap away. |
