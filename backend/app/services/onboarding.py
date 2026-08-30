"""
Turns a role-based OnboardingTemplate into concrete EmployeeOnboardingTask
rows for one employee (Section 19). This is what makes onboarding
personalized instead of one hardcoded checklist for everyone -- a
Frontend Developer and a Backend Developer are assigned from different
templates and therefore see different task lists.
"""
from sqlalchemy.orm import Session

from app.models.onboarding import OnboardingTemplate, EmployeeOnboardingTask
from app.models.org import Employee


def assign_onboarding_from_template(db: Session, *, employee: Employee, template: OnboardingTemplate) -> list[EmployeeOnboardingTask]:
    created = []
    for task in template.tasks:
        instance = EmployeeOnboardingTask(
            employee_id=employee.id,
            source_task_id=task.id,
            order_index=task.order_index,
            title=task.title,
            description=task.description,
            estimated_minutes=task.estimated_minutes,
            related_document_id=task.related_document_id,
        )
        db.add(instance)
        created.append(instance)
    db.flush()
    return created
