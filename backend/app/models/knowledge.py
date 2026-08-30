import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Text, Float, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid():
    return str(uuid.uuid4())


class DocumentConflict(Base):
    """A detected contradiction between two current document versions on
    the same topic. Populated by app/services/knowledge_health.py."""
    __tablename__ = "document_conflicts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    topic: Mapped[str] = mapped_column(String(250), nullable=False)
    document_a_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), nullable=False)
    document_b_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), nullable=False)
    snippet_a: Mapped[str] = mapped_column(Text, default="")
    snippet_b: Mapped[str] = mapped_column(Text, default="")
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved: Mapped[bool] = mapped_column(default=False)


class KnowledgeGap(Base):
    """A topic where employees repeatedly ask questions and retrieval
    confidence stays low — a signal that documentation is missing."""
    __tablename__ = "knowledge_gaps"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    topic: Mapped[str] = mapped_column(String(250), nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
