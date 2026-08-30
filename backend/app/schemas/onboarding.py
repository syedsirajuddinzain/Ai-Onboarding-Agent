from datetime import datetime
from pydantic import BaseModel


class TaskOut(BaseModel):
    id: str
    title: str
    description: str
    estimated_minutes: int
    status: str
    completed_at: datetime | None = None
    related_document_id: str | None = None

    class Config:
        from_attributes = True


class OnboardingProgressOut(BaseModel):
    employee_id: str
    total_tasks: int
    completed_tasks: int
    percent_complete: float
    tasks: list[TaskOut]
