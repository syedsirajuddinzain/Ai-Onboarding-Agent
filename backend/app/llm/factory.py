from app.config import get_settings
from app.llm.base import LLMProvider
from app.llm.ollama_provider import OllamaProvider

settings = get_settings()

_provider: LLMProvider | None = None
_override_active: bool = False


def get_llm_provider() -> LLMProvider:
    """Returns the configured legacy single-shot LLM provider."""
    global _provider
    if _provider is not None:
        return _provider

    if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        from app.llm.optional_providers import OpenAIProvider

        _provider = OpenAIProvider(settings.OPENAI_API_KEY)
    elif settings.LLM_PROVIDER == "anthropic" and settings.ANTHROPIC_API_KEY:
        from app.llm.optional_providers import AnthropicProvider

        _provider = AnthropicProvider(settings.ANTHROPIC_API_KEY)
    else:
        _provider = OllamaProvider()
    return _provider


def reset_llm_provider_cache():
    """Used by tests to clear a mock provider."""
    global _provider, _override_active
    _provider = None
    _override_active = False


def set_llm_provider_override(provider: LLMProvider):
    global _provider, _override_active
    _provider = provider
    _override_active = True


def get_llm_provider_override() -> LLMProvider | None:
    """Returns the active test override if set via set_llm_provider_override()."""
    return _provider if _override_active else None
