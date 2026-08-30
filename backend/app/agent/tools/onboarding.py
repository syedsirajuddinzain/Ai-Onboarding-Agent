"""Tool: get_onboarding_progress -- real DB-driven progress, no hardcoding."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.onboarding import EmployeeOnboardingTask
from app.models.enums import OnboardingTaskStatus
from app.models.org import User


def get_onboarding_progress(db: Session, user: User) -> dict:
    emp = user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    tasks = list(
        db.scalars(
            select(EmployeeOnboardingTask)
            .where(EmployeeOnboardingTask.employee_id == emp.id)
            .order_by(EmployeeOnboardingTask.order_index)
        )
    )
    total = len(tasks)
    completed = sum(1 for t in tasks if t.status == OnboardingTaskStatus.COMPLETED)
    next_task = next((t for t in tasks if t.status != OnboardingTaskStatus.COMPLETED), None)

    return {
        "total_tasks": total,
        "completed_tasks": completed,
        "percent_complete": round((completed / total) * 100, 1) if total else 0.0,
        "next_task": {"title": next_task.title, "estimated_minutes": next_task.estimated_minutes} if next_task else None,
        "remaining_tasks": [
            {"title": t.title, "estimated_minutes": t.estimated_minutes}
            for t in tasks
            if t.status != OnboardingTaskStatus.COMPLETED
        ],
    }
