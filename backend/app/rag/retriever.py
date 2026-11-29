"""
Permission-aware Hybrid Retrieval (Dense Vector + Sparse Full-Text Search + RRF).

Enforces:
1. Role-Based Access Control (RBAC): filtered directly in the SQL WHERE clause.
2. Only current document versions (is_current=True) are retrieved.
3. Hybrid Search: Combines pgvector cosine similarity (semantic) with
   PostgreSQL full-text search (BM25 lexical matching via tsvector/tsquery).
4. Reciprocal Rank Fusion (RRF): Merges dense and sparse ranks with k=60
   to excel at both conceptual queries and exact policy code lookups.
"""
from dataclasses import dataclass
from sqlalchemy import select, func, or_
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

    # 1. DENSE RETRIEVAL: pgvector cosine distance
    dense_stmt = (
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
        .limit(top_k * 2)
    )
    dense_rows = db.execute(dense_stmt).all()

    # 2. SPARSE RETRIEVAL: PostgreSQL Full-Text Search (Lexical Matching)
    clean_query = query.strip()
    sparse_rows = []
    if clean_query:
        try:
            sparse_stmt = (
                select(
                    DocumentChunk,
                    DocumentVersion,
                    Document,
                    func.ts_rank_cd(
                        func.to_tsvector("english", DocumentChunk.content),
                        func.plainto_tsquery("english", clean_query),
                    ).label("rank_score"),
                )
                .join(DocumentVersion, DocumentChunk.version_id == DocumentVersion.id)
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(DocumentVersion.is_current.is_(True))
                .where(Document.id.in_(visible_doc_ids))
                .where(
                    func.to_tsvector("english", DocumentChunk.content).op("@@")(
                        func.plainto_tsquery("english", clean_query)
                    )
                )
                .order_by(func.ts_rank_cd(
                    func.to_tsvector("english", DocumentChunk.content),
                    func.plainto_tsquery("english", clean_query),
                ).desc())
                .limit(top_k * 2)
            )
            sparse_rows = db.execute(sparse_stmt).all()
        except Exception:
            # Fall back to dense semantic results if tsquery has unparseable terms
            sparse_rows = []

    # 3. RECIPROCAL RANK FUSION (RRF) with constant k = 60
    # score = 1/(60 + dense_rank) + 1/(60 + sparse_rank)
    K = 60.0
    fused_scores: dict[str, dict] = {}

    for rank, (chunk, version, document, distance) in enumerate(dense_rows):
        cid = chunk.id
        cos_sim = max(0.0, 1.0 - float(distance))
        fused_scores[cid] = {
            "chunk": chunk,
            "version": version,
            "document": document,
            "rrf_score": 1.0 / (K + rank + 1),
            "similarity": cos_sim,
        }

    for rank, (chunk, version, document, rank_score) in enumerate(sparse_rows):
        cid = chunk.id
        sparse_rrf = 1.0 / (K + rank + 1)
        if cid in fused_scores:
            fused_scores[cid]["rrf_score"] += sparse_rrf
            # Boost similarity slightly if matched both dense + lexical
            fused_scores[cid]["similarity"] = min(1.0, fused_scores[cid]["similarity"] + 0.15)
        else:
            fused_scores[cid] = {
                "chunk": chunk,
                "version": version,
                "document": document,
                "rrf_score": sparse_rrf,
                "similarity": min(0.9, 0.4 + float(rank_score) * 0.5),
            }

    # Title keyword alignment boost
    query_words = [w.lower() for w in clean_query.split() if len(w) > 3]
    for item in fused_scores.values():
        doc_title_lower = item["document"].title.lower()
        if any(w in doc_title_lower for w in query_words):
            item["rrf_score"] += 0.05
            item["similarity"] = min(1.0, item["similarity"] + 0.1)

    # Sort by fused RRF score descending
    sorted_items = sorted(fused_scores.values(), key=lambda x: x["rrf_score"], reverse=True)[:top_k]

    results: list[RetrievedChunk] = []
    for item in sorted_items:
        chunk = item["chunk"]
        version = item["version"]
        document = item["document"]
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                document_title=document.title,
                version_id=version.id,
                version_number=version.version_number,
                content=chunk.content,
                similarity=item["similarity"],
            )
        )

    return results


def overall_confidence(chunks: list[RetrievedChunk]) -> float:
    """Confidence score derived from best-match similarity clamped to [0, 1]."""
    if not chunks:
        return 0.0
    return max(0.0, min(1.0, chunks[0].similarity))
