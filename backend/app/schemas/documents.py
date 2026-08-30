from datetime import datetime
from pydantic import BaseModel


class DocumentVersionOut(BaseModel):
    id: str
    version_number: int
    filename: str
    status: str
    is_current: bool
    chunk_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentOut(BaseModel):
    id: str
    title: str
    category: str
    owner: str | None = None
    allowed_roles: str
    created_at: datetime
    current_version: DocumentVersionOut | None = None
    version_count: int

    class Config:
        from_attributes = True


class DocumentDetailOut(DocumentOut):
    versions: list[DocumentVersionOut]
