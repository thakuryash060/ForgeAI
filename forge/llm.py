"""LLM Client with JSON-schema constrained generation, 3x repair retry loop, Groq->Gemini->Ollama startup routing, 429/503 backoff, key rotation, strict offline gate, and real token/latency telemetry."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, TypeVar
import requests
import yaml
from pydantic import BaseModel, PrivateAttr, ValidationError

T = TypeVar("T", bound=BaseModel)
TRANSIENT_HTTP_CODES = {429, 500, 502, 503, 504}
_EXHAUSTED_GROQ_MODELS: set[str] = set()


def _load_dotenv() -> None:
    """Load key=value pairs from project root `.env` into `os.environ` without overwriting existing env vars."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and val and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_dotenv()


_SECRET_ENV_VARS = ("GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "LLM_API_KEYS")
_SECRET_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9]{8,}"),  # Groq keys
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),  # Google / Gemini keys
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),  # OpenAI-style keys
    re.compile(r"([?&]key=)[^&\s'\"]+"),  # keys passed in a URL query string
    re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.]{8,}"),
]


def redact_secrets(text: Any) -> str:
    """Remove every configured API key (and anything shaped like one) from a message before it is shown or logged."""
    out = str(text)
    for var in _SECRET_ENV_VARS:
        for val in os.environ.get(var, "").split(","):
            val = val.strip()
            if len(val) >= 8:
                out = out.replace(val, "***")
    for pat in _SECRET_PATTERNS:
        out = pat.sub(lambda m: (m.group(1) if m.groups() else "") + "***", out)
    return out


def _is_daily_quota_error(err_body: str) -> bool:
    """Groq 429 bodies name the exhausted daily limit: tokens per day (TPD) or requests per day (RPD)."""
    body = err_body.lower()
    return any(marker in body for marker in ("tokens per day", "(tpd)", "requests per day", "(rpd)"))


def _rate_limit_wait_seconds(err_body: str, response: Any = None, max_single_wait: float = 120.0) -> Optional[float]:
    """Seconds the provider asks us to wait ('try again in 10.03s', 'try again in 1m2.5s', Retry-After header)."""
    m = re.search(r"try again in\s+(?:(\d+)h)?\s*(?:(\d+)m)?\s*(\d+(?:\.\d+)?)s", err_body, flags=re.IGNORECASE)
    if m:
        secs = float(m.group(1) or 0) * 3600.0 + float(m.group(2) or 0) * 60.0 + float(m.group(3))
        return min(max_single_wait, secs + 1.0)
    headers = getattr(response, "headers", None) or {}
    try:
        raw = headers.get("Retry-After") or headers.get("retry-after")
    except Exception:
        raw = None
    if raw:
        m_sec = re.match(r"^\s*(\d+(?:\.\d+)?)", str(raw))
        if m_sec:
            return min(max_single_wait, float(m_sec.group(1)) + 1.0)
    if re.search(r"per minute|\((?:rpm|tpm|itpm|otpm)\)", err_body, flags=re.IGNORECASE):
        return 20.0
    return None


def _quota_reset_hint(err_body: str) -> str:
    m = re.search(r"try again in\s+([0-9hms\.\s]+s)", err_body, flags=re.IGNORECASE)
    return f"Groq says the quota resets in about {m.group(1).strip()}." if m else "Daily quotas reset about 24 hours after the first request."


def m_ok(model_id: str, responds: Optional[Callable[[str], bool]]) -> bool:
    return True if responds is None else responds(model_id)


def _model_family(model_id: str) -> str:
    """Model family used to keep the judge on a different family from the generator."""
    m = model_id.lower()
    for fam in ("llama", "qwen", "gemma", "gemini", "mistral", "gpt-oss", "allam", "deepseek", "minimax", "kimi"):
        if fam in m:
            return fam
    return m.split("/")[0]


class LLMConnectionError(RuntimeError):
    """Raised when no real model endpoint is reachable and `--offline` was not explicitly enabled.
    The message is always passed through `redact_secrets`, so API keys never reach the UI or logs."""

    def __init__(self, message: Any = "") -> None:
        super().__init__(redact_secrets(message))


class LLMQuotaExhaustedError(LLMConnectionError):
    """Raised when every configured model for a role has used up its provider DAILY quota (TPD / RPD).
    Waiting a few seconds cannot fix this; the run stops with a clear message and can be resumed with `--resume`."""


