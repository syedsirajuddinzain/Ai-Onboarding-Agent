"""API Router for the Ultron AI Brain Configuration, Live Probe & Cooldown Control."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin_or_hr
from app.brain.ladder import (
    get_ladder_status,
    load_runtime_settings,
    reset_cooldowns,
)
from app.brain.providers import PRESETS, GeminiRestClient, OpenAICompatClient
from app.database import get_db
from app.models.brain import BrainConfig
from app.models.org import User
from app.services.audit import log_action

router = APIRouter(prefix="/api/brain", tags=["brain"])


class BrainConfigUpdate(BaseModel):
    primary_provider: Optional[str] = None
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    groq_api_key: Optional[str] = None
    groq_model: Optional[str] = None
    xai_api_key: Optional[str] = None
    xai_model: Optional[str] = None
    openai_api_key: Optional[str] = None
    openai_model: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    openrouter_model: Optional[str] = None
    deepseek_api_key: Optional[str] = None
    deepseek_model: Optional[str] = None
    custom_base_url: Optional[str] = None
    custom_api_key: Optional[str] = None
    custom_model: Optional[str] = None
    enable_local_ollama: Optional[bool] = None
    system_instructions: Optional[str] = None


class ProbeRequest(BaseModel):
    provider: str  # gemini | groq | xai | openai | openrouter | deepseek | custom | ollama
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None


def _get_or_create_config(db: Session) -> BrainConfig:
    row = db.get(BrainConfig, "default")
    if not row:
        row = BrainConfig(id="default")
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("/my-status")
def my_brain_status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Safe non-secret brain status visible to any authenticated employee in the Assistant UI."""
    status = get_ladder_status(db)
    ready_rungs = [r for r in status["rungs"] if r["status"] == "ready"]
    active_providers = [name for name, info in status["providers"].items() if info.get("configured")]
    return {
        "has_any_llm": status["has_any_llm"],
        "primary_provider": status["primary_provider"],
        "active_providers": active_providers,
        "ready_rung_count": len(ready_rungs),
        "top_model": ready_rungs[0]["model"] if ready_rungs else None,
        "top_provider": ready_rungs[0]["provider"] if ready_rungs else None,
    }


@router.get("/status")
def get_brain_status(db: Session = Depends(get_db), admin: User = Depends(require_admin_or_hr)):
    """Full masked provider settings, active ladder rungs, and cooldown timers (Admin/HR)."""
    return get_ladder_status(db)


@router.put("/config")
def update_brain_config(
    payload: BrainConfigUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin_or_hr),
):
    """Persist new API keys, models, or primary provider priority to PostgreSQL."""
    row = _get_or_create_config(db)

    def _update_key(field_name: str, val: Optional[str]):
        if val is None:
            return
        stripped = val.strip()
        # Preserve existing stored key if masked placeholder submitted, allow explicit "" to clear
        if "••••" in stripped:
            return
        setattr(row, field_name, stripped)

    if payload.primary_provider is not None:
        row.primary_provider = payload.primary_provider.strip().lower() or "auto"

    _update_key("gemini_api_key", payload.gemini_api_key)
    if payload.gemini_model is not None:
        row.gemini_model = payload.gemini_model.strip() or "gemini-3.1-flash-lite"

    _update_key("groq_api_key", payload.groq_api_key)
    if payload.groq_model is not None:
        row.groq_model = payload.groq_model.strip() or "llama-3.3-70b-versatile"

    _update_key("xai_api_key", payload.xai_api_key)
    if payload.xai_model is not None:
        row.xai_model = payload.xai_model.strip() or "grok-3-mini"

    _update_key("openai_api_key", payload.openai_api_key)
    if payload.openai_model is not None:
        row.openai_model = payload.openai_model.strip() or "gpt-4o-mini"

    _update_key("openrouter_api_key", payload.openrouter_api_key)
    if payload.openrouter_model is not None:
        row.openrouter_model = payload.openrouter_model.strip() or "meta-llama/llama-3.3-70b-instruct:free"

    _update_key("deepseek_api_key", payload.deepseek_api_key)
    if payload.deepseek_model is not None:
        row.deepseek_model = payload.deepseek_model.strip() or "deepseek-chat"

    if payload.custom_base_url is not None:
        row.custom_base_url = payload.custom_base_url.strip()
    _update_key("custom_api_key", payload.custom_api_key)
    if payload.custom_model is not None:
        row.custom_model = payload.custom_model.strip()

    if payload.enable_local_ollama is not None:
        row.enable_local_ollama = payload.enable_local_ollama
    if payload.system_instructions is not None:
        row.system_instructions = payload.system_instructions.strip()

    db.commit()
    reset_cooldowns()
    log_action(db, user=admin, action="UPDATE_BRAIN_CONFIG", resource=f"primary={row.primary_provider}", success=True)
    return get_ladder_status(db)


@router.post("/probe")
def probe_brain_provider(
    payload: ProbeRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin_or_hr),
):
    """Run Ultron-style single-token reachability & auth verification for a provider."""
    cfg = load_runtime_settings(db)
    p = payload.provider.strip().lower()

    def _pick_key(explicit: Optional[str], stored: str) -> str:
        val = (explicit or "").strip()
        if not val or "••••" in val:
            return stored.split(",")[0].strip() if stored else ""
        return val.split(",")[0].strip()

    if p == "gemini":
        key = _pick_key(payload.api_key, cfg.gemini_api_key)
        model = (payload.model or cfg.gemini_model or "gemini-3.1-flash-lite").strip()
        ok, message = GeminiRestClient(api_key=key, model=model).probe()
        return {"ok": ok, "provider": p, "model": model, "message": message}

    if p in ("groq", "xai", "openai", "openrouter", "deepseek", "custom", "ollama"):
        stored_map = {
            "groq": (PRESETS["groq"], cfg.groq_api_key, cfg.groq_model),
            "xai": (PRESETS["xai"], cfg.xai_api_key, cfg.xai_model),
            "openai": (PRESETS["openai"], cfg.openai_api_key, cfg.openai_model),
            "openrouter": (PRESETS["openrouter"], cfg.openrouter_api_key, cfg.openrouter_model),
            "deepseek": (PRESETS["deepseek"], cfg.deepseek_api_key, cfg.deepseek_model),
            "custom": (cfg.custom_base_url, cfg.custom_api_key, cfg.custom_model),
            "ollama": (cfg.ollama_base_url, "", cfg.ollama_model),
        }
        default_url, stored_key, default_model = stored_map[p]
        base_url = (payload.base_url or default_url or "").strip()
        key = _pick_key(payload.api_key, stored_key)
        model = (payload.model or default_model or "").strip()
        ok, message = OpenAICompatClient(base_url=base_url, model=model, api_key=key, timeout=12.0).probe()
        return {"ok": ok, "provider": p, "model": model, "message": message}

    raise HTTPException(status_code=400, detail=f"Unknown provider '{p}'")


@router.post("/reset-cooldowns")
def clear_cooldowns(db: Session = Depends(get_db), admin: User = Depends(require_admin_or_hr)):
    reset_cooldowns()
    log_action(db, user=admin, action="RESET_BRAIN_COOLDOWNS", resource="all", success=True)
    return get_ladder_status(db)
