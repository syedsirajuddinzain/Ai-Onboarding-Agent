from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.agent import run_agent, serialize_tool_calls
from app.auth.deps import get_current_user
from app.database import get_db
from app.models.conversations import Conversation, Message, MessageSource, Feedback
from app.models.enums import FeedbackRating, FeedbackReason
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


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.conversation_id:
        conversation = db.get(Conversation, payload.conversation_id)
        if not conversation or conversation.user_id != user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(user_id=user.id, title=payload.message[:60])
        db.add(conversation)
        db.flush()

    user_msg = Message(conversation_id=conversation.id, role="user", content=payload.message)
    db.add(user_msg)
    db.flush()

    result = run_agent(db, user=user, message_text=payload.message, conversation=conversation)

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

    sources_out = []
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
        sources_out.append(SourceOut(document_id=s.document_id, title=s.document_title, snippet=s.content[:400], similarity=s.similarity))

    db.commit()

    log_action(db, user=user, action="ASK_QUESTION", resource=payload.message[:100], success=True)

    return ChatResponse(
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        answer=result.text,
        category=result.category.value,
        confidence=result.confidence,
        sources=sources_out,
        tool_calls=result.tool_calls,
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

    feedback = Feedback(
        message_id=message_id,
        rating=FeedbackRating(payload.rating),
        reason=FeedbackReason(payload.reason) if payload.reason else None,
    )
    db.add(feedback)
    db.commit()
    return {"status": "recorded"}