class LLMTelemetry(BaseModel):
    """Tracks cumulative tokens, latency, retries, and repair events across a ForgeAI run."""
    total_calls: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    exact_api_token_calls: int = 0
    estimated_token_calls: int = 0
    total_latency_ms: float = 0.0
    repair_retries: int = 0
    network_retries: int = 0
    active_provider: str = "unknown"
    active_model: str = "unknown"
    active_judge_model: str = "unknown"
    offline_mode: bool = False
    rate_limit_wait_seconds: float = 0.0
    cached_calls: int = 0
    memo_hits: int = 0  # identical prompts answered from this run's in-memory memo (no API call, no tokens)
    call_log: List[Dict[str, Any]] = []
    _lock: Any = PrivateAttr(default_factory=threading.Lock)

    def record_call(
        self,
        stage: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        retries_used: int = 0,
        network_retries_used: int = 0,
        token_source: str = "api_usage",
    ) -> None:
        with self._lock:  # the judge runs on its own thread, overlapping the agent turns
            self._record_call(
                stage, model, prompt_tokens, completion_tokens, latency_ms, retries_used, network_retries_used, token_source
            )

    def _record_call(
        self,
        stage: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: float,
        retries_used: int,
        network_retries_used: int,
        token_source: str,
    ) -> None:
        self.total_calls += 1
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_tokens += prompt_tokens + completion_tokens
        if token_source == "api_usage":
            self.exact_api_token_calls += 1
        elif token_source == "resume_cache":
            self.cached_calls += 1
        elif token_source == "memo":
            self.memo_hits += 1
        else:
            self.estimated_token_calls += 1
        self.total_latency_ms += latency_ms
        self.repair_retries += retries_used
        self.network_retries += network_retries_used
        self.call_log.append(
            {
                "call_index": self.total_calls,
                "stage": stage,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "token_source": token_source,
                "latency_ms": round(latency_ms, 2),
                "retries_used": retries_used,
                "network_retries_used": network_retries_used,
            }
        )


def load_config(config_path: str | Path = "config.yaml") -> Dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        path = Path(__file__).resolve().parent.parent / "config.yaml"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def load_prompt_template(prompt_name: str) -> str:
    """Load a committed prompt template from prompts/<prompt_name>."""
    base_dir = Path(__file__).resolve().parent.parent / "prompts"
    file_path = base_dir / prompt_name
    if not file_path.exists() and not prompt_name.endswith(".txt"):
        file_path = base_dir / f"{prompt_name}.txt"
    return file_path.read_text(encoding="utf-8")


def _repair_common_json_slips(candidate: str) -> str:
    """
    Fix small, unambiguous slips that small models make, only when the original text is not valid JSON
    and the repaired text is: a stray quote after a number (`"confidence":0.95"}`) and trailing commas.
    """
    try:
        json.loads(candidate)
        return candidate
    except Exception:
        pass
    repaired = re.sub(r'(:\s*-?\d+(?:\.\d+)?)"(\s*[,}\]])', r"\1\2", candidate)
    repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)
    try:
        json.loads(repaired)
        return repaired
    except Exception:
        return candidate


def extract_json_payload(raw_text: str) -> str:
    """Extract JSON object or array from potentially markdown-wrapped or thinking-tagged model output."""
    text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", text, re.DOTALL)
    candidate = fence_match.group(1).strip() if fence_match else text
    if not fence_match:
        start_obj = text.find("{")
        end_obj = text.rfind("}")
        if start_obj != -1 and end_obj != -1 and end_obj > start_obj:
            candidate = text[start_obj : end_obj + 1]
    candidate = _repair_common_json_slips(candidate)
    try:
        parsed = json.loads(candidate)
        if (
            isinstance(parsed, dict)
            and "properties" in parsed
            and isinstance(parsed["properties"], dict)
            and set(parsed.keys()) <= {"type", "title", "description", "properties", "required", "$defs"}
        ):
            props = parsed["properties"]
            if not any(isinstance(v, dict) and "type" in v and len(v) <= 3 for v in props.values()):
                return json.dumps(props)
    except Exception:
        pass
    return candidate


