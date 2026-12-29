"""Vendor-neutral tool declarations & dialect converters.

Replicated from Ultron's `providers/schema.py` so every HRMS tool definition
is declared once and translated cleanly across:
- Google Gemini REST (`functionDeclarations`)
- OpenAI-compatible APIs (xAI Grok, Groq, OpenAI, OpenRouter, DeepSeek, Ollama)
"""
from __future__ import annotations

from typing import Any, Iterable

CORE_TOOLS: tuple[str, ...] = (
    "apply_for_leave",
    "get_my_leave_balances",
    "clock_in_attendance",
    "clock_out_attendance",
    "get_my_attendance",
    "get_my_payroll",
    "get_my_assets",
    "get_my_onboarding",
    "complete_onboarding_task",
    "create_it_ticket",
    "search_knowledge_base",
    "get_my_profile",
    "save_user_preference",
    "recall_user_preferences",
)


def _json_schema(node: Any) -> Any:
    """Convert Gemini-style uppercase JSON types to lowercase JSON Schema recursively."""
    if isinstance(node, list):
        return [_json_schema(v) for v in node]
    if not isinstance(node, dict):
        return node

    out: dict[str, Any] = {}
    for k, v in node.items():
        if k == "type" and isinstance(v, str):
            out[k] = v.lower()
        elif isinstance(v, (dict, list)):
            out[k] = _json_schema(v)
        else:
            out[k] = v

    if out.get("type") == "object" and "properties" not in out:
        out["properties"] = {}
    return out


def _parts(decl: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    name = decl.get("name", "")
    desc = decl.get("description", "")
    params = decl.get("parameters") or {"type": "OBJECT", "properties": {}}
    return name, desc, params


def to_openai(decls: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert tool declarations to OpenAI / Groq / xAI Grok / Ollama tool format."""
    out = []
    for d in decls:
        name, desc, params = _parts(d)
        if not name:
            continue
        out.append({
            "type": "function",
            "function": {
                "name": name,
                "description": desc,
                "parameters": _json_schema(params),
            },
        })
    return out


def to_gemini(decls: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert tool declarations to Gemini REST `functionDeclarations` format."""
    out = []
    for d in decls:
        name, desc, params = _parts(d)
        if not name:
            continue
        out.append({
            "name": name,
            "description": desc,
            "parameters": params,
        })
    return out


def budget(
    decls: list[dict[str, Any]],
    *,
    max_tools: int | None = None,
    max_chars: int | None = None,
) -> list[dict[str, Any]]:
    """Trim declaration list core-first for smaller local models with tighter context limits."""
    if max_tools is None and max_chars is None:
        return list(decls)

    core_rank = {name: i for i, name in enumerate(CORE_TOOLS)}
    ordered = sorted(
        decls,
        key=lambda d: (0, core_rank[d["name"]]) if d.get("name") in core_rank else (1, 0),
    )
    chosen: list[dict[str, Any]] = []
    total_chars = 0
    for d in ordered:
        if max_tools is not None and len(chosen) >= max_tools:
            break
        size = len(str(d))
        if max_chars is not None and chosen and (total_chars + size) > max_chars:
            break
        chosen.append(d)
        total_chars += size
    return chosen
