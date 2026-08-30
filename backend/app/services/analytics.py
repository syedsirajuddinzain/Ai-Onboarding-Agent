from collections import Counter

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.conversations import Message, MessageSource, Feedback
from app.models.documents import Document
from app.models.onboarding import EmployeeOnboardingTask
from app.models.enums import OnboardingTaskStatus, FeedbackRating
from app.models.org import Employee
from app.models.tickets import Ticket

settings = get_settings()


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
    human_escalations = total_tickets  # a ticket = a request the AI routed to a human process

    # Questions by category (Section 35)
    category_counts = Counter(m.category.value for m in assistant_messages if m.category)

    # Most common questions -- approximate by grouping the first ~6 words
    # of each user question (a simple, dependency-free proxy for topic
    # clustering that still reflects real conversation data).
    user_questions = list(db.scalars(select(Message).where(Message.role == "user")))
    topic_counter = Counter(" ".join(m.content.split()[:6]).lower() for m in user_questions)
    most_common_questions = [{"question": q, "count": c} for q, c in topic_counter.most_common(8)]

    # Document usage -- how often each document was cited.
    source_rows = db.scalars(select(MessageSource))
    doc_usage_counter = Counter()
    for s in source_rows:
        if s.title:
            doc_usage_counter[s.title] += 1
    document_usage = [{"document": d, "citations": c} for d, c in doc_usage_counter.most_common(10)]

    # Feedback distribution (Section 31)
    feedback_rows = list(db.scalars(select(Feedback)))
    feedback_distribution = {
        "up": sum(1 for f in feedback_rows if f.rating == FeedbackRating.UP),
        "down": sum(1 for f in feedback_rows if f.rating == FeedbackRating.DOWN),
    }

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
    }
