"""Default, free, local LLM backend: Ollama's /api/generate endpoint."""
import httpx

from app.config import get_settings
from app.llm.base import LLMProvider, LLMUnavailableError

settings = get_settings()


class OllamaProvider(LLMProvider):
    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        try:
            resp = httpx.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "system": system_prompt,
                    "prompt": user_prompt,
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
                timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "").strip()
        except (httpx.HTTPError, httpx.TimeoutException) as exc:
            raise LLMUnavailableError(
                f"Could not reach Ollama at {self.base_url} (model={self.model}). "
                f"Is `ollama serve` running and has `ollama pull {self.model}` been run? "
                f"Underlying error: {exc}"
            ) from exc

    def health_check(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False
