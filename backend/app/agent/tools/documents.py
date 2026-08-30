"""Tool: search_documents -- wraps the permission-aware RAG retriever."""
from sqlalchemy.orm import Session

from app.models.org import User
from app.rag.retriever import retrieve, overall_confidence


def search_documents(db: Session, user: User, query: str) -> dict:
    chunks = retrieve(db, query=query, user=user)
    return {
        "confidence": overall_confidence(chunks),
        "results": [
            {
                "document_title": c.document_title,
                "document_id": c.document_id,
                "snippet": c.content[:400],
                "similarity": round(c.similarity, 3),
            }
            for c in chunks
        ],
    }
