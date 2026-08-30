"""Payment intent creation and status endpoints."""
from fastapi import APIRouter

router = APIRouter(prefix="/payments")


@router.post("/intents")
def create_payment_intent(amount_cents: int, currency: str):
    ...


@router.get("/intents/{intent_id}")
def get_payment_intent(intent_id: str):
    ...
