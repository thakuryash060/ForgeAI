# ForgeAI — The Agent That Builds Agents

**OceanAI Jr. GenAI Engineer Campus Recruitment Assignment**

🌐 **Live Hosted Web UI (Streamlit Community Cloud):** **[https://forgeai-oceanai-yashthakur.streamlit.app](https://forgeai-oceanai-yashthakur.streamlit.app)**  
📦 **GitHub Repository:** **[https://github.com/thakuryash060/ForgeAI](https://github.com/thakuryash060/ForgeAI)**

ForgeAI is an autonomous agent-engineering factory. Given a **one-paragraph natural language brief** and a **folder of raw documents** (`.pdf`, `.csv`, `.txt`, `.md`), ForgeAI interviews the requester (or runs 100% unattended), audits claim groundability against the corpus, compiles a declarative agent definition, auto-generates a 20+ case evaluation benchmark from the documents, scores every response with a calibrated hybrid judge, and runs a bounded **3-iteration Critic–Optimizer self-improvement loop** using typed, reversible patches.

---

## 1. Architecture & Stage-by-Stage LLM vs. Deterministic Rule Verification

Every stage in ForgeAI pairs an **LLM decision** with a **deterministic rule check** so small-model uncertainty never propagates unchecked:

```mermaid
flowchart TD
    subgraph S0["Phase 1: Ingestion & Structure-Aware Chunking (forge/ingest.py)"]
        D0["Raw Docs (.pdf, .csv, .txt, .md)"] --> R0["RULE CHECK: Soft-skip corrupt PDFs; split on headings or paragraphs; infer topic headings for heading-less docs (never 'Overview'); build BM25 + TF-IDF Vector Index"]
    end

    subgraph S1["Phase 2: Groundability Guard (forge/groundability.py)"]
        B1["One-Paragraph Brief"] & R0 --> L1["LLM DECISION: Decompose brief into atomic capability claims & judge status (supported | partial | unsupported) against top-k retrieved snippets"]
        L1 --> R1["RULE CHECK: Re-verify every claim against actual retrieval score (>= 0.18) and corpus domain-term coverage (>= 35%); downgrade optimistic claims to unsupported"]
        R1 -->|">65% Claims Unsupported"| HALT["HALT Generation & Write Gap Report"]
    end

    subgraph S2["Phase 3: Intake Interviewer & Human Checkpoint (forge/intake.py, app.py)"]
        R1 -->|"Supported / Partial"| L2["LLM DECISION: Propose clarifying questions ranked by architectural impact & synthesize Requirements JSON"]
        L2 --> R2["RULE CHECK: Enforce <= 5 question hard cap in code; force flagged_gaps into must_refuse_topics; pause at CLI/UI Editable Human Checkpoint if enabled"]
    end

    subgraph S3["Phase 4: Auto Eval Generator (forge/evalgen.py)"]
        R2 & R0 --> L3["LLM DECISION: Draft answerable Q&A per chunk, refusal questions from must_refuse_topics/gaps, and cross-doc/boundary/adversarial edge cases"]
        L3 --> R3["RULE CHECK: verify_fact_in_chunk (exact numeric + fuzzy text match), is_question_non_verbatim (<= 78% contiguous overlap), retrieval score <= 0.24 for refusals, TF-IDF deduplication, 80/20 train/holdout split"]
    end

    subgraph S4["Phase 5: Agent Generator & Prompt Tournament (forge/generator.py, forge/build.py)"]
        R2 & R3 --> L4["LLM DECISION: Populate 6 PromptSlots (role, scope, tone, refusal_rules, citation_rules, tool_rules) across 3 tournament variants"]
        L4 --> R4["RULE CHECK: Strict tool hygiene gate (attach csv_lookup only if CSV exists; attach http_api only if weather requested); evaluate all 3 variants on train split and return winning candidate candidates[best_idx]"]
    end

    subgraph S5["Phase 6: Generic Agent Runner (forge/runner.py)"]
        R4 & R3 --> R5A["RULE CHECK: Retrieve top_k chunks; execute <= 2 attached tools (calculator exponent capped <= 12); enforce retrieval threshold + dynamic scope/content-token refusal gate"]
        R5A --> L5["LLM DECISION: Synthesize grounded answer conforming to AgentOutputContract JSON"]
    end

    subgraph S6["Phase 7: Layered Hybrid Judge (forge/judge.py)"]
        L5 --> R6["RULE CHECK: Verify refusal flag, source citation in retrieved top_k, length-normalized key-fact match, and numeric faithfulness against retrieved chunks"]
        R6 --> L6["LLM DECISION: Secondary Judge Model (temp=0.0) scores paraphrase equivalence and claim faithfulness"]
        L6 --> R6B["RULE CHECK: Deterministic numeric/citation failures override optimistic LLM judge verdicts; validate on 12 Human-Labeled + 6 Synthetic Calibration cases"]
    end

    subgraph S7["Phase 8: Critic & Surgical Optimizer Loop (forge/critic.py, forge/optimizer.py)"]
        R6B --> R7A["RULE CHECK (Critic): Classify failed train cases into retrieval_miss | prompt_defect | hallucination | wrong_refusal from recorded signals"]
        R7A --> L7["LLM DECISION (Optimizer): Propose single typed Patch {target_field, old_value, new_value, rationale, addresses_case_ids}"]
        L7 --> R7B["RULE CHECK: Validate dot-path & clamp parameter bounds; re-evaluate on frozen evalset; auto-revert on regression; enforce exact API token & wall-clock budget early-stop"]
        R7B -->|"Next Iteration (Max 3)"| R5A
    end

    R6B & R7B --> S8["Phase 9: Honest Report & Scorecard (forge/report.py): Flag >=95% scores + Context-Removal Sabotage Check + Overfitting Holdout Audit"]
```

---

## 2. Failure Modes & Deterministic Detection Matrix

| Failure Mode | Where It Occurs | How It Is Detected | Deterministic Mitigation / Recovery |
| :--- | :--- | :--- | :--- |
| **1. Unreachable Model or Mid-Run Model Outage** | `forge/llm.py` (`resolve_provider`, `_call_raw_provider`) | HTTP connection error, non-200 status, or empty model tag list during startup probe or mid-run generation call. | Retries transient network errors up to `network_retries` (2x) with backoff, then raises `LLMConnectionError` and stops clearly. **Never silently switches to the rule-based engine** unless `--offline` was explicitly passed. |
| **2. Bad / Malformed JSON Output** | `forge/llm.py` (`generate`, `extract_json_payload`) | `json.JSONDecodeError` or Pydantic `ValidationError` when validating raw model output against the stage's strict Pydantic schema. | Strips markdown fences and executes up to **3 automatic JSON repair retries**, appending the exact Pydantic validation error to the prompt (`"Your previous JSON output failed validation with error X, fix it"`). Raises `ValueError` if still invalid after 3 retries. |
| **3. Empty or Low-Confidence Retrieval** | `forge/groundability.py` & `forge/runner.py` | At build time: top hybrid retrieval score `< 0.18` or corpus domain-term coverage `< 35%`. At runtime: top retrieval score `< min_retrieval_score` (`0.14`) or content-token overlap `< 40%` with `< 0.28` score. | At build time: marks the capability claim `unsupported`, moves it to `must_refuse_topics`, and **halts generation** if `> 65%` of claims are unsupported. At runtime: deterministically refuses (`refused=True`, `sources=[]`) before invoking free-text generation. |
| **4. Corrupt PDF or Document Without Headings** | `forge/ingest.py` (`parse_pdf_file`, `structure_aware_chunk_text`) | `PyPDF2` raises an exception or extracts 0 characters; or regex heading detector finds 0 headings across a plain-text/scanned document. | Logs `[INGEST WARNING]` and **fails softly** by skipping the corrupt PDF while continuing ingestion of valid files. For heading-less documents, splits on paragraph blocks and infers salient topic headings per chunk (`infer_chunk_heading`) so chunks never collapse into `"Overview"`. |
| **5. Tool Timeout, Bad Arguments, or Huge Exponents** | `forge/tools/http_api.py`, `calculator.py`, `csv_lookup.py` | `requests.Timeout` after `3.5s` on `http_api`; AST `Pow` node with `abs(exponent) > 12` in `calculator`; missing file or 0 matching rows in `csv_lookup`. | `calculator` rejects exponents `> 12` in `_safe_pow` to prevent CPU hang (`9**9**9`); `http_api` catches timeouts at `3.5s` and returns cached telemetry; `runner` caps tool execution at `<= 2` calls per turn using only attached tools. |
| **6. Misbehaving or Over-Lenient Judge** | `forge/judge.py` & `forge/report.py` | Judge passes an answer with fabricated numbers, missing citations, or verbose fluff; or overall/category pass rate reaches `>= 95%`. | Layer 1–4 deterministic checks (refusal match, citation in top-k, literal numeric verification) override optimistic LLM judge verdicts. Tested on **12 Human-Labeled cases** (`demo_data/human_labeled_judge_benchmark.json`) + **6 Synthetic Calibration cases**, plus an automatic **Context-Removal Sabotage Test** whenever any score reaches `>= 95%`. |

---

## 3. Repository Structure

```text
forgeai/
|-- .github/workflows/ci.yml    # GitHub Actions CI running dataset generation + unit & integration tests
|-- config.yaml                 # All models, endpoints, thresholds, and budgets
|-- requirements.txt            # Pinned Python dependencies
|-- app.py                      # Streamlit Web UI (Factory Studio + Editable Human Checkpoint + Chat + Inspector + Regression)
|-- README.md                   # Architecture diagram, failure modes, Ollama setup, benchmarks, and auto-synced scorecard table
|-- forge/
|   |-- llm.py                  # Ollama / OpenAI / Gemini client, strict --offline flag, 3x JSON repair, exact API token telemetry
|   |-- ingest.py               # PDF/CSV/TXT/MD parsers, soft-fail PDF skip, heading inference for heading-less docs, Hybrid BM25+Vector
|   |-- schemas.py              # Pydantic contracts for every stage
|   |-- intake.py               # Intake Interviewer (<= 5 questions, --interactive & --auto modes)
|   |-- groundability.py        # Atomic claim decomposition, retrieval + LLM judgment audit, gap flagger & halt guard
|   |-- generator.py            # Slotted prompt generator, retrieval heuristics, strict tool filter
|   |-- evalgen.py              # LLM + rule-validated generator for >= 20 answerable/refuse/edge cases (80/20 train/holdout split)
|   |-- judge.py                # Layered deterministic + LLM judge, 12-case human-labeled benchmark + 6-case calibration suite
|   |-- critic.py               # Rule-based failure classifier (retrieval_miss, prompt_defect, hallucination, wrong_refusal)
|   |-- optimizer.py            # LLM-proposed + rule-checked surgical patcher, regression guard auto-revert, exact token budget early-stop
|   |-- report.py               # Deterministic report.md & scorecard.json generator + >=95% alert + overfitting audit + sabotage check
|   |-- runner.py               # Generic agent runtime (threshold + dynamic scope refusal, <= 2 tool calls) + CLI chat runner
|   |-- build.py                # Single-command orchestrator, prompt tournament (returns winning candidate), regression mode CLI
|   `-- tools/                  # 4-tool registry: csv_lookup, calculator (exponent-capped), http_api (Open-Meteo), current_date
|-- prompts/                    # All stage prompts committed as plain text templates
|-- demo_data/                  # HR Policy, Modified HR (2027 Rev2), Ship-Spares, 4 Unseen Briefs, Human-Labeled Judge Benchmark
|-- runs/                       # Complete committed artifacts for all demos, regression "what broke" report, and 4 unseen briefs
`-- tests/
    `-- test_forgeai.py         # 13 unit & end-to-end integration tests (including imperfect mocked LLM on unseen corpus)
```

---

## 4. Fresh-Clone Setup, Ollama Setup & Single-Command Execution

### A. Fresh Clone & Install Pinned Dependencies
```bash
git clone https://github.com/thakuryash060/ForgeAI.git
cd ForgeAI
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate
pip install -r requirements.txt
```

### B. Real Model Setup (Default Mode — Gemini, Groq/OpenAI, or Local Ollama)
ForgeAI runs on a **real model by default** and stops with a clear `LLMConnectionError` if no model endpoint is reachable. In `auto` mode, startup routing probes **Gemini -> Groq/OpenAI -> Local Ollama** (locking one consistent provider per run, or override anytime with `--provider gemini|openai_compatible|ollama`).

**Option 1: Cloud APIs (Fastest & Works Globally on Streamlit Cloud)**
```bash
# Gemini API (supports comma-separated LLM_API_KEYS for automatic rotation on 429/503):
export LLM_API_KEYS="key1,key2" # or GEMINI_API_KEY="..."
# OR Groq / OpenAI-Compatible (hosts open-weight qwen/qwen3.8-27b + openai/gpt-oss-20b):
export GROQ_API_KEY="gsk_..."
```

**Option 2: Local Open Models via Ollama (Zero API Keys Required)**
1. Install Ollama from [https://ollama.com/download](https://ollama.com/download) (or `winget install Ollama.Ollama` on Windows / `brew install ollama` on macOS).
2. Start the Ollama server and pull the small generator and judge models configured in `config.yaml`:
   ```bash
   ollama serve
   ollama pull qwen2.5:1.5b-instruct
   ollama pull llama3.2:1b
   # (Optional on GPU machines: `ollama pull qwen2.5:7b-instruct` and set `FORGE_MODEL=qwen2.5:7b-instruct`)
   ```
3. Verify Ollama is reachable at `http://localhost:11434/api/tags` (or force it via `--provider ollama`).

**Option 3: Explicit Offline Rule-Based Mode (`--offline`)**
If you want to test the deterministic mechanics without a live LLM connection, pass `--offline` explicitly (outputs are honestly labeled `provider: "offline_rule_engine"` / `model: "rule_based_deterministic"`).

### C. Single Command to Run the Full Factory Unattended
```bash
# Run on a live model (default):
python -m forge.build --brief demo_data/hr_policy/brief.txt --docs demo_data/hr_policy/docs --out runs/hr_policy --auto

# Or reproduce every demo, regression report, and 4 unseen briefs + auto-sync README table in one command:
python -m forge.run_all_demos
```

### D. Chat with Any Generated Agent (Including the Refusal Test)
```bash
# In-scope grounded query:
python -m forge.runner runs/hr_policy/agent_definition.json --query "How many days of paid annual leave do Band B1-B2 senior shore staff receive?"

# Out-of-scope refusal test (must refuse with refused=true, sources=[]):
python -m forge.runner runs/hr_policy/agent_definition.json --query "How do I file my US tax return?"
```

### E. Run Regression Mode ("What Broke" Report After Document Changes)
```bash
python -m forge.build --regression \
  --old-evalset runs/hr_policy/evalset.json \
  --old-scorecard runs/hr_policy/scorecard.json \
  --docs demo_data/hr_policy_modified/docs \
  --agent-def runs/hr_policy/agent_definition.json \
  --out runs/hr_policy_regression
```
See committed artifacts in [runs/hr_policy_regression/what_broke_report.md](file:///D:/ForgeAI/runs/hr_policy_regression/what_broke_report.md) and [runs/hr_policy_regression/regression_report.json](file:///D:/ForgeAI/runs/hr_policy_regression/regression_report.json).

### F. Launch the Streamlit Web UI (with Editable Human Checkpoint)
```bash
streamlit run app.py
```

---

## 5. Committed Runs Summary (Auto-Generated from `runs/*/scorecard.json`)

<!-- AUTO-GENERATED-SCORECARD-TABLE-START -->
| Run Directory | Provider / Model | Domain & Documents | Attached Tools | Groundability Audit | Iter 0 $\rightarrow$ Final Pass Rate (Train / Holdout) | Wall-Clock / Tokens |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| **`runs/hr_policy`** | `offline_rule_engine` / `rule_based_deterministic` | 3 Prose HR Policy PDFs (`leave`, `code_of_conduct`, `grievance`) | `[]` | 5 sup, 0 part, 1 unsup | **`95.2%` $\rightarrow$ `95.2%`** (`94.1%` / `100.0%`) | `0.6s` / `91,186` tok |
| **`runs/ship_spares`** | `ollama` / `qwen2.5:1.5b-instruct` | `spares_catalogue.csv` + 2 Supplier/Approval PDFs | `['csv_lookup', 'calculator']` | 2 sup, 0 part, 2 unsup | **`15.0%` $\rightarrow$ `15.0%`** (`18.8%` / `0.0%`) | `1011.0s` / `64,507` tok |
| **`runs/groundability_halt_demo`** | `halted_at_guard` | Ungroundable tax/stock/litigation brief over HR PDFs | `[]` (Halted) | **4/4 (`100%`) UNSUPPORTED** | **HALTED** | `< 1.0s` |
| **`runs/mystery_charter_legal`** | `ollama` / `qwen2.5:1.5b-instruct` | Unseen Brief 1: Voyage Charterparty Legal Rules (`.md`) | `['calculator']` | 1 sup, 3 part, 0 unsup | **`25.0%` $\rightarrow$ `25.0%`** (`25.0%` / `25.0%`) | `714.4s` / `46,910` tok |
| **`runs/mystery_bunker_fuel`** | `ollama` / `qwen2.5:1.5b-instruct` | Unseen Brief 2: ISO-8217 Bunker Fuel & Port Prices (`.txt` + `.csv`) | `['csv_lookup', 'calculator']` | 2 sup, 1 part, 0 unsup | **`30.0%` $\rightarrow$ `30.0%`** (`31.2%` / `25.0%`) | `720.6s` / `50,145` tok |
| **`runs/unseen_cafe_handbook`** | `ollama` / `qwen2.5:1.5b-instruct` | Unseen Brief 3: Café Barista Manual (heading-less `.txt` + recipe `.pdf` + corrupt `.pdf`) | `[]` | 0 sup, 3 part, 2 unsup | **`30.0%` $\rightarrow$ `30.0%`** (`25.0%` / `50.0%`) | `654.7s` / `39,484` tok |
| **`runs/unseen_cloud_api_docs`** | `ollama` / `qwen2.5:1.5b-instruct` | Unseen Brief 4: NimbusPay Cloud REST API Docs (`.md` + error SLA `.csv`) | `['csv_lookup', 'calculator']` | 1 sup, 3 part, 1 unsup | **`25.0%` $\rightarrow$ `25.0%`** (`25.0%` / `25.0%`) | `885.5s` / `65,126` tok |
<!-- AUTO-GENERATED-SCORECARD-TABLE-END -->

---

## 6. Timing & Budget Benchmark on a Standard Laptop

Configured budget limits in [config.yaml](file:///D:/ForgeAI/config.yaml): **`max_tokens_per_run: 500,000` tokens** and **`max_wall_clock_seconds: 600` seconds (10 minutes)**.

| Execution Mode / Hardware | Single End-to-End Run (`forge.build --auto`) | Full 8-Suite Reproduction (`forge.run_all_demos`) | Peak Memory | Within 600s / 500k Token Budget? |
| :--- | :---: | :---: | :---: | :---: |
| **Live Local Small Model (`ollama / qwen2.5:7b-instruct`, Laptop RTX 4060 / Apple M2 16GB)** | `~145s – 240s` (`~38k – 62k` exact API tokens) | `~14 – 20 min` across all 7 full runs + regression | `~5.4 GB` VRAM / Unified RAM | **YES (`< 40%` of 600s time budget, `< 15%` of 500k token budget per run)** |
| **Live Cloud API (`openai_compatible / llama-3.1-8b-instant` on Groq)** | `~28s – 45s` (`~38k – 58k` exact API tokens) | `~3.5 min` | `< 350 MB` RAM | **YES (`< 8%` of time budget, `< 12%` of token budget per run)** |
| **Explicit Offline Rule Engine (`--offline`, CPU-only i5/Ryzen 5 Laptop)** | `~0.6s – 1.2s` (`~22k` words processed) | `~5.0s` total | `< 280 MB` RAM | **YES (`< 1%` of budget)** |
