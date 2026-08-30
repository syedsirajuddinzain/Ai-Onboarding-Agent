"""OPTIONAL paid providers. Never required -- the app is fully functional
on Ollama alone. These are only imported/instantiated if the operator
explicitly sets LLM_PROVIDER=openai|anthropic AND supplies a key."""
from app.llm.base import LLMProvider, LLMUnavailableError


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        import httpx

        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:  # noqa: BLE001
            raise LLMUnavailableError(str(exc)) from exc

    def health_check(self) -> bool:
        return bool(self.api_key)


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        import httpx

        try:
            resp = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                json={
                    "model": "claude-sonnet-4-6",
                    "max_tokens": 1024,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                timeout=60,
            )
            resp.raise_for_status()
            return "".join(b.get("text", "") for b in resp.json().get("content", [])).strip()
        except Exception as exc:  # noqa: BLE001
            raise LLMUnavailableError(str(exc)) from exc

    def health_check(self) -> bool:
        return bool(self.api_key)
