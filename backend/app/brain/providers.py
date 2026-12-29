"""Vendor-neutral LLM clients (Gemini REST + OpenAI-compatible).

Replicated from Ultron (`providers/llm_openai.py` + `core/tasks/brain.py`)
for text-first enterprise tool calling across:
- Google Gemini REST (`gemini-2.5-flash`, `gemini-2.5-flash-lite`, etc.)
- Groq (`https://api.groq.com/openai/v1`)
- xAI Grok (`https://api.x.ai/v1`)
- OpenAI, OpenRouter, DeepSeek, Mistral, Ollama, LM Studio, llama.cpp
"""
from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.brain import schema as brain_schema

PRESETS: dict[str, str] = {
    "groq": "https://api.groq.com/openai/v1",
    "xai": "https://api.x.ai/v1",
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "mistral": "https://api.mistral.ai/v1",
    "ollama": "http://127.0.0.1:11434/v1",
    "lmstudio": "http://127.0.0.1:1234/v1",
    "llamacpp": "http://127.0.0.1:8080/v1",
}


@dataclass
class FunctionCall:
    id: str = ""
    name: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    sig: str = ""


def _terse(text: str, limit: int = 240) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[:limit - 3] + "..."


def normalise_url(url: str) -> str:
    """Fix common URL quirks (`localhost` -> `127.0.0.1`, missing scheme/path `/v1`)."""
    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    scheme, _, rest = url.partition("://")
    host, slash, path = rest.partition("/")
    if host.split(":")[0].lower() == "localhost":
        port = host.partition(":")[2]
        host = "127.0.0.1" + (f":{port}" if port else "")
    url = f"{scheme}://{host}{slash}{path}".rstrip("/")
    if not path:
        url += "/v1"
    return url