class LLMClient:
    """
    Unified LLM Client supporting Groq (and other OpenAI-compatible endpoints), Gemini, and local Ollama.
    - Default `provider="auto"` startup resolution: Groq/OpenAI-compatible -> Gemini -> Local Ollama.
    - On Groq, the generator uses the smallest available open model and the judge uses a model from a
      different family (self-preference defence); both lists come from `config.yaml` (`llm.groq`).
    - Locks a single consistent provider at startup (never silently swaps providers mid-run).
    - Retries transient 429/503/502/504 and timeout errors with exponential backoff + jitter (and rotates
      across comma-separated `LLM_API_KEYS` on Gemini).
    - Requires explicit `offline=True` (via `--offline` CLI flag or `FORGE_OFFLINE=1`) to run the deterministic rule engine,
      and honestly reports `provider="offline_rule_engine"` and `model="rule_based_deterministic"` when offline.
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        offline: Optional[bool] = None,
        provider: Optional[str] = None,
    ) -> None:
        self.config = config or load_config()
        llm_cfg = self.config.get("llm", {})
        self.provider_setting = provider or os.environ.get("FORGE_PROVIDER", llm_cfg.get("provider", "auto"))
        env_offline = os.environ.get("FORGE_OFFLINE", "").strip().lower() in {"1", "true", "yes"}
        self.offline = bool(offline) if offline is not None else (env_offline or self.provider_setting == "offline_rule_engine")

        self.ollama_base_url = os.environ.get("OLLAMA_HOST", llm_cfg.get("ollama_base_url", "http://localhost:11434"))
        self.openai_base_url = os.environ.get("OPENAI_BASE_URL", llm_cfg.get("openai_base_url", "https://api.groq.com/openai/v1"))
        self.model = os.environ.get("FORGE_MODEL", llm_cfg.get("model", "qwen2.5:1.5b-instruct"))
        self.judge_model = os.environ.get("FORGE_JUDGE_MODEL", llm_cfg.get("judge_model", "llama3.2:1b"))
        self.temperature = float(llm_cfg.get("temperature", 0.1))
        self.judge_temperature = float(llm_cfg.get("judge_temperature", 0.0))
        self.max_retries = int(llm_cfg.get("max_retries", 3))
        self.network_retries = int(llm_cfg.get("network_retries", 4))
        self.timeout = int(llm_cfg.get("timeout_seconds", 180))
        # Total seconds one call may spend waiting out per-minute rate limits (as long as the provider asks) before stopping.
        self.rate_limit_wait_budget = float(llm_cfg.get("rate_limit_wait_seconds", 300))
        # Resume support: every successful structured response is stored here; with `resume_from_cache=True`
        # a re-run replays stored responses instead of calling the model again (set by `forge.build --resume`).
        self.response_cache_dir: Optional[Path] = None
        self.resume_from_cache: bool = False
        # In-run memo: an identical request (same schema, stage, role, temperature and prompt) is answered once per
        # run. The fix loop re-evaluates every case after each patch, and most prompts do not change between passes
        # (e.g. a retrieval-threshold patch, or the tournament winner's cases re-run as the baseline), so this avoids
        # paying the provider's per-minute token limit twice for the same answer. It also makes keep/revert
        # decisions compare like with like instead of sampling noise.
        self.memoize: bool = bool(llm_cfg.get("memoize_identical_calls", True))
        self._memo: Dict[str, str] = {}
        self._memo_lock = threading.Lock()
        # Optional progress callback for UIs: called with a dict such as {"event": "llm_call", "stage": ...} or
        # {"event": "rate_limit_wait", "seconds": ..., "model": ...}. It must never raise into the pipeline.
        self.progress_hook: Optional[Callable[[Dict[str, Any]], None]] = None
        self.telemetry = LLMTelemetry(offline_mode=self.offline)
        self._resolved_provider: Optional[str] = None
        self._gemini_key_idx: int = 0
        groq_cfg = llm_cfg.get("groq", {}) or {}
        self.groq_generator_models: List[str] = list(
            groq_cfg.get(
                "generator_models",
                ["openai/gpt-oss-20b", "llama-3.1-8b-instant", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"],
            )
        )
        self.groq_judge_models: List[str] = list(
            groq_cfg.get("judge_models", ["qwen/qwen3.8-27b", "llama-3.1-8b-instant", "openai/gpt-oss-120b"])
        )
        self._groq_available: List[str] = []

    def _get_gemini_keys(self) -> List[str]:
        """Collect deduplicated Gemini API keys from LLM_API_KEYS, GEMINI_API_KEY, and GOOGLE_API_KEY."""
        raw_parts: List[str] = []
        multi = os.environ.get("LLM_API_KEYS", "")
        if multi:
            raw_parts.extend([p.strip() for p in multi.split(",") if p.strip()])
        for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            val = os.environ.get(var, "").strip()
            if val:
                raw_parts.append(val)
        return list(dict.fromkeys(raw_parts))

    def _configure_gemini_models(self) -> List[str]:
        env_model = os.environ.get("FORGE_MODEL", "").strip()
        if env_model and ("gemini" in env_model or "gemma" in env_model):
            candidates = [env_model]
        else:
            candidates = [
                "gemini-3.8-flash",
                "gemini-3.5-flash-lite",
                "gemini-flash-lite-latest",
                "gemini-3.5-flash",
            ]
        self.model = candidates[0]
        env_judge = os.environ.get("FORGE_JUDGE_MODEL", "").strip()
        self.judge_model = (
            env_judge if (env_judge and ("gemini" in env_judge or "gemma" in env_judge)) else "gemini-3.5-flash-lite"
        )
        return candidates

    def _probe_gemini(self, raise_on_error: bool = False) -> bool:
        keys = self._get_gemini_keys()
        if not keys:
            if raise_on_error:
                raise LLMConnectionError(
                    "Provider 'gemini' selected, but none of LLM_API_KEYS, GEMINI_API_KEY, or GOOGLE_API_KEY is set."
                )
            return False

        candidates = self._configure_gemini_models()
        last_reason = ""
        healthy_models: List[str] = []
        for cand_model in candidates:
            for idx, key in enumerate(keys):
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent"
                try:
                    resp = requests.post(
                        url,
                        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                        json={
                            "contents": [{"parts": [{"text": "Reply JSON: {\"ok\": true}"}]}],
                            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 16},
                        },
                        timeout=3.5,
                    )
                    if resp.status_code == 200:
                        if not healthy_models:
                            self._gemini_key_idx = idx
                        healthy_models.append(cand_model)
                        break
                    last_reason = redact_secrets(f"{cand_model} HTTP {resp.status_code}: {resp.text[:140]}")
                except Exception as exc:
                    last_reason = redact_secrets(f"{cand_model} {exc}")
            if len(healthy_models) >= 2:
                break

        if healthy_models:
            self.model = healthy_models[0]
            if not (os.environ.get("FORGE_JUDGE_MODEL", "").strip()) or self.judge_model not in healthy_models:
                self.judge_model = healthy_models[1] if len(healthy_models) > 1 else healthy_models[0]
            return True

        if raise_on_error:
            raise LLMConnectionError(f"Gemini startup health probe failed across {candidates}: {last_reason}")
        print(f"[LLMClient] Gemini startup probe failed ({last_reason}); falling back to next available provider.")
        return False

    def _probe_openai_compatible(self, raise_on_error: bool = False) -> bool:
        api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            if raise_on_error:
                raise LLMConnectionError(
                    "Provider 'openai_compatible' selected, but neither GROQ_API_KEY nor OPENAI_API_KEY is set."
                )
            return False

        models_url = f"{self.openai_base_url.rstrip('/')}/models"
        chat_url = f"{self.openai_base_url.rstrip('/')}/chat/completions"
        try:
            resp = requests.get(models_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=6.0)
            resp.raise_for_status()
            available = [m.get("id", "") for m in resp.json().get("data", []) if m.get("id")]
            is_groq = "groq.com" in self.openai_base_url.lower()
            if is_groq and available:
                self._groq_available = available
                env_model = os.environ.get("FORGE_MODEL", "").strip()
                env_judge = os.environ.get("FORGE_JUDGE_MODEL", "").strip()
                gen_candidates = [m for m in [env_model, *self.groq_generator_models] if m and m in available]
                if not gen_candidates:
                    raise LLMConnectionError(
                        f"None of the configured Groq generator models {self.groq_generator_models} is available "
                        f"to this key. Set FORGE_MODEL to one of: {available}"
                    )

                def _responds(model_id: str) -> bool:
                    """1-token check so models whose daily token quota is used up (429) are skipped at startup."""
                    try:
                        pr = requests.post(
                            chat_url,
                            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                            json={"model": model_id, "messages": [{"role": "user", "content": "OK"}], "max_tokens": 5},
                            timeout=6.0,
                        )
                        return pr.status_code == 200
                    except Exception:
                        return False

                self.model = next((m for m in gen_candidates if _responds(m)), gen_candidates[0])
                self.judge_model = self._pick_groq_judge(env_judge, _responds)
            return True
        except LLMConnectionError:
            if raise_on_error:
                raise
            return False
        except Exception as exc:
            if raise_on_error:
                raise LLMConnectionError(f"OpenAI-compatible / Groq endpoint '{models_url}' unreachable: {exc}") from exc
            print(f"[LLMClient] OpenAI-compatible/Groq probe failed ({redact_secrets(exc)}); falling back to next provider.")
            return False

    def _pick_groq_judge(self, env_judge: str, responds: Optional[Callable[[str], bool]] = None) -> str:
        """Pick the judge: FORGE_JUDGE_MODEL if available, else the first configured judge model from a
        different family than the generator, else any other available model, else the generator itself."""
        available = self._groq_available
        if env_judge and env_judge in available:
            return env_judge
        gen_family = _model_family(self.model)
        ordered = [m for m in self.groq_judge_models if m in available]
        other_family = [m for m in ordered if _model_family(m) != gen_family]
        for cand in other_family + [m for m in ordered if m != self.model]:
            if m_ok(cand, responds):
                return cand
        return self.model

    def _next_groq_model(self, exhausted: str, use_judge_model: bool) -> Optional[str]:
        """After a model's daily quota runs out mid-run, move only that role to its next configured model."""
        pool = self.groq_judge_models if use_judge_model else self.groq_generator_models
        other = self.model if use_judge_model else self.judge_model
        cands = [
            m for m in pool
            if m not in _EXHAUSTED_GROQ_MODELS and (not self._groq_available or m in self._groq_available)
        ]
        if use_judge_model:
            cands.sort(key=lambda m: _model_family(m) == _model_family(other))
        return cands[0] if cands else None

    def _verify_ollama_connection(self, raise_on_error: bool = True) -> bool:
        try:
            resp = requests.get(f"{self.ollama_base_url.rstrip('/')}/api/tags", timeout=3.0)
            resp.raise_for_status()
            tags = resp.json().get("models", [])
            if not tags:
                if raise_on_error:
                    raise LLMConnectionError(
                        f"Ollama server is running at {self.ollama_base_url}, but no models are installed. "
                        f"Run `ollama pull {self.model}` first."
                    )
                return False
            available = [m.get("name", "") for m in tags]
            if self.model not in available:
                self.model = available[0]
            if self.judge_model not in available:
                self.judge_model = available[-1]
            return True
        except LLMConnectionError:
            raise
        except Exception as exc:
            if raise_on_error:
                raise LLMConnectionError(
                    f"Cannot connect to Ollama at {self.ollama_base_url}: {exc}. "
                    "Start Ollama (`ollama serve`) or pass `--offline` explicitly."
                ) from exc
            return False

    def resolve_provider(self) -> str:
        """
        Detect which real model runtime is live and accessible at startup.
        Priority in `auto` mode:
          1. Groq / OpenAI-compatible (`GROQ_API_KEY` / `OPENAI_API_KEY`)
          2. Gemini API, optional fallback (`LLM_API_KEYS` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`)
          3. Local Ollama (`http://localhost:11434`)
        If `self.offline` is True, explicitly returns `'offline_rule_engine'` and `'rule_based_deterministic'`.
        If `self.offline` is False and no real model can be reached, raises `LLMConnectionError`.
        """
        if self._resolved_provider is not None:
            return self._resolved_provider

        if self.offline:
            self._resolved_provider = "offline_rule_engine"
            self.model = "rule_based_deterministic"
            self.judge_model = "rule_based_deterministic"
            self.telemetry.active_provider = "offline_rule_engine"
            self.telemetry.active_model = "rule_based_deterministic"
            self.telemetry.active_judge_model = "rule_based_deterministic"
            self.telemetry.offline_mode = True
            return "offline_rule_engine"

        if self.provider_setting not in ("auto", "offline_rule_engine"):
            if self.provider_setting == "ollama":
                self._verify_ollama_connection(raise_on_error=True)
            elif self.provider_setting == "openai_compatible":
                self._probe_openai_compatible(raise_on_error=True)
            elif self.provider_setting == "gemini":
                self._probe_gemini(raise_on_error=True)
            else:
                raise LLMConnectionError(f"Unknown provider '{self.provider_setting}'.")

            self._resolved_provider = self.provider_setting
            self.telemetry.active_provider = self._resolved_provider
            self.telemetry.active_model = self.model
            self.telemetry.active_judge_model = self.judge_model
            return self._resolved_provider

        # 1. Groq (open-weight models, fast) is the main provider
        if self._probe_openai_compatible(raise_on_error=False):
            self._resolved_provider = "openai_compatible"
            self.telemetry.active_provider = "openai_compatible"
            self.telemetry.active_model = self.model
            self.telemetry.active_judge_model = self.judge_model
            return "openai_compatible"

        # 2. Optional Gemini fallback
        if self._probe_gemini(raise_on_error=False):
            self._resolved_provider = "gemini"
            self.telemetry.active_provider = "gemini"
            self.telemetry.active_model = self.model
            self.telemetry.active_judge_model = self.judge_model
            return "gemini"

        # 3. Fall back to local Ollama server
        if self._verify_ollama_connection(raise_on_error=False):
            self._resolved_provider = "ollama"
            self.telemetry.active_provider = "ollama"
            self.telemetry.active_model = self.model
            self.telemetry.active_judge_model = self.judge_model
            return "ollama"

        # 4. No model reachable -> Fail loudly with actionable instructions (never silently fall back!)
        raise LLMConnectionError(
            "No live LLM provider could be reached!\n"
            "  - Checked Groq / OpenAI-compatible (`GROQ_API_KEY` / `OPENAI_API_KEY`)\n"
            "  - Checked Gemini (`LLM_API_KEYS` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`)\n"
            f"  - Tried local Ollama at {self.ollama_base_url}\n"
            "To fix:\n"
            "  1. Set GROQ_API_KEY in `.env` or Streamlit secrets (or GEMINI_API_KEY / OPENAI_API_KEY), OR\n"
            "  2. Start Ollama (`ollama serve` and `ollama pull qwen2.5:1.5b-instruct`), OR\n"
            "  3. Pass `--offline` explicitly to run the deterministic rule-based engine."
        )

    def _call_raw_provider(
        self,
        prompt: str,
        schema: Type[T],
        use_judge_model: bool = False,
        temperature: Optional[float] = None,
    ) -> Tuple[str, Optional[int], Optional[int], int]:
        """
        Invoke the locked live LLM provider and return `(raw_json_string, prompt_tokens, completion_tokens, net_retries)`.
        Retries transient 429/503/502/504/timeout errors with exponential backoff + jitter (and rotates across
        `LLM_API_KEYS` on Gemini). Never silently swaps providers mid-run.
        """
        provider = self.resolve_provider()
        target_model = self.judge_model if use_judge_model else self.model
        temp = temperature if temperature is not None else (self.judge_temperature if use_judge_model else self.temperature)
        json_schema = schema.model_json_schema()

        last_exc: Optional[Exception] = None
        net_retries_used = 0
        gemini_keys = self._get_gemini_keys() if provider == "gemini" else []
        is_groq = provider == "openai_compatible" and "groq.com" in self.openai_base_url.lower()
        # Groq supports JSON mode; if a model rejects it (400 json_validate_failed) it is turned off for that call below.
        use_json_mode = True
        max_attempts = self.network_retries + 1 + (len(self.groq_generator_models) if is_groq else 0)
        # Per-minute rate limits (429 "try again in Ns") are waited out for exactly as long as the provider asks.
        # These waits do not use up `max_attempts`; they are bounded by `rate_limit_wait_budget` seconds per call.
        rate_wait_total = 0.0
        net_attempt = -1
        while net_attempt < max_attempts - 1:
            net_attempt += 1
            try:
                if provider == "ollama":
                    url = f"{self.ollama_base_url.rstrip('/')}/api/chat"
                    payload = {
                        "model": target_model,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "You are a precise JSON generator inside ForgeAI. "
                                    "Always respond with valid JSON conforming strictly to the requested schema."
                                ),
                            },
                            {"role": "user", "content": prompt},
                        ],
                        "format": json_schema,
                        "stream": False,
                        "keep_alive": "10m",
                        "options": {"temperature": temp, "num_predict": 900, "num_ctx": 4096},
                    }
                    resp = requests.post(url, json=payload, timeout=self.timeout)
                    resp.raise_for_status()
                    data = resp.json()
                    content = data.get("message", {}).get("content", "{}")
                    p_tok = data.get("prompt_eval_count")
                    c_tok = data.get("eval_count")
                    return (
                        content,
                        int(p_tok) if isinstance(p_tok, int) and p_tok > 0 else None,
                        int(c_tok) if isinstance(c_tok, int) and c_tok > 0 else None,
                        net_retries_used,
                    )

                if provider == "openai_compatible":
                    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GROQ_API_KEY", "")
                    url = f"{self.openai_base_url.rstrip('/')}/chat/completions"
                    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                    user_text = (prompt + "\n/no_think") if "qwen" in target_model.lower() else prompt
                    payload = {
                        "model": target_model,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "Return ONLY a valid flat JSON instance matching this schema "
                                    "(NEVER return the schema definition itself with 'properties' or 'description'):\n"
                                    + json.dumps(json_schema)
                                ),
                            },
                            {"role": "user", "content": user_text},
                        ],
                        "temperature": temp,
                        "max_tokens": 900,
                    }
                    if use_json_mode:
                        payload["response_format"] = {"type": "json_object"}
                    if "gpt-oss" in target_model.lower():
                        # gpt-oss models reason before answering; keep it short so the JSON fits in max_tokens
                        payload["reasoning_effort"] = "low"
                    resp = requests.post(url, headers=headers, json=payload, timeout=min(self.timeout, 25))
                    resp.raise_for_status()
                    data = resp.json()
                    content = data["choices"][0]["message"]["content"]
                    usage = data.get("usage", {})
                    p_tok = usage.get("prompt_tokens")
                    c_tok = usage.get("completion_tokens")
                    return (
                        content,
                        int(p_tok) if isinstance(p_tok, int) and p_tok > 0 else None,
                        int(c_tok) if isinstance(c_tok, int) and c_tok > 0 else None,
                        net_retries_used,
                    )

                if provider == "gemini":
                    api_key = gemini_keys[self._gemini_key_idx % len(gemini_keys)] if gemini_keys else ""
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent"
                    gen_cfg: Dict[str, Any] = {"temperature": temp}
                    if "gemma" not in target_model.lower():
                        gen_cfg["responseMimeType"] = "application/json"
                    payload = {
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": (
                                            f"Return ONLY valid JSON matching schema {json.dumps(json_schema)}.\n\n{prompt}"
                                        )
                                    }
                                ]
                            }
                        ],
                        "generationConfig": gen_cfg,
                    }
                    resp = requests.post(
                        url,
                        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                        json=payload,
                        timeout=min(self.timeout, 20),
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    content = data["candidates"][0]["content"]["parts"][0]["text"]
                    usage = data.get("usageMetadata", {})
                    p_tok = usage.get("promptTokenCount")
                    c_tok = usage.get("candidatesTokenCount")
                    return (
                        content,
                        int(p_tok) if isinstance(p_tok, int) and p_tok > 0 else None,
                        int(c_tok) if isinstance(c_tok, int) and c_tok > 0 else None,
                        net_retries_used,
                    )

                raise LLMConnectionError(f"Unsupported or offline provider '{provider}' in _call_raw_provider.")
            except requests.exceptions.HTTPError as exc:
                last_exc = exc
                status_code = exc.response.status_code if exc.response is not None else 0
                err_body = (exc.response.text or "")[:300] if exc.response is not None else ""
                if (
                    provider == "openai_compatible"
                    and status_code == 400
                    and use_json_mode
                    and ("json_validate_failed" in err_body or "response_format" in err_body)
                ):
                    # Groq rejected strict json_object output from the model; disable response_format for this call
                    # so raw text returns to our 3x JSON repair loop instead of crashing on 400.
                    use_json_mode = False
                    continue

                is_transient = status_code in TRANSIENT_HTTP_CODES
                if is_groq and status_code == 429 and _is_daily_quota_error(err_body):
                    # Daily quota used up for this model: move only this role (generator or judge) to its next
                    # configured model and record the switch in telemetry, instead of rotating models every call.
                    _EXHAUSTED_GROQ_MODELS.add(target_model)
                    replacement = self._next_groq_model(target_model, use_judge_model)
                    if replacement:
                        print(f"[LLMClient] Groq daily quota used up for {target_model}; switching to {replacement}.")
                        if use_judge_model:
                            self.judge_model = replacement
                            self.telemetry.active_judge_model = replacement
                        else:
                            self.model = replacement
                            self.telemetry.active_model = replacement
                        target_model = replacement
                        net_retries_used += 1
                        self.telemetry.network_retries += 1
                        continue
                    raise LLMQuotaExhaustedError(
                        f"DAILY QUOTA USED UP: every configured Groq {'judge' if use_judge_model else 'generator'} model "
                        f"({sorted(_EXHAUSTED_GROQ_MODELS)}) has hit its daily token/request limit. "
                        f"{_quota_reset_hint(err_body)} Nothing is lost: re-run the same command with `--resume` after "
                        "the reset and every finished step is replayed from the cache instead of calling the model again."
                    ) from exc
                if status_code == 429:
                    wait_s = _rate_limit_wait_seconds(err_body, exc.response)
                    if wait_s is not None and rate_wait_total + wait_s <= self.rate_limit_wait_budget:
                        print(f"[LLMClient] {target_model} per-minute rate limit; waiting {wait_s:.0f}s as the provider asks, then retrying.")
                        self.emit_progress({"event": "rate_limit_wait", "seconds": wait_s, "model": target_model})
                        time.sleep(wait_s)
                        rate_wait_total += wait_s
                        self.telemetry.rate_limit_wait_seconds += wait_s
                        self.telemetry.network_retries += 1
                        net_attempt -= 1  # waiting out a per-minute window is not a failed attempt
                        continue
                if provider == "gemini" and len(gemini_keys) > 1 and (is_transient or status_code in {401, 403}):
                    self._gemini_key_idx = (self._gemini_key_idx + 1) % len(gemini_keys)
                if not is_transient or net_attempt >= max_attempts - 1:
                    raise LLMConnectionError(
                        f"LLM provider '{provider}' ({target_model}) failed mid-run (HTTP {status_code}): {exc} | {err_body}. "
                        "Stopping clearly rather than switching providers or silently falling back to the rule engine."
                    ) from exc

                net_retries_used += 1
                self.telemetry.network_retries += 1
                delay = min(12.0, (2 ** min(net_attempt, 3)) * 1.5 + random.uniform(0.3, 0.8))
                asked = _rate_limit_wait_seconds(err_body, exc.response)
                if asked is not None:
                    delay = asked  # honour the provider's requested wait (no artificial cap below it)
                time.sleep(delay)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                last_exc = exc
                if provider == "gemini" and len(gemini_keys) > 1:
                    self._gemini_key_idx = (self._gemini_key_idx + 1) % len(gemini_keys)
                if net_attempt >= max_attempts - 1:
                    raise LLMConnectionError(
                        f"LLM provider '{provider}' ({target_model}) failed mid-run after "
                        f"{max_attempts} attempts: {exc}. "
                        "Stopping clearly rather than silently switching to the offline rule-based engine."
                    ) from exc
                net_retries_used += 1
                self.telemetry.network_retries += 1
                time.sleep(min(6.0, (2 ** min(net_attempt, 3)) * 1.0 + random.uniform(0.2, 0.5)))

        raise LLMConnectionError(f"LLM provider '{provider}' unreachable: {last_exc}")

    def emit_progress(self, event: Dict[str, Any]) -> None:
        """Forward a progress event to `progress_hook` (if set); a failing hook never stops the pipeline."""
        hook = self.progress_hook
        if hook is None:
            return
        try:
            hook(event)
        except Exception:
            pass

    def enable_response_cache(self, cache_dir: Path, resume: bool) -> None:
        """Store every validated response under `cache_dir`. With `resume=True`, replay stored responses first;
        without it, start from an empty cache so a later `--resume` replays exactly this run."""
        cache_dir = Path(cache_dir)
        if not resume and cache_dir.exists():
            for old in cache_dir.glob("*.json"):
                try:
                    old.unlink()
                except Exception:
                    pass
        cache_dir.mkdir(parents=True, exist_ok=True)
        self.response_cache_dir = cache_dir
        self.resume_from_cache = resume

    @staticmethod
    def _request_key(
        schema: Type[BaseModel], prompt: str, stage: str, use_judge_model: bool, temperature: Optional[float]
    ) -> str:
        key = json.dumps(
            [schema.__name__, stage, "judge" if use_judge_model else "generator", temperature, prompt],
            ensure_ascii=False,
        )
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]

    def _cache_path(
        self, schema: Type[BaseModel], prompt: str, stage: str, use_judge_model: bool, temperature: Optional[float]
    ) -> Optional[Path]:
        if self.response_cache_dir is None:
            return None
        return self.response_cache_dir / (self._request_key(schema, prompt, stage, use_judge_model, temperature) + ".json")

    def generate(
        self,
        schema: Type[T],
        prompt: str,
        stage: str = "pipeline",
        use_judge_model: bool = False,
        temperature: Optional[float] = None,
        fallback_fn: Optional[Callable[[], T]] = None,
    ) -> T:
        """
        Generate a schema-validated Pydantic object from the LLM.
        - In online mode (default): queries the active real model with up to `max_retries` JSON repair loops.
          If the model goes down mid-run, raises `LLMConnectionError` immediately (no silent fallback to rule engine).
          If the model returns malformed JSON even after `max_retries` repair attempts, raises `ValueError`.
        - In explicit `--offline` mode (`provider == 'offline_rule_engine'`): executes `fallback_fn` and logs
          `model='rule_based_deterministic'` honestly.
        """
        start_time = time.perf_counter()
        provider = self.resolve_provider()
        target_model = self.judge_model if use_judge_model else self.model

        if provider == "offline_rule_engine":
            if fallback_fn is None:
                raise ValueError(f"Stage '{stage}' has no offline rule implementation for {schema.__name__}.")
            result = fallback_fn()
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            serialized = result.model_dump_json()
            p_tokens = max(1, len(prompt.split()))
            c_tokens = max(1, len(serialized.split()))
            self.telemetry.record_call(
                stage=stage,
                model="rule_based_deterministic",
                prompt_tokens=p_tokens,
                completion_tokens=c_tokens,
                latency_ms=round(elapsed_ms, 2),
                retries_used=0,
                token_source="offline_word_count",
            )
            return result

        memo_key = self._request_key(schema, prompt, stage, use_judge_model, temperature) if self.memoize else None
        if memo_key is not None:
            with self._memo_lock:
                memo_json = self._memo.get(memo_key)
            if memo_json is not None:
                self.telemetry.record_call(
                    stage=stage,
                    model=f"{target_model} (identical request earlier in this run)",
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=0.0,
                    token_source="memo",
                )
                return schema.model_validate_json(memo_json)

        cache_path = self._cache_path(schema, prompt, stage, use_judge_model, temperature)
        if cache_path is not None and self.resume_from_cache and cache_path.exists():
            try:
                cached_obj = schema.model_validate_json(cache_path.read_text(encoding="utf-8"))
                self.telemetry.record_call(
                    stage=stage,
                    model=f"{target_model} (replayed from resume cache)",
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=0.0,
                    token_source="resume_cache",
                )
                if memo_key is not None:
                    with self._memo_lock:
                        self._memo[memo_key] = cached_obj.model_dump_json()
                return cached_obj
            except Exception:
                pass  # unreadable cache entry: fall through to a live call

        current_prompt = prompt
        last_error: Optional[str] = None
        retries_used = 0
        acc_prompt_tokens = 0
        acc_completion_tokens = 0
        got_api_usage = False

        self.emit_progress({"event": "llm_call", "stage": stage, "judge": use_judge_model})
        for attempt in range(self.max_retries + 1):
            try:
                raw_output, api_p_tok, api_c_tok, _ = self._call_raw_provider(
                    prompt=current_prompt,
                    schema=schema,
                    use_judge_model=use_judge_model,
                    temperature=temperature,
                )
                cleaned_json = extract_json_payload(raw_output)
                if api_p_tok is not None and api_c_tok is not None:
                    acc_prompt_tokens += api_p_tok
                    acc_completion_tokens += api_c_tok
                    got_api_usage = True
                else:
                    acc_prompt_tokens += max(1, len(current_prompt) // 4)
                    acc_completion_tokens += max(1, len(cleaned_json) // 4)

                parsed_obj = schema.model_validate_json(cleaned_json)
                if memo_key is not None:
                    with self._memo_lock:
                        self._memo[memo_key] = parsed_obj.model_dump_json()
                if cache_path is not None:
                    try:
                        cache_path.parent.mkdir(parents=True, exist_ok=True)
                        cache_path.write_text(parsed_obj.model_dump_json(), encoding="utf-8")
                    except Exception:
                        pass
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                self.telemetry.record_call(
                    stage=stage,
                    model=target_model,
                    prompt_tokens=acc_prompt_tokens,
                    completion_tokens=acc_completion_tokens,
                    latency_ms=elapsed_ms,
                    retries_used=retries_used,
                    token_source="api_usage" if got_api_usage else "char_estimate",
                )
                return parsed_obj
            except LLMConnectionError:
                raise
            except (ValidationError, json.JSONDecodeError, KeyError, ValueError) as val_err:
                last_error = str(val_err)
                if attempt < self.max_retries:
                    retries_used += 1
                    current_prompt = (
                        f"{prompt}\n\n"
                        f"### JSON REPAIR INSTRUCTION (Attempt {attempt + 1}/{self.max_retries})\n"
                        f"Your previous JSON output failed Pydantic schema validation with this error:\n"
                        f"{last_error}\n"
                        f"Fix the JSON structure and return ONLY valid JSON matching `{schema.__name__}`."
                    )
                else:
                    break

        raise ValueError(
            f"Stage '{stage}' failed to generate valid {schema.__name__} from {provider}/{target_model} "
            f"after {self.max_retries} JSON repair retries. Last validation error: {last_error}"
        )

    def validate_and_repair_raw(
        self,
        schema: Type[T],
        raw_outputs: List[str],
        stage: str = "repair_test",
    ) -> T:
        """
        Deterministic entry point to test the JSON repair loop on a sequence of raw model responses
        (e.g., broken JSON on attempt 1 -> repaired valid JSON on attempt 2).
        """
        start_time = time.perf_counter()
        retries_used = 0
        last_err: Optional[Exception] = None
        for idx, raw in enumerate(raw_outputs):
            try:
                cleaned = extract_json_payload(raw)
                validated = schema.model_validate_json(cleaned)
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                self.telemetry.record_call(
                    stage=stage,
                    model=self.model,
                    prompt_tokens=120,
                    completion_tokens=max(1, len(cleaned) // 4),
                    latency_ms=elapsed_ms,
                    retries_used=retries_used,
                    token_source="test_harness",
                )
                return validated
            except Exception as exc:
                last_err = exc
                if idx < self.max_retries:
                    retries_used += 1
                else:
                    break
        raise ValueError(f"JSON repair failed after {retries_used} retries: {last_err}")
