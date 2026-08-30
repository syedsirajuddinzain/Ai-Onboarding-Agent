"""
Permission-aware retrieval (Section 11 / 26 of the spec).

Flow enforced here: role -> allowed documents -> vector search over only
*current* document versions -> ranked chunks. Unauthorized documents are
excluded from the SQL query itself (not filtered after the fact), so
there is no path for a chunk from a document the user can't see to reach
the LLM as context.
"""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.documents import Document, DocumentVersion, DocumentChunk
from app.models.org import User
from app.rag.embeddings import get_embedding_provider

settings = get_settings()


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    document_title: str
    version_id: str
    version_number: int
    content: str
    similarity: float


def _visible_document_ids(db: Session, user: User) -> list[str]:
    """A document is visible if allowed_roles is empty (public to all
    authenticated staff) or contains the user's role."""
    doc_ids = []
    for doc in db.scalars(select(Document)):
        allowed = [r.strip() for r in doc.allowed_roles.split(",") if r.strip()]
        if not allowed or user.role.value in allowed:
            doc_ids.append(doc.id)
    return doc_ids


def retrieve(db: Session, *, query: str, user: User, top_k: int | None = None) -> list[RetrievedChunk]:
    top_k = top_k or settings.RETRIEVAL_TOP_K

    visible_doc_ids = _visible_document_ids(db, user)
    if not visible_doc_ids:
        return []

    embedder = get_embedding_provider()
    query_vector = embedder.embed_one(query)

    # Cosine distance via pgvector's <=> operator, restricted to chunks
    # belonging to the *current* version of a *visible* document.
    stmt = (
        select(
            DocumentChunk,
            DocumentVersion,
            Document,
            DocumentChunk.embedding.cosine_distance(query_vector).label("distance"),
        )
        .join(DocumentVersion, DocumentChunk.version_id == DocumentVersion.id)
        .join(Document, DocumentVersion.document_id == Document.id)
        .where(DocumentVersion.is_current.is_(True))
        .where(Document.id.in_(visible_doc_ids))
        .order_by("distance")
        .limit(top_k)
    )

    results: list[RetrievedChunk] = []
    for chunk, version, document, distance in db.execute(stmt).all():
        similarity = 1.0 - float(distance)  # cosine distance -> similarity
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                document_title=document.title,
                version_id=version.id,
                version_number=version.version_number,
                content=chunk.content,
                similarity=similarity,
            )
        )
    return results


def overall_confidence(chunks: list[RetrievedChunk]) -> float:
    """Simple, explainable confidence signal: best-match similarity,
    clamped to [0, 1]. Used to decide whether to answer or say
    "I don't know" (Section 13), and logged for Knowledge Gap detection
    (Section 30)."""
    if not chunks:
        return 0.0
    return max(0.0, min(1.0, chunks[0].similarity))
