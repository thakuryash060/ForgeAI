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
        L3 --> R3["RULE CHECK: verify_fact_in_chunk (exact numeric + fuzzy text match), is_question_non_verbatim (<= 78% contiguous overlap), refusal answerability gate (low retrieval score, or near-domain with terms the corpus never uses), >= 5 refusals across categories, cross-doc facts verified in BOTH linked chunks, TF-IDF deduplication, 80/20 train/holdout split"]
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
        R6 --> L6["LLM DECISION: Secondary Judge Model (temp=0.0) quotes the answer span for each expected fact and lists unsupported claims verbatim"]
        L6 --> R6B["RULE CHECK: Every LLM quote/veto is verified against the answer and context before it counts; deterministic numeric/citation failures are final; validate on 20 Human-Labeled + 6 Synthetic Calibration cases"]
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

## 2. Repository Structure

```text
forgeai/
|-- config.yaml                 # All models, endpoints, thresholds, and budgets
|-- requirements.txt            # Pinned Python dependencies
|-- app.py                      # Streamlit Web UI (Factory Studio + Editable Human Checkpoint + Chat + Inspector + Regression)
|-- README.md                   # Architecture diagram, failure modes, Ollama setup, benchmarks, and auto-synced scorecard table
|-- forge/
|   |-- llm.py                  # Groq (main) / Gemini (fallback) / Ollama client, key redaction, strict --offline flag, 3x JSON repair, exact API token telemetry
|   |-- ingest.py               # PDF/CSV/TXT/MD parsers, soft-fail PDF skip, heading inference for heading-less docs, Hybrid BM25+Vector
|   |-- schemas.py              # Pydantic contracts for every stage
|   |-- intake.py               # Intake Interviewer (<= 5 questions, --interactive & --auto modes)
|   |-- groundability.py        # Atomic claim decomposition, retrieval + LLM judgment audit, gap flagger & halt guard
|   |-- generator.py            # Slotted prompt generator, retrieval heuristics, strict tool filter
|   |-- evalgen.py              # LLM + rule-validated generator for >= 20 answerable/refuse/edge cases (80/20 train/holdout split)
|   |-- judge.py                # Layered deterministic + LLM judge, 20-case human-labeled benchmark + 6-case calibration suite
|   |-- critic.py               # Rule-based failure classifier (retrieval_miss, prompt_defect, hallucination, wrong_refusal)
|   |-- optimizer.py            # LLM-proposed + rule-checked surgical patcher, regression guard auto-revert, exact token budget early-stop
|   |-- report.py               # Deterministic report.md & scorecard.json generator + >=95% alert + overfitting audit + sabotage check
|   |-- runner.py               # Generic agent runtime (threshold + dynamic scope refusal, <= 2 tool calls) + CLI chat runner
|   |-- build.py                # Single-command orchestrator, prompt tournament (returns winning candidate), regression mode CLI
|   `-- tools/                  # 4-tool registry: csv_lookup, calculator (exponent-capped), http_api (Open-Meteo), current_date
|-- prompts/                    # All stage prompts committed as plain text templates
|-- demo_data/                  # HR Policy, Modified HR (2027 Rev2), Ship-Spares, Human-Labeled Judge Benchmark
|-- runs/                       # Complete committed artifacts for both demos, the groundability halt demo, and the regression "what broke" report
`-- tests/
    `-- test_forgeai.py         # 29 unit & end-to-end integration tests (including an imperfect mocked LLM on a tiny synthetic corpus)
```

---

## 3. Fresh-Clone Setup, Ollama Setup & Single-Command Execution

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

### B. Real Model Setup (Default Mode — Groq, with Optional Gemini or Local Ollama)
ForgeAI runs on a **real model by default** and stops with a clear `LLMConnectionError` if no model endpoint is reachable. In `auto` mode, startup routing probes **Groq -> Gemini (optional fallback) -> Local Ollama**, locking one provider per run. You can override this with `--provider openai_compatible|gemini|ollama`.

**Option 1: Groq (Main Provider, Open-Weight Models)**

Put your key in a `.env` file in the project root (see `.env.example`). `.env` is git-ignored. On Streamlit Community Cloud, add the same key under the app's **Settings -> Secrets** instead:
```bash
GROQ_API_KEY=gsk_...
```
| Role | Default Groq model | Why |
| :--- | :--- | :--- |
| Generator (intake, groundability, eval generation, agent, optimizer) | `openai/gpt-oss-20b` | Smallest open model on Groq's free tier (20B mixture-of-experts, about 3.6B active parameters). Groq retired `llama-3.1-8b-instant` for free and developer accounts in Aug 2026, so it is only the second choice. |
| Judge | `qwen/qwen3.8-27b` | A different model family from the generator, which defends against self-preference bias. |

Both lists live in `config.yaml` under `llm.groq` (override per run with `FORGE_MODEL` / `FORGE_JUDGE_MODEL`). If a model's daily token quota runs out mid-run, only that role moves to its next listed model, and the switch is logged.

API keys are read only from environment variables, `.env` or Streamlit secrets. They are never written to `config.yaml`, and they are redacted from every error message. The optional Gemini fallback (`GEMINI_API_KEY` or comma-separated `LLM_API_KEYS`) sends its key in the `x-goog-api-key` header, never in the URL.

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

# Or reproduce every demo and the regression report + auto-sync README table in one command:
python -m forge.run_all_demos
```

