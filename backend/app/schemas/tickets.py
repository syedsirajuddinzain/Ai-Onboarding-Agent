from datetime import datetime
from pydantic import BaseModel


class TicketCreate(BaseModel):
    category: str
    subject: str
    description: str = ""


class TicketOut(BaseModel):
    id: str
    code: str
    employee_id: str
    employee_name: str | None = None
    category: str
    subject: str
    description: str
    status: str
    created_via_agent: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TicketUpdate(BaseModel):
    status: str
