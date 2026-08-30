from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import require_admin
from app.database import get_db
from app.models.audit import AuditLog
from app.models.org import User

router = APIRouter(prefix="/api/audit-logs", tags=["audit-logs"])


@router.get("")
def list_audit_logs(limit: int = 200, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 1000))).all()
    return [
        {
            "id": l.id, "user_email": l.user_email, "action": l.action, "resource": l.resource,
            "success": l.success, "detail": l.detail, "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
