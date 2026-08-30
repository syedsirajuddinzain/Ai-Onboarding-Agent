import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, Integer, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import OnboardingTaskStatus


def _uuid():
    return str(uuid.uuid4())


class OnboardingTemplate(Base):
    """One template per role (e.g. "Backend Developer"). Employees are
    assigned the template matching their job_title at creation time, and
    their EmployeeOnboardingTask rows are generated from its tasks."""
    __tablename__ = "onboarding_templates"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    role_name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="")

    tasks: Mapped[list["OnboardingTask"]] = relationship(back_populates="template", order_by="OnboardingTask.order_index")


class OnboardingTask(Base):
    """A task definition within a template (not tied to a specific employee)."""
    __tablename__ = "onboarding_tasks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    template_id: Mapped[str] = mapped_column(ForeignKey("onboarding_templates.id"), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=15)
    related_document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)

    template: Mapped["OnboardingTemplate"] = relationship(back_populates="tasks")


class EmployeeOnboardingTask(Base):
    """A concrete task instance assigned to one employee, tracking real
    progress state. This — not the template — is what dashboards read."""
    __tablename__ = "employee_onboarding_tasks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    source_task_id: Mapped[str | None] = mapped_column(ForeignKey("onboarding_tasks.id"), nullable=True)

    order_index: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=15)
    related_document_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)

    status: Mapped[OnboardingTaskStatus] = mapped_column(SAEnum(OnboardingTaskStatus), default=OnboardingTaskStatus.PENDING)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    employee: Mapped["Employee"] = relationship()
    related_document: Mapped["Document"] = relationship()
