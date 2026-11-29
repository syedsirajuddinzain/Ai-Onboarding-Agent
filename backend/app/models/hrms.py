import uuid
from datetime import datetime, date

from sqlalchemy import String, Boolean, DateTime, Date, ForeignKey, Enum as SAEnum, Integer, Float, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import (
    LeaveRequestStatus,
    AttendanceStatus,
    WorkMode,
    PayslipStatus,
    AssetCategory,
    AssetStatus,
    ReviewStatus,
)


def _uuid():
    return str(uuid.uuid4())


class LeaveType(Base):
    __tablename__ = "leave_types"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)  # Casual Leave, Sick Leave, etc.
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)   # CL, SL, EL, PL
    default_days: Mapped[int] = mapped_column(Integer, default=12)
    description: Mapped[str] = mapped_column(String(300), default="")


class LeaveBalance(Base):
    __tablename__ = "leave_balances"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    leave_type_id: Mapped[str] = mapped_column(ForeignKey("leave_types.id"), nullable=False)
    year: Mapped[int] = mapped_column(Integer, default=2026)
    allocated_days: Mapped[float] = mapped_column(Float, default=12.0)
    used_days: Mapped[float] = mapped_column(Float, default=0.0)
    pending_days: Mapped[float] = mapped_column(Float, default=0.0)

    employee: Mapped["Employee"] = relationship()
    leave_type: Mapped["LeaveType"] = relationship()


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    leave_type_id: Mapped[str] = mapped_column(ForeignKey("leave_types.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_count: Mapped[float] = mapped_column(Float, default=1.0)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[LeaveRequestStatus] = mapped_column(SAEnum(LeaveRequestStatus), default=LeaveRequestStatus.PENDING)

    approver_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    manager_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    approver: Mapped["Employee"] = relationship(foreign_keys=[approver_id])
    leave_type: Mapped["LeaveType"] = relationship()


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    check_out: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    work_mode: Mapped[WorkMode] = mapped_column(SAEnum(WorkMode), default=WorkMode.OFFICE)
    status: Mapped[AttendanceStatus] = mapped_column(SAEnum(AttendanceStatus), default=AttendanceStatus.PRESENT)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)

    employee: Mapped["Employee"] = relationship()


class SalaryStructure(Base):
    __tablename__ = "salary_structures"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), unique=True, nullable=False)
    base_salary: Mapped[float] = mapped_column(Float, nullable=False)
    hra: Mapped[float] = mapped_column(Float, default=0.0)
    special_allowance: Mapped[float] = mapped_column(Float, default=0.0)
    pf_deduction: Mapped[float] = mapped_column(Float, default=0.0)
    tax_deduction: Mapped[float] = mapped_column(Float, default=0.0)
    net_monthly: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD")

    employee: Mapped["Employee"] = relationship()


class Payslip(Base):
    __tablename__ = "payslips"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-12
    year: Mapped[int] = mapped_column(Integer, nullable=False)   # 2026
    gross_amount: Mapped[float] = mapped_column(Float, nullable=False)
    total_deductions: Mapped[float] = mapped_column(Float, default=0.0)
    net_amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[PayslipStatus] = mapped_column(SAEnum(PayslipStatus), default=PayslipStatus.PROCESSED)
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    employee: Mapped["Employee"] = relationship()


class CompanyAsset(Base):
    __tablename__ = "company_assets"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    asset_tag: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # e.g. NX-LAP-101
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[AssetCategory] = mapped_column(SAEnum(AssetCategory), default=AssetCategory.LAPTOP)
    serial_number: Mapped[str] = mapped_column(String(100), default="")
    assigned_to_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    assigned_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[AssetStatus] = mapped_column(SAEnum(AssetStatus), default=AssetStatus.ASSIGNED)

    assigned_to: Mapped["Employee"] = relationship()


class PerformanceReview(Base):
    __tablename__ = "performance_reviews"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    cycle: Mapped[str] = mapped_column(String(50), nullable=False)  # "2026 H1"
    rating: Mapped[float] = mapped_column(Float, default=4.0)       # 1.0 - 5.0
    strengths: Mapped[str] = mapped_column(Text, default="")
    growth_areas: Mapped[str] = mapped_column(Text, default="")
    goals_summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[ReviewStatus] = mapped_column(SAEnum(ReviewStatus), default=ReviewStatus.FINALIZED)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    reviewer: Mapped["Employee"] = relationship(foreign_keys=[reviewer_id])