def is_loopback(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return host.lower() in ("127.0.0.1", "::1", "localhost") or host.startswith("127.")


def is_own_hardware(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    if host in ("localhost", "::1") or host.startswith("127.") or host.endswith((".local", ".lan")):
        return True
    parts = host.split(".")
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        a, b = int(parts[0]), int(parts[1])
        return a == 10 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)
    return False


def _salvage_json_args(raw: str) -> dict[str, Any]:
    raw = (raw or "").strip() or "{}"
    try:
        args = json.loads(raw)
    except Exception:
        args = {}
        if "{" in raw and "}" in raw:
            try:
                args = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
            except Exception:
                args = {}
    if not isinstance(args, dict):
        return {"value": args}
    return args


def to_openai_messages(turns: list[dict[str, Any]], system: str) -> list[dict[str, Any]]:
    """Convert vendor-neutral turns into OpenAI `/v1/chat/completions` messages."""
    msgs: list[dict[str, Any]] = []
    if system:
        msgs.append({"role": "system", "content": system})
    for t in turns:
        role = t.get("role")
        if role == "user":
            msgs.append({"role": "user", "content": t.get("text") or ""})
        elif role == "model":
            msg: dict[str, Any] = {"role": "assistant", "content": t.get("text") or None}
            calls = t.get("calls") or []
            if calls:
                msg["tool_calls"] = [
                    {
                        "id": c["id"],
                        "type": "function",
                        "function": {
                            "name": c["name"],
                            "arguments": json.dumps(c.get("args") or {}),
                        },
                    }
                    for c in calls
                ]
            msgs.append(msg)
        elif role == "tool":
            for r in t.get("results") or []:
                res_val = r.get("result")
                content = json.dumps(res_val, default=str) if not isinstance(res_val, str) else res_val
                msgs.append({
                    "role": "tool",
                    "tool_call_id": r["id"],
                    "name": r["name"],
                    "content": content,
                })
    return msgs


def to_gemini_contents(turns: list[dict[str, Any]], *, signatures: bool = True) -> list[dict[str, Any]]:
    """Convert vendor-neutral turns into Google Gemini REST `contents`."""
    out: list[dict[str, Any]] = []
    for t in turns:
        role = t.get("role")
        if role == "user":
            out.append({"role": "user", "parts": [{"text": t.get("text") or ""}]})
        elif role == "model":
            parts: list[dict[str, Any]] = []
            if t.get("text"):
                parts.append({"text": t["text"]})
            for c in t.get("calls") or []:
                part: dict[str, Any] = {
                    "functionCall": {
                        "name": c["name"],
                        "args": c.get("args") or {},
                    }
                }
                if signatures and c.get("sig"):
                    part["thoughtSignature"] = c["sig"]
                parts.append(part)
            if parts:
                out.append({"role": "model", "parts": parts})
        elif role == "tool":
            resp_parts = []
            for r in t.get("results") or []:
                res_val = r.get("result")
                response_obj = res_val if isinstance(res_val, dict) else {"result": res_val}
                resp_parts.append({
                    "functionResponse": {
                        "name": r["name"],
                        "response": response_obj,
                    }
                })
            if resp_parts:
                out.append({"role": "user", "parts": resp_parts})
    return out


class OpenAICompatClient:
    """Handles Groq, xAI Grok, OpenAI, OpenRouter, DeepSeek, Ollama, LM Studio."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout: float = 25.0,
        max_tools: int | None = None,
        max_tool_chars: int | None = None,
    ):
        self.base = normalise_url(base_url)
        self.model = (model or "").strip()
        self.key = (api_key or "").strip()
        self.timeout = float(timeout)
        self._trust_env = not is_loopback(self.base)

        if is_own_hardware(self.base) and max_tools is None and max_tool_chars is None:
            self.max_tools: int | None = 14
            self.max_tool_chars: int | None = 14_000
        else:
            self.max_tools = max_tools
            self.max_tool_chars = max_tool_chars

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.key:
            h["Authorization"] = f"Bearer {self.key}"
        return h

    def complete(
        self,
        *,
        system: str,
        turns: list[dict[str, Any]],
        tool_decls: list[dict[str, Any]] | None = None,
        timeout: float | None = None,
        temperature: float = 0.2,
    ) -> tuple[str, list[FunctionCall]]:
        messages = to_openai_messages(turns, system)
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "temperature": temperature,
        }
        if tool_decls:
            budgeted = brain_schema.budget(
                tool_decls,
                max_tools=self.max_tools,
                max_chars=self.max_tool_chars,
            )
            body["tools"] = brain_schema.to_openai(budgeted)
            body["tool_choice"] = "auto"

        effective_timeout = timeout or self.timeout
        try:
            with httpx.Client(timeout=effective_timeout, trust_env=self._trust_env) as cl:
                resp = cl.post(f"{self.base}/chat/completions", headers=self._headers(), json=body)
                if resp.status_code >= 400:
                    raise RuntimeError(f"{resp.status_code} {_terse(resp.text)}")
                data = resp.json()
        except Exception as exc:
            raise RuntimeError(f"{type(exc).__name__}: {_terse(str(exc))} ({self.base})") from exc

        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        text = (msg.get("content") or "").strip()

        calls: list[FunctionCall] = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") or {}
            name = (fn.get("name") or "").strip()
            if not name:
                continue
            args = _salvage_json_args(fn.get("arguments") or "{}")
            calls.append(
                FunctionCall(
                    id=tc.get("id") or f"call_{idx}_{int(time.time() * 1000)}",
                    name=name,
                    args=args,
                )
            )
        if not text and not calls:
            raise RuntimeError(f"empty answer from {self.model}")
        return text, calls

    def probe(self, timeout: float = 12.0) -> tuple[bool, str]:
        if not self.base:
            return False, "No base URL configured."
        if not self.model:
            return False, "No model selected."
        t0 = time.monotonic()
        try:
            text, _ = self.complete(
                system="Reply concisely.",
                turns=[{"role": "user", "text": "Reply with one word: ok"}],
                tool_decls=None,
                timeout=timeout,
                temperature=0.0,
            )
            took = time.monotonic() - t0
            return True, f"Answered in {took:.2f}s ({text[:30]})"
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "403" in msg:
                return False, "API key refused (401/403)."
            if "404" in msg:
                return False, f"Model '{self.model}' not found at endpoint."
            if "connect" in msg.lower() or "timed out" in msg.lower():
                return False, f"Endpoint unreachable ({self.base})."
            return False, _terse(msg, 120)


class GeminiRestClient:
    """Native Google Gemini REST v1beta client supporting multi-turn function calling + thought signatures."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, *, api_key: str, model: str = "gemini-3.1-flash-lite", timeout: float = 25.0):
        self.api_key = (api_key or "").strip()
        self.model = (model or "gemini-2.5-flash").strip()
        self.timeout = float(timeout)

    def _build_body(
        self,
        *,
        system: str,
        turns: list[dict[str, Any]],
        tool_decls: list[dict[str, Any]] | None,
        signatures: bool,
        temperature: float,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "contents": to_gemini_contents(turns, signatures=signatures),
            "generationConfig": {
                "temperature": temperature,
            },
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if tool_decls:
            body["tools"] = [{"functionDeclarations": brain_schema.to_gemini(tool_decls)}]
            body["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO"}}
        return body

    def _post(self, body: dict[str, Any], timeout: float) -> dict[str, Any]:
        url = f"{self.BASE_URL}/models/{self.model}:generateContent"
        with httpx.Client(timeout=timeout) as cl:
            resp = cl.post(
                url,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self.api_key,
                },
                json=body,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"{resp.status_code} {_terse(resp.text)}")
            return resp.json()

    def complete(
        self,
        *,
        system: str,
        turns: list[dict[str, Any]],
        tool_decls: list[dict[str, Any]] | None = None,
        timeout: float | None = None,
        temperature: float = 0.2,
    ) -> tuple[str, list[FunctionCall]]:
        if not self.api_key:
            raise RuntimeError("No Gemini API key configured")

        effective_timeout = timeout or self.timeout
        body = self._build_body(
            system=system,
            turns=turns,
            tool_decls=tool_decls,
            signatures=True,
            temperature=temperature,
        )
        try:
            data = self._post(body, effective_timeout)
        except Exception as exc:
            # Mirror Ultron's core/tasks/brain.py signature fallback after rung switches
            if "signature" not in str(exc).lower():
                raise
            body_no_sig = self._build_body(
                system=system,
                turns=turns,
                tool_decls=tool_decls,
                signatures=False,
                temperature=temperature,
            )
            data = self._post(body_no_sig, effective_timeout)

        cand = (data.get("candidates") or [{}])[0]
        parts = ((cand.get("content") or {}).get("parts")) or []
        texts: list[str] = []
        calls: list[FunctionCall] = []

        for part in parts:
            if part.get("thought") is True:
                continue
            fc = part.get("functionCall")
            if fc and fc.get("name"):
                sig = part.get("thoughtSignature") or ""
                if isinstance(sig, bytes):
                    sig = base64.b64encode(sig).decode("ascii")
                calls.append(
                    FunctionCall(
                        id=fc.get("id") or f"call_{len(calls)}_{int(time.time() * 1000)}",
                        name=fc["name"],
                        args=dict(fc.get("args") or {}),
                        sig=sig,
                    )
                )
            elif part.get("text"):
                texts.append(part["text"])

        out_text = "".join(texts).strip()
        if not out_text and not calls:
            reason = cand.get("finishReason") or "no_candidate"
            raise RuntimeError(f"empty answer ({reason})")
        return out_text, calls

    def probe(self, timeout: float = 12.0) -> tuple[bool, str]:
        if not self.api_key:
            return False, "No Gemini API key configured."
        t0 = time.monotonic()
        try:
            text, _ = self.complete(
                system="Reply concisely.",
                turns=[{"role": "user", "text": "Reply with one word: ok"}],
                tool_decls=None,
                timeout=timeout,
                temperature=0.0,
            )
            took = time.monotonic() - t0
            return True, f"Answered in {took:.2f}s ({text[:30]})"
        except Exception as exc:
            msg = str(exc)
            low = msg.lower()
            if "api_key_invalid" in low or "api key not valid" in low or "401" in msg:
                return False, "Gemini API key invalid."
            if "429" in msg or "resource_exhausted" in low:
                return False, "Gemini quota exceeded (429)."
            if "404" in msg:
                return False, f"Gemini model '{self.model}' not found."
            return False, _terse(msg, 120)
