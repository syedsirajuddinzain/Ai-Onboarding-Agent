from app.config import get_settings
from app.llm.base import LLMProvider
from app.llm.ollama_provider import OllamaProvider

settings = get_settings()

_provider: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    """Returns the configured LLM provider. Ollama is the default and the
    only provider required to run the app. OpenAI/Anthropic are optional
    and only activated if LLM_PROVIDER is explicitly set and a key is
    present -- see app/llm/optional_providers.py."""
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
    """Used by tests to swap in a mock provider."""
    global _provider
    _provider = None


def set_llm_provider_override(provider: LLMProvider):
    global _provider
    _provider = provider
