"""Ultron Multi-Provider Ladder & Cooldown Fault Tolerance.

Replicated from Ultron (`core/gemini.py` + `core/tasks/brain.py`).
Supports Google Gemini (multi-model ladder + multi-key), Groq, xAI Grok,
OpenAI, OpenRouter, DeepSeek, Custom OpenAI endpoints, and local Ollama.

Every rung failure is classified into key error, quota exhaustion (429),
service overload (503/504), or retired/unsupported (404/403) so failing
rungs rest automatically without repeatedly stalling user turns.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.brain.providers import GeminiRestClient, OpenAICompatClient, PRESETS
from app.config import get_settings
from app.models.brain import BrainConfig

logger = logging.getLogger("app.brain.ladder")

DEFAULT_GEMINI_LADDER: tuple[str, ...] = (
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
)

DEFAULT_GROQ_LADDER: tuple[str, ...] = (
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)

DEFAULT_XAI_LADDER: tuple[str, ...] = (
    "grok-3-mini",
    "grok-3-fast",
    "grok-2-latest",
)

_COOLDOWN_SECONDS = 300       # 5 min cooldown on 429 quota
_UNAVAILABLE_SECONDS = 1800   # 30 min cooldown on 503/504 overload
_GONE_SECONDS = 6 * 60 * 60   # 6 hr cooldown on 404/403 unsupported model

_NETWORK_HINTS = (
    "connecterror",
    "connection",
    "timed out",
    "timeout",
    "getaddrinfo",
    "temporarily",
    "network",
    "unreachable",
    "reset by peer",
)

_cool_lock = threading.Lock()
_cooldown: dict[str, float] = {}
_gone: set[str] = set()
_last_key_fingerprint: str = ""


class NoModelError(RuntimeError):
    """Raised when no configured provider answered in the ladder."""

    def __init__(self, message: str, *, transient: bool = False):
        super().__init__(message)
        self.transient = transient


@dataclass
class RuntimeBrainSettings:
    primary_provider: str = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    xai_api_key: str = ""
    xai_model: str = "grok-3-mini"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    custom_base_url: str = ""
    custom_api_key: str = ""
    custom_model: str = ""
    enable_local_ollama: bool = False
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    system_instructions: str = ""
    timeout_seconds: float = 25.0


def load_runtime_settings(db: Session | None = None) -> RuntimeBrainSettings:
    """Merge DB-stored BrainConfig with environment settings (DB overrides empty env or vice-versa cleanly)."""
    s = get_settings()
    row: BrainConfig | None = None
    if db is not None:
        try:
            row = db.get(BrainConfig, "default")
        except Exception:
            row = None

    def pick(db_val: str | None, *env_vals: str) -> str:
        val = (db_val or "").strip()
        if val:
            return val
        for ev in env_vals:
            if (ev or "").strip():
                return ev.strip()
        return ""

    primary = pick(row.primary_provider if row else None, s.BRAIN_PRIMARY_PROVIDER, "auto").lower()
    cfg = RuntimeBrainSettings(
        primary_provider=primary,
        gemini_api_key=pick(row.gemini_api_key if row else None, s.GEMINI_API_KEY, s.GOOGLE_API_KEY),
        gemini_model=pick(row.gemini_model if row else None, s.GEMINI_MODEL, "gemini-3.1-flash-lite"),
        groq_api_key=pick(row.groq_api_key if row else None, s.GROQ_API_KEY),
        groq_model=pick(row.groq_model if row else None, s.GROQ_MODEL, "llama-3.3-70b-versatile"),
        xai_api_key=pick(row.xai_api_key if row else None, s.XAI_API_KEY, s.GROK_API_KEY),
        xai_model=pick(row.xai_model if row else None, s.XAI_MODEL, "grok-3-mini"),
        openai_api_key=pick(row.openai_api_key if row else None, s.OPENAI_API_KEY),
        openai_model=pick(row.openai_model if row else None, s.OPENAI_MODEL, "gpt-4o-mini"),
        openrouter_api_key=pick(row.openrouter_api_key if row else None, s.OPENROUTER_API_KEY),
        openrouter_model=pick(row.openrouter_model if row else None, s.OPENROUTER_MODEL, "meta-llama/llama-3.3-70b-instruct:free"),
        deepseek_api_key=pick(row.deepseek_api_key if row else None, s.DEEPSEEK_API_KEY),
        deepseek_model=pick(row.deepseek_model if row else None, s.DEEPSEEK_MODEL, "deepseek-chat"),
        custom_base_url=pick(row.custom_base_url if row else None, s.CUSTOM_LLM_BASE_URL),
        custom_api_key=pick(row.custom_api_key if row else None, s.CUSTOM_LLM_API_KEY),
        custom_model=pick(row.custom_model if row else None, s.CUSTOM_LLM_MODEL),
        enable_local_ollama=bool(
            (row.enable_local_ollama if row else False)
            or s.ENABLE_LOCAL_OLLAMA
            or (s.LLM_PROVIDER == "ollama" and not os.environ.get("RENDER"))
        ),
        ollama_base_url=s.OLLAMA_BASE_URL,
        ollama_model=s.OLLAMA_MODEL,
        system_instructions=(row.system_instructions or "").strip() if row else "",
        timeout_seconds=float(s.LLM_REQUEST_TIMEOUT_SECONDS or 25),
    )

    # Reset cooldowns immediately whenever configured credentials change
    global _last_key_fingerprint
    fp = f"{cfg.gemini_api_key[:8]}|{cfg.groq_api_key[:8]}|{cfg.xai_api_key[:8]}|{cfg.openai_api_key[:8]}|{cfg.custom_base_url}"
    if _last_key_fingerprint and fp != _last_key_fingerprint:
        reset_cooldowns()
    _last_key_fingerprint = fp
    return cfg


def reset_cooldowns() -> None:
    with _cool_lock:
        _cooldown.clear()
        _gone.clear()


def _cool(rung_id: str, seconds: float = _COOLDOWN_SECONDS) -> None:
    with _cool_lock:
        _cooldown[rung_id] = time.monotonic() + seconds
        if seconds >= _GONE_SECONDS:
            _gone.add(rung_id)
        else:
            _gone.discard(rung_id)


def _is_cooling(rung_id: str) -> bool:
    with _cool_lock:
        until = _cooldown.get(rung_id, 0.0)
        if until and time.monotonic() < until:
            return True
        _cooldown.pop(rung_id, None)
        _gone.discard(rung_id)
        return False


def is_key_error(err: str) -> bool:
    low = err.lower()
    return (
        "api key not valid" in low
        or "api_key_invalid" in low
        or "api key expired" in low
        or "invalid api key" in low
        or "incorrect api key" in low
        or "401 " in err
        or "401:" in err
        or "unauthorized" in low
    )


def is_quota_error(err: str) -> bool:
    return "429" in err or "RESOURCE_EXHAUSTED" in err or "rate limit" in err.lower()


def is_unavailable_error(err: str) -> bool:
    low = err.lower()
    return "503" in err or "504" in err or "unavailable" in low or "deadline_exceeded" in low


def is_gone_error(err: str) -> bool:
    low = err.lower()
    return "404" in err or "not found" in low or "is not supported" in low or "403" in err or "permission" in low


def is_network_error(err: str) -> bool:
    low = err.lower()
    return any(h in low for h in _NETWORK_HINTS)


@dataclass
class LadderRung:
    rung_id: str
    provider: str       # gemini | groq | xai | openai | openrouter | deepseek | custom | ollama
    model: str
    api_key: str = ""
    base_url: str = ""


def build_ladder(cfg: RuntimeBrainSettings) -> list[LadderRung]:
    """Assemble prioritized, deduplicated ladder rungs across all configured providers."""
    by_provider: dict[str, list[LadderRung]] = {
        "gemini": [],
        "groq": [],
        "xai": [],
        "openai": [],
        "openrouter": [],
        "deepseek": [],
        "custom": [],
        "ollama": [],
    }

    # Support comma-separated backup Gemini keys too
    gemini_keys = [k.strip() for k in cfg.gemini_api_key.split(",") if k.strip()]
    for key_idx, g_key in enumerate(gemini_keys):
        models = [cfg.gemini_model] + [m for m in DEFAULT_GEMINI_LADDER if m != cfg.gemini_model]
        for m in models:
            if m:
                by_provider["gemini"].append(
                    LadderRung(rung_id=f"gemini:{key_idx}:{m}", provider="gemini", model=m, api_key=g_key)
                )

    if cfg.groq_api_key:
        for m in [cfg.groq_model] + [x for x in DEFAULT_GROQ_LADDER if x != cfg.groq_model]:
            if m:
                by_provider["groq"].append(
                    LadderRung(
                        rung_id=f"groq:{m}",
                        provider="groq",
                        model=m,
                        api_key=cfg.groq_api_key,
                        base_url=PRESETS["groq"],
                    )
                )

    if cfg.xai_api_key:
        for m in [cfg.xai_model] + [x for x in DEFAULT_XAI_LADDER if x != cfg.xai_model]:
            if m:
                by_provider["xai"].append(
                    LadderRung(
                        rung_id=f"xai:{m}",
                        provider="xai",
                        model=m,
                        api_key=cfg.xai_api_key,
                        base_url=PRESETS["xai"],
                    )
                )

    if cfg.openai_api_key:
        by_provider["openai"].append(
            LadderRung(
                rung_id=f"openai:{cfg.openai_model}",
                provider="openai",
                model=cfg.openai_model,
                api_key=cfg.openai_api_key,
                base_url=PRESETS["openai"],
            )
        )

    if cfg.openrouter_api_key:
        by_provider["openrouter"].append(
            LadderRung(
                rung_id=f"openrouter:{cfg.openrouter_model}",
                provider="openrouter",
                model=cfg.openrouter_model,
                api_key=cfg.openrouter_api_key,
                base_url=PRESETS["openrouter"],
            )
        )

    if cfg.deepseek_api_key:
        by_provider["deepseek"].append(
            LadderRung(
                rung_id=f"deepseek:{cfg.deepseek_model}",
                provider="deepseek",
                model=cfg.deepseek_model,
                api_key=cfg.deepseek_api_key,
                base_url=PRESETS["deepseek"],
            )
        )

    if cfg.custom_base_url and cfg.custom_model:
        by_provider["custom"].append(
            LadderRung(
                rung_id=f"custom:{cfg.custom_model}",
                provider="custom",
                model=cfg.custom_model,
                api_key=cfg.custom_api_key,
                base_url=cfg.custom_base_url,
            )
        )

    if cfg.enable_local_ollama and cfg.ollama_base_url and cfg.ollama_model:
        by_provider["ollama"].append(
            LadderRung(
                rung_id=f"ollama:{cfg.ollama_model}",
                provider="ollama",
                model=cfg.ollama_model,
                base_url=cfg.ollama_base_url,
            )
        )

    default_order = ["gemini", "groq", "xai", "openai", "openrouter", "deepseek", "custom", "ollama"]
    if cfg.primary_provider in default_order:
        order = [cfg.primary_provider] + [p for p in default_order if p != cfg.primary_provider]
    else:
        order = default_order

    rungs: list[LadderRung] = []
    for p in order:
        rungs.extend(by_provider[p])
    return rungs


def usable_rungs(rungs: list[LadderRung]) -> list[LadderRung]:
    ready = [r for r in rungs if not _is_cooling(r.rung_id)]
    if ready:
        return ready
    with _cool_lock:
        passing = sorted(
            (r for r in rungs if r.rung_id not in _gone),
            key=lambda r: _cooldown.get(r.rung_id, 0.0),
        )
    return passing or rungs


def ask_brain(
    *,
    system: str,
    turns: list[dict[str, Any]],
    tool_decls: list[dict[str, Any]] | None,
    cfg: RuntimeBrainSettings,
) -> dict[str, Any]:
    """Execute one vendor-neutral cognitive round across the Ultron ladder."""
    rungs = build_ladder(cfg)
    if not rungs:
        raise NoModelError(
            "No LLM API key or provider configured yet (add GEMINI_API_KEY, GROQ_API_KEY, or XAI_API_KEY in AI Brain Settings or environment variables).",
            transient=False,
        )

    tried = usable_rungs(rungs)
    refused_providers: set[str] = set()
    errors: list[str] = []
    transient = False

    for rung in tried:
        if rung.provider in refused_providers:
            continue
        try:
            if rung.provider == "gemini":
                client = GeminiRestClient(
                    api_key=rung.api_key,
                    model=rung.model,
                    timeout=min(cfg.timeout_seconds, 20.0),
                )
            else:
                # Keep local Ollama timeout snappy so unreachable localhost never stalls cloud
                rung_timeout = 8.0 if rung.provider == "ollama" else min(cfg.timeout_seconds, 22.0)
                client = OpenAICompatClient(
                    base_url=rung.base_url,
                    model=rung.model,
                    api_key=rung.api_key,
                    timeout=rung_timeout,
                )

            text, calls = client.complete(
                system=system,
                turns=turns,
                tool_decls=tool_decls,
            )
            return {
                "text": text,
                "calls": [
                    {"id": c.id, "name": c.name, "args": c.args, "sig": c.sig}
                    for c in calls
                ],
                "provider": rung.provider,
                "model": rung.model,
            }
        except Exception as exc:
            msg = str(exc)
            errors.append(f"{rung.rung_id}: {msg[:160]}")
            if is_key_error(msg):
                refused_providers.add(rung.provider)
                logger.warning("[Brain] Key refused for provider %s: %s", rung.provider, msg[:120])
            elif is_quota_error(msg):
                _cool(rung.rung_id, _COOLDOWN_SECONDS)
                transient = True
                logger.warning("[Brain] %s quota exceeded — cooling %ds", rung.rung_id, _COOLDOWN_SECONDS)
            elif is_unavailable_error(msg):
                _cool(rung.rung_id, _UNAVAILABLE_SECONDS)
                transient = True
                logger.warning("[Brain] %s unavailable — cooling %ds", rung.rung_id, _UNAVAILABLE_SECONDS)
            elif is_gone_error(msg):
                _cool(rung.rung_id, _GONE_SECONDS)
                logger.warning("[Brain] %s unsupported/not found — set aside 6h", rung.rung_id)
            elif is_network_error(msg):
                _cool(rung.rung_id, 120)
                transient = True
                logger.warning("[Brain] %s network failure — cooling 120s: %s", rung.rung_id, msg[:120])
            else:
                transient = True
                logger.warning("[Brain] %s failed: %s", rung.rung_id, msg[:140])

    raise NoModelError("All brain ladder rungs failed: " + " | ".join(errors[:4]), transient=transient)


def get_ladder_status(db: Session | None = None) -> dict[str, Any]:
    """Return live provider configuration & cooldown state (keys masked cleanly)."""
    cfg = load_runtime_settings(db)
    rungs = build_ladder(cfg)
    now = time.monotonic()

    def _mask(key: str) -> str:
        if not key:
            return ""
        first = key.split(",")[0].strip()
        if len(first) <= 8:
            return "••••"
        return f"{first[:4]}••••{first[-4:]}"

    with _cool_lock:
        rung_states = []
        for r in rungs:
            until = _cooldown.get(r.rung_id, 0.0)
            remaining = max(0, int(until - now)) if until > now else 0
            rung_states.append({
                "rung_id": r.rung_id,
                "provider": r.provider,
                "model": r.model,
                "status": "gone" if r.rung_id in _gone and remaining > 0 else ("cooldown" if remaining > 0 else "ready"),
                "cooldown_seconds_left": remaining,
            })

    return {
        "primary_provider": cfg.primary_provider,
        "has_any_llm": len(rungs) > 0,
        "system_instructions": cfg.system_instructions,
        "providers": {
            "gemini": {
                "configured": bool(cfg.gemini_api_key),
                "masked_key": _mask(cfg.gemini_api_key),
                "model": cfg.gemini_model,
            },
            "groq": {
                "configured": bool(cfg.groq_api_key),
                "masked_key": _mask(cfg.groq_api_key),
                "model": cfg.groq_model,
            },
            "xai": {
                "configured": bool(cfg.xai_api_key),
                "masked_key": _mask(cfg.xai_api_key),
                "model": cfg.xai_model,
            },
            "openai": {
                "configured": bool(cfg.openai_api_key),
                "masked_key": _mask(cfg.openai_api_key),
                "model": cfg.openai_model,
            },
            "openrouter": {
                "configured": bool(cfg.openrouter_api_key),
                "masked_key": _mask(cfg.openrouter_api_key),
                "model": cfg.openrouter_model,
            },
            "deepseek": {
                "configured": bool(cfg.deepseek_api_key),
                "masked_key": _mask(cfg.deepseek_api_key),
                "model": cfg.deepseek_model,
            },
            "custom": {
                "configured": bool(cfg.custom_base_url and cfg.custom_model),
                "base_url": cfg.custom_base_url,
                "masked_key": _mask(cfg.custom_api_key),
                "model": cfg.custom_model,
            },
            "ollama": {
                "configured": cfg.enable_local_ollama,
                "base_url": cfg.ollama_base_url,
                "model": cfg.ollama_model,
            },
        },
        "rungs": rung_states,
    }
