from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin, require_admin_or_manager
from app.auth.security import hash_password
from app.database import get_db
from app.models.enums import UserRole, OnboardingTaskStatus
from app.models.org import Employee, User
from app.models.onboarding import OnboardingTemplate, EmployeeOnboardingTask
from app.schemas.employees import EmployeeOut, EmployeeCreate, EmployeeUpdate
from app.services.audit import log_action
from app.services.onboarding import assign_onboarding_from_template

router = APIRouter(prefix="/api/employees", tags=["employees"])


def _to_out(emp: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=emp.id,
        full_name=emp.full_name,
        email=emp.user.email,
        role=emp.user.role.value,
        department=emp.department,
        job_title=emp.job_title,
        experience_level=emp.experience_level,
        team=emp.team.name if emp.team else None,
        project=emp.project.name if emp.project else None,
        manager=emp.manager.full_name if emp.manager else None,
        joining_date=emp.joining_date,
        is_active=emp.is_active,
    )


@router.get("", response_model=list[EmployeeOut])
def list_employees(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = select(Employee)
    if user.role == UserRole.MANAGER and user.employee:
        # Managers see their own team's onboarding/progress, not the full company.
        query = query.where(Employee.manager_id == user.employee.id)
    elif user.role == UserRole.EMPLOYEE:
        query = query.where(Employee.id == (user.employee.id if user.employee else "none"))
    employees = db.scalars(query.order_by(Employee.full_name)).all()
    return [_to_out(e) for e in employees]


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(employee_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if user.role == UserRole.EMPLOYEE and (not user.employee or user.employee.id != emp.id):
        raise HTTPException(status_code=403, detail="Not permitted to view this employee")
    if user.role == UserRole.MANAGER and (not user.employee or emp.manager_id != user.employee.id) and (not user.employee or user.employee.id != emp.id):
        raise HTTPException(status_code=403, detail="Not permitted to view this employee")
    return _to_out(emp)


@router.post("", response_model=EmployeeOut)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(status_code=400, detail="A user with this email already exists")

    try:
        role_enum = UserRole(payload.role)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid role '{payload.role}'")

    user = User(email=payload.email, hashed_password=hash_password(payload.password), role=role_enum)
    db.add(user)
    db.flush()

    employee = Employee(
        user_id=user.id,
        full_name=payload.full_name,
        department=payload.department,
        job_title=payload.job_title,
        experience_level=payload.experience_level,
        team_id=payload.team_id,
        project_id=payload.project_id,
        manager_id=payload.manager_id,
    )
    db.add(employee)
    db.flush()

    # Personalized onboarding (Section 19): assign tasks from the template
    # matching the employee's job title, if one exists.
    template = db.scalar(select(OnboardingTemplate).where(OnboardingTemplate.role_name == payload.job_title))
    if template:
        assign_onboarding_from_template(db, employee=employee, template=template)

    db.commit()
    db.refresh(employee)

    log_action(db, user=admin, action="CREATE_EMPLOYEE", resource=employee.full_name, success=True)
    return _to_out(employee)


@router.put("/{employee_id}", response_model=EmployeeOut)
def update_employee(employee_id: str, payload: EmployeeUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    data = payload.model_dump(exclude_unset=True)
    role = data.pop("role", None)
    for field, value in data.items():
        setattr(emp, field, value)
    if role:
        emp.user.role = UserRole(role)

    db.commit()
    db.refresh(emp)
    log_action(db, user=admin, action="UPDATE_EMPLOYEE", resource=emp.full_name, success=True)
    return _to_out(emp)


@router.delete("/{employee_id}")
def deactivate_employee(employee_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    emp = db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    emp.is_active = False
    emp.user.is_active = False
    db.commit()
    log_action(db, user=admin, action="DEACTIVATE_EMPLOYEE", resource=emp.full_name, success=True)
    return {"status": "deactivated"}
