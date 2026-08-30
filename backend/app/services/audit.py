from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.org import User


def log_action(db: Session, *, user: User | None, action: str, resource: str = "", success: bool = True, detail: str = ""):
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "",
        action=action,
        resource=resource,
        success=success,
        detail=detail,
    )
    db.add(entry)
    db.commit()
    return entry
