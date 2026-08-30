from datetime import date
from pydantic import BaseModel


class EmployeeOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    department: str
    job_title: str
    experience_level: str
    team: str | None = None
    project: str | None = None
    manager: str | None = None
    joining_date: date
    is_active: bool

    class Config:
        from_attributes = True


class EmployeeCreate(BaseModel):
    email: str
    password: str
    full_name: str
    role: str = "EMPLOYEE"
    department: str = ""
    job_title: str = ""
    experience_level: str = "Junior"
    team_id: str | None = None
    project_id: str | None = None
    manager_id: str | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    department: str | None = None
    job_title: str | None = None
    experience_level: str | None = None
    team_id: str | None = None
    project_id: str | None = None
    manager_id: str | None = None
    role: str | None = None
    is_active: bool | None = None
