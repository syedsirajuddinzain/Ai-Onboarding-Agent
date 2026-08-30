"""User/account profile CRUD endpoints (distinct from auth credentials)."""
from fastapi import APIRouter

router = APIRouter(prefix="/users")


@router.get("/{user_id}")
def get_user_profile(user_id: str):
    ...


@router.put("/{user_id}")
def update_user_profile(user_id: str, data: dict):
    ...
