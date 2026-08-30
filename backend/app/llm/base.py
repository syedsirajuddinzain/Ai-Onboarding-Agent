"""LLM provider abstraction (Section 45). The rest of the app talks only
to LLMProvider so a new backend can be added without touching callers."""
from abc import ABC, abstractmethod


class LLMUnavailableError(Exception):
    """Raised when the configured LLM backend can't be reached."""


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        ...

    @abstractmethod
    def health_check(self) -> bool:
        ...
