from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.auth.security import create_access_token, verify_password
from app.database import get_db
from app.models.org import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.audit import log_action

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    clean_email = (payload.email or "").strip().lower()
    try:
        user = db.scalar(select(User).where(User.email == clean_email))
    except Exception:
        db.rollback()
        # Handle race condition if user clicks Sign In immediately while background init_database_sync is creating tables
        from app.db_init import init_database_sync
        init_database_sync()
        user = db.scalar(select(User).where(User.email == clean_email))

    if user is None and db.scalar(select(User).limit(1)) is None:
        from app.db_init import init_database_sync
        init_database_sync()
        user = db.scalar(select(User).where(User.email == clean_email))

    if not user or not verify_password(payload.password, user.hashed_password):
        log_action(db, user=None, action="LOGIN_FAILED", resource=clean_email, success=False)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    token = create_access_token(subject=user.id, role=user.role.value)
    log_action(db, user=user, action="LOGIN_SUCCESS", success=True)

    return TokenResponse(
        access_token=token,
        role=user.role.value,
        user_id=user.id,
        full_name=user.employee.full_name if user.employee else None,
    )


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role.value,
        "full_name": user.employee.full_name if user.employee else None,
        "employee_id": user.employee.id if user.employee else None,
    }
