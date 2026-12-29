"""Agent orchestration entrypoint — powered by the Ultron Autonomous Brain."""
import json

from sqlalchemy.orm import Session

from app.brain.engine import AgentResult, classify_intent, run_ultron_brain
from app.models.conversations import Conversation
from app.models.org import User


def run_agent(
    db: Session,
    *,
    user: User,
    message_text: str,
    conversation: Conversation | None = None,
) -> AgentResult:
    return run_ultron_brain(db, user=user, message_text=message_text, conversation=conversation)


def serialize_tool_calls(tool_calls: list[dict]) -> str:
    try:
        return json.dumps(tool_calls, default=str)
    except TypeError:
        return "[]"
