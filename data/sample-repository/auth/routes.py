"""Authentication routes: login, refresh, logout."""
from fastapi import APIRouter

router = APIRouter(prefix="/auth")


@router.post("/login")
def login(email: str, password: str):
    """Issues an access + refresh token pair on successful login."""
    ...


@router.post("/refresh")
def refresh(refresh_token: str):
    """Issues a new access token from a valid refresh token."""
    ...


@router.post("/logout")
def logout(refresh_token: str):
    """Revokes a refresh token by adding it to the Redis blocklist."""
    ...