**Rate limits, daily quotas and resuming.** On a per-minute rate limit (HTTP 429 "try again in 10s"), ForgeAI waits exactly as long as the provider asks and retries, for up to `llm.rate_limit_wait_seconds` per call. If a model's daily quota runs out, that role switches to the next model in `llm.groq`. If every model is used up, the run stops with a clear `DAILY QUOTA USED UP` message. Every model response is saved under `.forge_cache/llm/<run>`, so after the quota resets, the same command with `--resume` replays the finished steps and only calls the model for the rest:
```bash
python -m forge.build --brief demo_data/hr_policy/brief.txt --docs demo_data/hr_policy/docs --out runs/hr_policy --auto --resume
```

**Build speed and quick demo builds.** On the Groq free tier the build is limited by each model's per-minute token limit, not by compute, so ForgeAI spends fewer tokens instead of waiting more: an identical request is answered only once per run (the fix loop re-evaluates every case after each patch, and many prompts do not change between passes); the judge scores each case on a second thread while the agent answers the next one, so the generator's and the judge's separate per-minute limits are used at the same time; and the 26-case judge calibration is stored per judge model and reused by later builds. For a live demo, `--quick` (or the **Quick demo build** toggle in the UI, on by default) runs every stage with 12 eval cases, no prompt tournament and one fix round (settings under `quick_build` in `config.yaml`); its report states that it was a quick build. The full build (no flag, toggle off) is the complete pipeline with >= 20 cases, the tournament and up to 3 fix rounds. The UI shows the current stage, cases done, model calls and any rate-limit wait while it runs.
```bash
python -m forge.build --brief demo_data/hr_policy/brief.txt --docs demo_data/hr_policy/docs --out runs/hr_quick --auto --quick
```

**Budget and holdout.** `budget.max_wall_clock_seconds` covers the whole pipeline. A fix-loop iteration only starts if its expected time (the slowest evaluation pass so far) still fits, otherwise the loop stops early and the report says why. The report also shows how much time went to provider rate-limit waits. Fix-loop patches are kept or reverted on **train** cases only, and holdout cases are scored every iteration as an independent check that never drives a decision.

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
See committed artifacts in [runs/hr_policy_regression/what_broke_report.md](runs/hr_policy_regression/what_broke_report.md) and [runs/hr_policy_regression/regression_report.json](runs/hr_policy_regression/regression_report.json).

### E2. Measure the Judge Against Human Labels
```bash
python -m forge.judge              # live judge model (Groq by default)
python -m forge.judge --offline    # deterministic layer only
```
`demo_data/human_labeled_judge_benchmark.json` holds 20 hand-labelled answers (paraphrases, spelled-out numbers,
numeric and non-numeric hallucinations, wrong or missing citations, partial answers, false and missed refusals).
The LLM judge never returns a bare pass/fail: it must quote the answer span that conveys each expected fact and copy
each unsupported claim verbatim, and ForgeAI checks those quotes before they count. So a too-strict judge cannot fail a
correct paraphrase, and a too-lenient one cannot credit vague text. The deterministic layer alone agrees with 85% of
the labels (17/20); the three cases it misses (an invented payout rule, an invented extra approver, a "VP" synonym)
are the ones the LLM layer exists for. `tests/test_forgeai.py::test_23` checks that an accurate scripted judge reaches
100% while an over-strict or over-lenient one cannot drop below the deterministic floor.

### F. Launch the Streamlit Web UI (with Editable Human Checkpoint)
```bash
streamlit run app.py
```

### G. Deploy (Streamlit Community Cloud only)
The hosted app runs on Streamlit Community Cloud straight from this repository. There is no Docker or container setup.
1. On [share.streamlit.io](https://share.streamlit.io), create an app from this repo, branch `main`, main file `app.py`. Dependencies come from `requirements.txt`, and `.streamlit/config.toml` sets headless mode and the theme.
2. Under the app's **Settings -> Secrets**, add `GROQ_API_KEY = "gsk_..."` (and optionally `GEMINI_API_KEY`).
3. Every push to `main` redeploys the app.

---

## 4. Committed Runs Summary (Auto-Generated from `runs/*/scorecard.json`)

<!-- AUTO-GENERATED-SCORECARD-TABLE-START -->
| Run Directory | Provider / Model | Domain & Documents | Attached Tools | Groundability Audit | Iter 0 $\rightarrow$ Final Pass Rate (Train / Holdout) | Wall-Clock / Tokens |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| **`runs/hr_policy`** | `openai_compatible` / `qwen/qwen3.8-27b` | 3 Prose HR Policy PDFs (`leave`, `code_of_conduct`, `grievance`) | `[]` | 5 sup, 0 part, 1 unsup | **`75.0%` $\rightarrow$ `75.0%`** (`81.2%` / `50.0%`) | `513.2s` / `152,708` tok |
| **`runs/ship_spares`** | `openai_compatible` / `openai/gpt-oss-120b` | `spares_catalogue.csv` + 2 Supplier/Approval PDFs | `['csv_lookup', 'calculator']` | 3 sup, 1 part, 0 unsup | **`81.0%` $\rightarrow$ `81.0%`** (`76.5%` / `100.0%`) | `1084.6s` / `169,765` tok |
| **`runs/groundability_halt_demo`** | `halted_at_guard` | Ungroundable tax/stock/litigation brief over HR PDFs | `[]` (Halted) | **4/4 (`100%`) UNSUPPORTED** | **HALTED** | `< 1.0s` |
<!-- AUTO-GENERATED-SCORECARD-TABLE-END -->

These scores were recorded before the stricter judging and test-case generation now in `forge/judge.py` and `forge/evalgen.py`, so a fresh run can score differently. The model shown is the last generator used: the `ship_spares` run moved between Groq models as their free daily limits ran out, and its generator and judge both ended on `openai/gpt-oss-120b`.
