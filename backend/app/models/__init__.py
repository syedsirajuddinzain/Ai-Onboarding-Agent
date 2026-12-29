"""Import every model module so Base.metadata is fully populated for
Alembic autogenerate and for Base.metadata.create_all() in tests."""
from app.models.org import Team, Project, User, Employee  # noqa
from app.models.documents import Document, DocumentVersion, DocumentChunk  # noqa
from app.models.conversations import Conversation, Message, MessageSource, Feedback  # noqa
from app.models.onboarding import OnboardingTemplate, OnboardingTask, EmployeeOnboardingTask  # noqa
from app.models.tickets import Ticket, AccessRequest  # noqa
from app.models.messaging import Channel, ChannelMessage  # noqa
from app.models.audit import AuditLog  # noqa
from app.models.knowledge import DocumentConflict, KnowledgeGap  # noqa
from app.models.hrms import (  # noqa
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    AttendanceRecord,
    SalaryStructure,
    Payslip,
    CompanyAsset,
    PerformanceReview,
)
from app.models.brain import BrainConfig, AgentMemory  # noqa
