from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.llm.factory import get_llm_provider
from app.agent.tools.github import github_configured

router = APIRouter(prefix="/api/health", tags=["health"])
settings = get_settings()


@router.get("")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok}


@router.get("/ai")
def health_ai():
    llm = get_llm_provider()
    llm_ok = llm.health_check()

    from app.rag.embeddings import get_embedding_provider, SentenceTransformerEmbedder

    embedder = get_embedding_provider()
    embedding_backend = "sentence-transformers" if isinstance(embedder, SentenceTransformerEmbedder) else "deterministic-fallback"

    return {
        "llm_provider": settings.LLM_PROVIDER,
        "llm_connected": llm_ok,
        "ollama_base_url": settings.OLLAMA_BASE_URL if settings.LLM_PROVIDER == "ollama" else None,
        "ollama_model": settings.OLLAMA_MODEL if settings.LLM_PROVIDER == "ollama" else None,
        "embedding_backend": embedding_backend,
        "github_configured": github_configured(),
    }
