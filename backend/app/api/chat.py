import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.agent import run_agent, serialize_tool_calls
from app.auth.deps import get_current_user
from app.database import SessionLocal, get_db
from app.models.conversations import Conversation, Message, MessageSource, Feedback
from app.models.enums import FeedbackRating, FeedbackReason, QuestionCategory
from app.models.org import User
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    SourceOut,
    ConversationOut,
    ConversationDetailOut,
    MessageOut,
    FeedbackRequest,
)
from app.services.audit import log_action

router = APIRouter(prefix="/api", tags=["chat"])
logger = logging.getLogger("app.api.chat")


def _get_or_create_conversation(db: Session, *, user: User, payload: ChatRequest) -> Conversation:
    if payload.conversation_id:
        c = db.get(Conversation, payload.conversation_id)
        if c and c.user_id == user.id:
            return c
    conv = Conversation(user_id=user.id, title=(payload.message or "New conversation")[:60])
    db.add(conv)
    db.flush()
    return conv


def _persist_assistant_turn(
    db: Session,
    *,
    conversation: Conversation,
    result,
) -> tuple[Message, list[dict]]:
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=result.text,
        category=result.category,
        confidence=result.confidence,
        tool_calls=serialize_tool_calls(result.tool_calls),
    )
    db.add(assistant_msg)
    db.flush()

    sources_out: list[dict] = []
    for s in result.sources:
        ms = MessageSource(
            message_id=assistant_msg.id,
            document_id=s.document_id,
            document_version_id=s.version_id,
            chunk_id=s.chunk_id,
            title=s.document_title,
            snippet=s.content[:400],
            similarity=s.similarity,
        )
        db.add(ms)
        sources_out.append({
            "document_id": s.document_id,
            "title": s.document_title,
            "snippet": s.content[:400],
            "similarity": s.similarity,
        })
    db.commit()
    return assistant_msg, sources_out


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    conversation = _get_or_create_conversation(db, user=user, payload=payload)

    user_msg = Message(conversation_id=conversation.id, role="user", content=payload.message)
    db.add(user_msg)
    db.flush()

    try:
        result = run_agent(db, user=user, message_text=payload.message, conversation=conversation)
    except Exception as exc:
        logger.exception("Error running agent in /chat: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass
        conversation = _get_or_create_conversation(db, user=user, payload=payload)
        db.add(Message(conversation_id=conversation.id, role="user", content=payload.message))
        db.flush()
        from app.brain.engine import AgentResult
        result = AgentResult(
            text="I encountered a temporary issue while processing your request. Please try again.",
            category=QuestionCategory.OTHER,
            confidence=0.0,
            tool_calls=[{"tool": "error_handler", "kind": "error", "args": {}, "result": str(exc)}],
            engine_mode="error-recovery",
            model_used="fallback",
        )

    assistant_msg, sources_dicts = _persist_assistant_turn(db, conversation=conversation, result=result)
    log_action(db, user=user, action="ASK_QUESTION", resource=payload.message[:100], success=True)

    return ChatResponse(
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        answer=result.text,
        category=result.category.value,
        confidence=result.confidence,
        sources=[SourceOut(**s) for s in sources_dicts],
        tool_calls=result.tool_calls,
        engine_mode=getattr(result, "engine_mode", "ultron-llm"),
        model_used=getattr(result, "model_used", ""),
    )


@router.post("/chat/stream")
def chat_stream(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Server-Sent Events (SSE) streaming chat endpoint.

    Commits the user message immediately and opens the SSE stream without blocking
    on slow external LLM network round trips so proxies never time out idle.
    """
    conversation = _get_or_create_conversation(db, user=user, payload=payload)
    user_msg = Message(conversation_id=conversation.id, role="user", content=payload.message)
    db.add(user_msg)
    db.commit()

    conv_id = str(conversation.id)
    user_id = str(user.id)
    message_text = payload.message

    def event_generator():
        yield f"event: status\ndata: {json.dumps({'status': 'Ultron Brain thinking...'})}\n\n".encode("utf-8")
        stream_db = SessionLocal()
        try:
            s_user = stream_db.get(User, user_id)
            s_conv = stream_db.get(Conversation, conv_id)
            if not s_user:
                raise RuntimeError("Authenticated user missing during stream")

            result = run_agent(stream_db, user=s_user, message_text=message_text, conversation=s_conv)
            assistant_msg, sources_out = _persist_assistant_turn(stream_db, conversation=s_conv, result=result)
            log_action(stream_db, user=s_user, action="ASK_QUESTION_STREAM", resource=message_text[:100], success=True)

            tool_calls_list = list(result.tool_calls)
            yield f"event: tools\ndata: {json.dumps({'tool_calls': tool_calls_list})}\n\n".encode("utf-8")

            words = result.text.split(" ")
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                yield f"event: token\ndata: {json.dumps({'token': chunk})}\n\n".encode("utf-8")

            final_payload = {
                "conversation_id": conv_id,
                "message_id": str(assistant_msg.id),
                "category": result.category.value,
                "confidence": result.confidence,
                "sources": sources_out,
                "engine_mode": getattr(result, "engine_mode", "ultron-llm"),
                "model_used": getattr(result, "model_used", ""),
            }
            yield f"event: done\ndata: {json.dumps(final_payload)}\n\n".encode("utf-8")
        except Exception as exc:
            logger.exception("Error inside chat_stream generator: %s", exc)
            err_text = "I ran into an unexpected processing issue. Please try sending your message again."
            yield f"event: token\ndata: {json.dumps({'token': err_text})}\n\n".encode("utf-8")
            yield f"event: done\ndata: {json.dumps({'conversation_id': conv_id, 'message_id': '', 'category': 'OTHER', 'confidence': 0.0, 'sources': [], 'engine_mode': 'error-recovery', 'model_used': ''})}\n\n".encode("utf-8")
        finally:
            stream_db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    convs = db.scalars(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at.desc())
    ).all()
    return convs


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(conversation_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages_out = []
    for m in conv.messages:
        messages_out.append(
            MessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                category=m.category.value if m.category else None,
                confidence=m.confidence,
                created_at=m.created_at,
                sources=[
                    SourceOut(document_id=s.document_id, title=s.title, snippet=s.snippet, similarity=s.similarity)
                    for s in m.sources
                ],
            )
        )
    return ConversationDetailOut(id=conv.id, title=conv.title, created_at=conv.created_at, messages=messages_out)


@router.post("/messages/{message_id}/feedback")
def submit_feedback(message_id: str, payload: FeedbackRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    msg = db.get(Message, message_id)
    if not msg or msg.conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Message not found")

    existing = db.query(Feedback).filter(Feedback.message_id == message_id).first()
    if existing:
        db.delete(existing)
        db.flush()

    try:
        rating_enum = FeedbackRating(payload.rating)
    except ValueError:
        raise HTTPException(status_code=400, detail="rating must be UP or DOWN")

    reason_enum = None
    if payload.reason:
        try:
            reason_enum = FeedbackReason(payload.reason)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid feedback reason '{payload.reason}'")

    fb = Feedback(message_id=msg.id, rating=rating_enum, reason=reason_enum)
    db.add(fb)
    db.commit()
    return {"status": "recorded", "rating": rating_enum.value}
