"""
Real ingestion pipeline (Section 8 / 9 of the spec):

Admin uploads -> validate -> extract text -> clean -> chunk -> embed
locally -> store vectors + metadata -> mark indexed.

This module also implements dynamic versioning (Section 9/10): uploading
a new version for an existing Document preserves the old DocumentVersion
row untouched, creates a new one, re-indexes only the new one, and flips
`is_current` / `Document.current_version_id` atomically so retrieval
immediately prefers the new content — with no conditional logic keyed to
document content anywhere in this path.
"""
import logging
import re

from sqlalchemy.orm import Session

from app.models.documents import Document, DocumentVersion, DocumentChunk
from app.models.enums import DocumentStatus
from app.rag.chunking import chunk_text
from app.rag.embeddings import get_embedding_provider
from app.rag.extraction import extract_text

logger = logging.getLogger("app.rag.ingestion")


def _clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def ingest_document_version(
    db: Session,
    *,
    document: Document,
    file_path: str,
    file_type: str,
    filename: str,
    uploaded_by_id: str | None,
) -> DocumentVersion:
    next_version_number = 1 + max((v.version_number for v in document.versions), default=0)

    version = DocumentVersion(
        document_id=document.id,
        version_number=next_version_number,
        filename=filename,
        file_type=file_type,
        status=DocumentStatus.PROCESSING,
        is_current=False,
        uploaded_by_id=uploaded_by_id,
    )
    db.add(version)
    db.flush()

    try:
        raw_text = extract_text(file_path, file_type)
        cleaned = _clean_text(raw_text)
        if not cleaned:
            raise ValueError("No extractable text found in document.")

        version.raw_text = cleaned

        chunks = chunk_text(cleaned)
        embedder = get_embedding_provider()
        vectors = embedder.embed(chunks)

        for idx, (chunk_content, vector) in enumerate(zip(chunks, vectors)):
            db.add(DocumentChunk(version_id=version.id, chunk_index=idx, content=chunk_content, embedding=vector))

        version.chunk_count = len(chunks)
        version.status = DocumentStatus.INDEXED

    except Exception as exc:  # noqa: BLE001
        logger.exception("Ingestion failed for document %s", document.id)
        version.status = DocumentStatus.FAILED
        db.flush()
        raise

    # Flip "current" atomically: unmark previous current version(s),
    # mark this one current, and point the parent Document at it. Old
    # versions and their chunks are preserved for history but excluded
    # from retrieval (see app/rag/retriever.py) because is_current=False.
    for v in document.versions:
        if v.id != version.id:
            v.is_current = False
    version.is_current = True
    document.current_version_id = version.id

    db.commit()
    db.refresh(version)
    return version
