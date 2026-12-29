from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class SourceOut(BaseModel):
    document_id: str | None = None
    title: str
    snippet: str
    similarity: float


class ChatResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    conversation_id: str
    message_id: str
    answer: str
    category: str
    confidence: float
    sources: list[SourceOut]
    tool_calls: list[dict] = []
    engine_mode: str = "ultron-llm"
    model_used: str = ""


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    category: str | None = None
    confidence: float | None = None
    created_at: datetime
    sources: list[SourceOut] = []

    class Config:
        from_attributes = True


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut]


class FeedbackRequest(BaseModel):
    rating: str  # UP | DOWN
    reason: str | None = None
