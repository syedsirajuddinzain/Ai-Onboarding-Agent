import re
from collections import Counter

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.conversations import Message, MessageSource, Feedback
from app.models.documents import Document
from app.models.onboarding import EmployeeOnboardingTask
from app.models.enums import OnboardingTaskStatus, FeedbackRating, LeaveRequestStatus, AssetStatus
from app.models.org import Employee
from app.models.tickets import Ticket
from app.models.hrms import (
    LeaveRequest,
    AttendanceRecord,
    CompanyAsset,
    PerformanceReview,
)

settings = get_settings()


def _extract_semantic_topic(query: str) -> str:
    """Normalizes employee queries into core semantic intent phrases."""
    q = query.lower().strip()
    if any(k in q for k in ["casual leave", "cl", "vacation"]):
        return "Casual Leave Policy & Balances"
    if any(k in q for k in ["sick leave", "medical", "sl"]):
        return "Sick Leave & Medical Claims"
    if any(k in q for k in ["earned leave", "annual leave", "pto"]):
        return "Annual Earned Leave Accrual"
    if any(k in q for k in ["vpn", "wireguard", "openvpn"]):
        return "VPN Setup & Access Credentials"
    if any(k in q for k in ["laptop", "macbook", "hardware", "screen", "monitor"]):
        return "Hardware & Laptop Provisioning"
    if any(k in q for k in ["salary", "payslip", "compensation", "tax", "pf", "allowance"]):
        return "Compensation, Taxes & Payslips"
    if any(k in q for k in ["clock in", "attendance", "check in", "wfh", "remote"]):
        return "Attendance & Work From Home Guidelines"
    if any(k in q for k in ["github", "pr", "pull request", "git", "repo"]):
        return "GitHub Access & Code Review Process"
    if any(k in q for k in ["deploy", "ci/cd", "staging", "release"]):
        return "CI/CD & Production Deployment"
    if any(k in q for k in ["onboard", "task", "roadmap", "checklist"]):
        return "Onboarding Tasks & Milestones"
    # Fallback to normalized first 4 core words
    clean = re.sub(r"[^\w\s]", "", q)
    words = [w for w in clean.split() if w not in {"what", "is", "the", "how", "do", "i", "can", "my", "a", "an", "for"}]
    return " ".join(words[:4]).title() if words else "General Company Operations"


def compute_dashboard_metrics(db: Session) -> dict:
    total_employees = db.scalar(select(func.count()).select_from(Employee)) or 0
    active_employees = db.scalar(select(func.count()).select_from(Employee).where(Employee.is_active.is_(True))) or 0
    total_documents = db.scalar(select(func.count()).select_from(Document)) or 0
    total_questions = db.scalar(select(func.count()).select_from(Message).where(Message.role == "user")) or 0
    total_tickets = db.scalar(select(func.count()).select_from(Ticket)) or 0

    onboarding_tasks = list(db.scalars(select(EmployeeOnboardingTask)))
    onboarding_completion = 0.0
    if onboarding_tasks:
        completed = sum(1 for t in onboarding_tasks if t.status == OnboardingTaskStatus.COMPLETED)
        onboarding_completion = round((completed / len(onboarding_tasks)) * 100, 1)

    assistant_messages = list(db.scalars(select(Message).where(Message.role == "assistant")))
    confident = [m for m in assistant_messages if (m.confidence or 0) >= settings.RETRIEVAL_MIN_SIMILARITY]
    ai_resolution_rate = round((len(confident) / len(assistant_messages)) * 100, 1) if assistant_messages else 0.0
    human_escalations = total_tickets

    # Questions by category
    category_counts = Counter(m.category.value for m in assistant_messages if m.category)

    # Clean Semantic Topic Clustering
    user_questions = list(db.scalars(select(Message).where(Message.role == "user")))
    topic_counter = Counter(_extract_semantic_topic(m.content) for m in user_questions)
    most_common_questions = [{"question": q, "count": c} for q, c in topic_counter.most_common(8)]

    # Document usage
    source_rows = db.scalars(select(MessageSource))
    doc_usage_counter = Counter()
    for s in source_rows:
        if s.title:
            doc_usage_counter[s.title] += 1
    document_usage = [{"document": d, "citations": c} for d, c in doc_usage_counter.most_common(10)]

    # Feedback distribution
    feedback_rows = list(db.scalars(select(Feedback)))
    feedback_distribution = {
        "up": sum(1 for f in feedback_rows if f.rating == FeedbackRating.UP),
        "down": sum(1 for f in feedback_rows if f.rating == FeedbackRating.DOWN),
    }

    # Live HR Operational Metrics
    pending_leaves = db.scalar(select(func.count()).select_from(LeaveRequest).where(LeaveRequest.status == LeaveRequestStatus.PENDING)) or 0
    approved_leaves = db.scalar(select(func.count()).select_from(LeaveRequest).where(LeaveRequest.status == LeaveRequestStatus.APPROVED)) or 0
    
    total_assets = db.scalar(select(func.count()).select_from(CompanyAsset)) or 0
    assigned_assets = db.scalar(select(func.count()).select_from(CompanyAsset).where(CompanyAsset.status == AssetStatus.ASSIGNED)) or 0
    asset_assignment_rate = round((assigned_assets / total_assets) * 100, 1) if total_assets else 0.0

    avg_rating = db.scalar(select(func.avg(PerformanceReview.rating))) or 4.5
    avg_performance_rating = round(float(avg_rating), 2)

    # Attendance work modes
    att_records = list(db.scalars(select(AttendanceRecord).limit(100)))
    mode_counts = Counter(r.work_mode.value for r in att_records if r.work_mode)

    unresolved_questions = [
        {"answer_preview": m.content[:150], "confidence": m.confidence}
        for m in assistant_messages
        if (m.confidence or 0) < settings.RETRIEVAL_MIN_SIMILARITY
    ][:10]

    return {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "total_documents": total_documents,
        "total_questions": total_questions,
        "total_tickets": total_tickets,
        "onboarding_completion_percent": onboarding_completion,
        "ai_resolution_rate_percent": ai_resolution_rate,
        "human_escalations": human_escalations,
        "questions_by_category": [{"category": k, "count": v} for k, v in category_counts.items()],
        "most_common_questions": most_common_questions,
        "document_usage": document_usage,
        "feedback_distribution": feedback_distribution,
        "unresolved_questions": unresolved_questions,
        # HRMS live telemetry
        "hrms_metrics": {
            "pending_leaves": pending_leaves,
            "approved_leaves": approved_leaves,
            "asset_assignment_rate": asset_assignment_rate,
            "avg_performance_rating": avg_performance_rating,
            "work_mode_distribution": [{"mode": k, "count": v} for k, v in mode_counts.items()],
        },
    }
