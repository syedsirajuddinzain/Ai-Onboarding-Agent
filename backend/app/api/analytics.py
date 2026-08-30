from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import require_admin_or_hr
from app.database import get_db
from app.models.org import User
from app.services.analytics import compute_dashboard_metrics

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("")
def get_analytics(db: Session = Depends(get_db), user: User = Depends(require_admin_or_hr)):
    return compute_dashboard_metrics(db)
