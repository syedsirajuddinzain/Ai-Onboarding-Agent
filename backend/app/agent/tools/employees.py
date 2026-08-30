"""Tools: get_employee_profile, get_project_information."""
from sqlalchemy.orm import Session

from app.models.org import Employee, User


def get_employee_profile(db: Session, user: User) -> dict:
    emp: Employee | None = user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}
    return {
        "full_name": emp.full_name,
        "department": emp.department,
        "job_title": emp.job_title,
        "team": emp.team.name if emp.team else None,
        "project": emp.project.name if emp.project else None,
        "manager": emp.manager.full_name if emp.manager else None,
        "joining_date": str(emp.joining_date),
        "experience_level": emp.experience_level,
    }


def get_project_information(db: Session, user: User) -> dict:
    emp: Employee | None = user.employee
    if not emp or not emp.project:
        return {"error": "No project assigned."}
    p = emp.project
    return {"name": p.name, "description": p.description, "repository_name": p.repository_name}
