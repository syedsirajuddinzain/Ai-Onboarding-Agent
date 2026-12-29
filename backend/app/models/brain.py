"""Database models for Ultron Brain configuration and persistent per-user memory."""
import uuid
from datetime import datetime

from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class BrainConfig(Base):
    """Stores live AI Brain provider keys, priority, and custom instructions.

    Merged with environment variables at runtime so Admin/HR can configure or
    rotate Gemini / Groq / xAI Grok / OpenAI keys without redeploying.
    """

    __tablename__ = "brain_configs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="default")
    primary_provider: Mapped[str] = mapped_column(String(40), default="auto")

    gemini_api_key: Mapped[str] = mapped_column(Text, default="")
    gemini_model: Mapped[str] = mapped_column(String(120), default="gemini-3.1-flash-lite")

    groq_api_key: Mapped[str] = mapped_column(Text, default="")
    groq_model: Mapped[str] = mapped_column(String(120), default="llama-3.3-70b-versatile")

    xai_api_key: Mapped[str] = mapped_column(Text, default="")
    xai_model: Mapped[str] = mapped_column(String(120), default="grok-3-mini")

    openai_api_key: Mapped[str] = mapped_column(Text, default="")
    openai_model: Mapped[str] = mapped_column(String(120), default="gpt-4o-mini")

    openrouter_api_key: Mapped[str] = mapped_column(Text, default="")
    openrouter_model: Mapped[str] = mapped_column(String(120), default="meta-llama/llama-3.3-70b-instruct:free")

    deepseek_api_key: Mapped[str] = mapped_column(Text, default="")
    deepseek_model: Mapped[str] = mapped_column(String(120), default="deepseek-chat")

    custom_base_url: Mapped[str] = mapped_column(String(500), default="")
    custom_api_key: Mapped[str] = mapped_column(Text, default="")
    custom_model: Mapped[str] = mapped_column(String(120), default="")

    enable_local_ollama: Mapped[bool] = mapped_column(Boolean, default=False)
    system_instructions: Mapped[str] = mapped_column(Text, default="")
    embedding_signature: Mapped[str] = mapped_column(String(80), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AgentMemory(Base):
    """Per-user persistent memory so the Ultron Brain remembers facts and
    workplace preferences across conversations."""

    __tablename__ = "agent_memories"
    __table_args__ = (UniqueConstraint("user_id", "mem_key", name="uq_agent_memory_user_key"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    mem_key: Mapped[str] = mapped_column(String(120), nullable=False)
    mem_value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user: Mapped["User"] = relationship()
