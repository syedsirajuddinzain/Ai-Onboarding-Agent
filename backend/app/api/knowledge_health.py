from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import require_admin_or_hr
from app.database import get_db
from app.models.org import User
from app.services.knowledge_health import knowledge_health_summary

router = APIRouter(prefix="/api/knowledge-health", tags=["knowledge-health"])


@router.get("")
def get_knowledge_health(db: Session = Depends(get_db), user: User = Depends(require_admin_or_hr)):
    return knowledge_health_summary(db)
