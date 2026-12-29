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
def health_ai(db: Session = Depends(get_db)):
    from app.brain.ladder import get_ladder_status
    from app.rag.embeddings import embedding_backend_name

    ladder = get_ladder_status(db)
    ready_rungs = [r for r in ladder["rungs"] if r["status"] == "ready"]
    return {
        "llm_provider": ladder["primary_provider"],
        "llm_connected": bool(ready_rungs),
        "ready_rungs": [f"{r['provider']}:{r['model']}" for r in ready_rungs[:5]],
        "configured_providers": [k for k, v in ladder["providers"].items() if v.get("configured")],
        "embedding_backend": embedding_backend_name(),
        "github_configured": github_configured(),
    }
