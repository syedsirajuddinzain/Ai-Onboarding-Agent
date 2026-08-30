from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models.enums import OnboardingTaskStatus, UserRole
from app.models.onboarding import EmployeeOnboardingTask
from app.models.org import Employee, User
from app.schemas.onboarding import OnboardingProgressOut, TaskOut
from app.services.audit import log_action

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


def _progress_for_employee(db: Session, employee: Employee) -> OnboardingProgressOut:
    tasks = list(
        db.scalars(
            select(EmployeeOnboardingTask)
            .where(EmployeeOnboardingTask.employee_id == employee.id)
            .order_by(EmployeeOnboardingTask.order_index)
        )
    )
    total = len(tasks)
    completed = sum(1 for t in tasks if t.status == OnboardingTaskStatus.COMPLETED)
    return OnboardingProgressOut(
        employee_id=employee.id,
        total_tasks=total,
        completed_tasks=completed,
        percent_complete=round((completed / total) * 100, 1) if total else 0.0,
        tasks=[TaskOut.model_validate(t) for t in tasks],
    )


@router.get("/progress", response_model=OnboardingProgressOut)
def my_progress(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=404, detail="No employee profile linked to this account")
    return _progress_for_employee(db, user.employee)


@router.get("/progress/{employee_id}", response_model=OnboardingProgressOut)
def employee_progress(employee_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    is_self = user.employee and user.employee.id == emp.id
    is_manager_of = user.role == UserRole.MANAGER and user.employee and emp.manager_id == user.employee.id
    is_privileged = user.role in (UserRole.ADMIN, UserRole.HR)
    if not (is_self or is_manager_of or is_privileged):
        raise HTTPException(status_code=403, detail="Not permitted to view this employee's onboarding")
    return _progress_for_employee(db, emp)


@router.put("/tasks/{task_id}")
def update_task_status(task_id: str, status_value: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = db.get(EmployeeOnboardingTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if not user.employee or task.employee_id != user.employee.id:
        raise HTTPException(status_code=403, detail="You can only update your own onboarding tasks")

    try:
        new_status = OnboardingTaskStatus(status_value)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status_value}'")

    task.status = new_status
    task.completed_at = datetime.utcnow() if new_status == OnboardingTaskStatus.COMPLETED else None
    db.commit()

    log_action(db, user=user, action="UPDATE_ONBOARDING_TASK", resource=task.title, success=True)
    return TaskOut.model_validate(task)
