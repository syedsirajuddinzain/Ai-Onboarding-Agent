import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, Integer, Boolean, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.config import get_settings
from app.models.enums import DocumentStatus, DocumentCategory

settings = get_settings()


def _uuid():
    return str(uuid.uuid4())


class Document(Base):
    """A logical document (e.g. "Leave Policy"). Its actual content lives
    in DocumentVersion rows so we can keep full version history while only
    ever retrieving from the current version."""
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    category: Mapped[DocumentCategory] = mapped_column(SAEnum(DocumentCategory), default=DocumentCategory.GENERAL)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True)

    # Roles allowed to see this document (comma-separated UserRole values,
    # e.g. "ADMIN,HR". Empty/NULL = visible to everyone). Kept simple and
    # explicit so permission checks are easy to audit.
    allowed_roles: Mapped[str] = mapped_column(String(200), default="")

    current_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("document_versions.id", use_alter=True, name="fk_doc_current_version"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    versions: Mapped[list["DocumentVersion"]] = relationship(
        back_populates="document", foreign_keys="DocumentVersion.document_id", order_by="DocumentVersion.version_number"
    )
    current_version: Mapped["DocumentVersion"] = relationship(foreign_keys=[current_version_id], post_update=True)
    owner: Mapped["Employee"] = relationship()


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)

    filename: Mapped[str] = mapped_column(String(300), default="")
    file_type: Mapped[str] = mapped_column(String(10), default="")
    raw_text: Mapped[str] = mapped_column(Text, default="")

    status: Mapped[DocumentStatus] = mapped_column(SAEnum(DocumentStatus), default=DocumentStatus.PROCESSING)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)

    uploaded_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    document: Mapped["Document"] = relationship(back_populates="versions", foreign_keys=[document_id])
    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="version", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """One retrievable unit of text + its embedding. Only chunks belonging
    to a version with is_current=True are ever considered during retrieval
    (enforced in app/rag/retriever.py) — this is what makes newly uploaded
    document versions take priority automatically."""
    __tablename__ = "document_chunks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    version_id: Mapped[str] = mapped_column(ForeignKey("document_versions.id"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.EMBEDDING_DIM), nullable=True)

    version: Mapped["DocumentVersion"] = relationship(back_populates="chunks")
