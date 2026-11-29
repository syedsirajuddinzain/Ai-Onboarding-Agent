"""
HRMS Core API Router:
- Leave Balances & Approval Workflow
- Live Biometric/VPN Clock-In & Attendance
- Salary Structure & Itemized Payslips
- Hardware Asset Provisioning
- Performance Reviews & Goals
- Hierarchical Org Chart Tree
"""
from datetime import datetime, date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin_or_manager, require_admin_or_hr
from app.database import get_db
from app.models.enums import (
    LeaveRequestStatus,
    AttendanceStatus,
    WorkMode,
    UserRole,
)
from app.models.hrms import (
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    AttendanceRecord,
    SalaryStructure,
    Payslip,
    CompanyAsset,
    PerformanceReview,
)
from app.models.org import User, Employee

router = APIRouter(prefix="/api/hrms", tags=["hrms"])


# -------------------------------------------------------------------------
# Schemas
# -------------------------------------------------------------------------
class LeaveApplyRequest(BaseModel):
    leave_type_code: str  # CL, SL, EL
    start_date: str       # YYYY-MM-DD
    end_date: str         # YYYY-MM-DD
    reason: str


class LeaveApprovalAction(BaseModel):
    action: str  # "APPROVE" or "REJECT"
    manager_note: Optional[str] = None


class ClockInRequest(BaseModel):
    work_mode: WorkMode = WorkMode.OFFICE
    notes: Optional[str] = None


# -------------------------------------------------------------------------
# 1. LEAVE MANAGEMENT
# -------------------------------------------------------------------------
@router.get("/leaves/balances")
def get_leave_balances(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="User has no linked employee profile")
    
    balances = db.scalars(
        select(LeaveBalance).where(LeaveBalance.employee_id == user.employee.id)
    ).all()

    return [
        {
            "id": b.id,
            "type_code": b.leave_type.code,
            "type_name": b.leave_type.name,
            "allocated": b.allocated_days,
            "used": b.used_days,
            "pending": b.pending_days,
            "available": max(0.0, b.allocated_days - b.used_days - b.pending_days),
            "year": b.year,
        }
        for b in balances
    ]


@router.get("/leaves/requests")
def get_leave_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="User has no linked employee profile")

    requests = db.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == user.employee.id)
        .order_by(LeaveRequest.created_at.desc())
    ).all()

    return [
        {
            "id": r.id,
            "type_name": r.leave_type.name,
            "type_code": r.leave_type.code,
            "start_date": str(r.start_date),
            "end_date": str(r.end_date),
            "days_count": r.days_count,
            "reason": r.reason,
            "status": r.status.value,
            "manager_note": r.manager_note,
            "approver_name": r.approver.full_name if r.approver else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in requests
    ]


@router.post("/leaves/requests")
def apply_leave(payload: LeaveApplyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="User has no linked employee profile")

    # Validate dates
    try:
        s_date = datetime.strptime(payload.start_date, "%Y-%m-%d").date()
        e_date = datetime.strptime(payload.end_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    if e_date < s_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")

    days = float((e_date - s_date).days + 1)

    # Check leave type and balance
    l_type = db.scalar(select(LeaveType).where(LeaveType.code == payload.leave_type_code.upper()))
    if not l_type:
        raise HTTPException(status_code=404, detail=f"Leave type '{payload.leave_type_code}' not found.")

    balance = db.scalar(
        select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == user.employee.id, LeaveBalance.leave_type_id == l_type.id)
        )
    )

    if not balance:
        raise HTTPException(status_code=400, detail="No balance record found for this leave type.")

    available = balance.allocated_days - balance.used_days - balance.pending_days
    if days > available:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient leave balance. Requested {days} days, but only {available} days available."
        )

    # Update pending days
    balance.pending_days += days

    req = LeaveRequest(
        employee_id=user.employee.id,
        leave_type_id=l_type.id,
        start_date=s_date,
        end_date=e_date,
        days_count=days,
        reason=payload.reason,
        status=LeaveRequestStatus.PENDING,
    )
    db.add(req)
    db.commit()
    db.refresh(req)

    return {
        "success": True,
        "message": f"Successfully applied for {days} day(s) of {l_type.name}.",
        "request_id": req.id,
        "remaining_available": balance.allocated_days - balance.used_days - balance.pending_days,
    }


@router.get("/leaves/pending-approvals")
def get_pending_approvals(db: Session = Depends(get_db), user: User = Depends(require_admin_or_manager)):
    query = select(LeaveRequest).where(LeaveRequest.status == LeaveRequestStatus.PENDING)
    
    # If manager, show requests from team members
    if user.role == UserRole.MANAGER and user.employee:
        subordinate_ids = [e.id for e in db.scalars(select(Employee).where(Employee.manager_id == user.employee.id))]
        query = query.where(LeaveRequest.employee_id.in_(subordinate_ids))

    pending = db.scalars(query.order_by(LeaveRequest.created_at.desc())).all()

    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_name": r.employee.full_name,
            "department": r.employee.department,
            "type_name": r.leave_type.name,
            "type_code": r.leave_type.code,
            "start_date": str(r.start_date),
            "end_date": str(r.end_date),
            "days_count": r.days_count,
            "reason": r.reason,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in pending
    ]


@router.post("/leaves/requests/{request_id}/review")
def review_leave_request(
    request_id: str,
    payload: LeaveApprovalAction,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_or_manager),
):
    req = db.get(LeaveRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Leave request not found")

    if req.status != LeaveRequestStatus.PENDING:
        raise HTTPException(status_code=400, detail=f"Request is already {req.status.value}")

    balance = db.scalar(
        select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == req.employee_id, LeaveBalance.leave_type_id == req.leave_type_id)
        )
    )

    approver_id = user.employee.id if user.employee else None

    if payload.action.upper() == "APPROVE":
        req.status = LeaveRequestStatus.APPROVED
        if balance:
            balance.pending_days = max(0.0, balance.pending_days - req.days_count)
            balance.used_days += req.days_count
    elif payload.action.upper() == "REJECT":
        req.status = LeaveRequestStatus.REJECTED
        if balance:
            balance.pending_days = max(0.0, balance.pending_days - req.days_count)
    else:
        raise HTTPException(status_code=400, detail="Invalid action. Use 'APPROVE' or 'REJECT'.")

    req.approver_id = approver_id
    req.manager_note = payload.manager_note
    req.reviewed_at = datetime.utcnow()

    db.commit()
    return {"success": True, "status": req.status.value, "request_id": req.id}


# -------------------------------------------------------------------------
# 2. ATTENDANCE & LIVE CLOCK-IN/OUT
# -------------------------------------------------------------------------
@router.get("/attendance")
def get_attendance(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    records = db.scalars(
        select(AttendanceRecord)
        .where(AttendanceRecord.employee_id == user.employee.id)
        .order_by(AttendanceRecord.date.desc())
    ).all()

    today_record = next((r for r in records if r.date == date.today()), None)

    return {
        "today": {
            "date": str(date.today()),
            "checked_in": today_record.check_in.strftime("%H:%M:%S") if today_record and today_record.check_in else None,
            "checked_out": today_record.check_out.strftime("%H:%M:%S") if today_record and today_record.check_out else None,
            "status": today_record.status.value if today_record else "NOT_CHECKED_IN",
            "work_mode": today_record.work_mode.value if today_record else None,
        },
        "history": [
            {
                "id": r.id,
                "date": str(r.date),
                "check_in": r.check_in.strftime("%H:%M") if r.check_in else "-",
                "check_out": r.check_out.strftime("%H:%M") if r.check_out else "-",
                "work_mode": r.work_mode.value,
                "status": r.status.value,
                "notes": r.notes,
            }
            for r in records
        ],
    }


@router.post("/attendance/clock-in")
def clock_in(payload: ClockInRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    today = date.today()
    existing = db.scalar(
        select(AttendanceRecord).where(
            and_(AttendanceRecord.employee_id == user.employee.id, AttendanceRecord.date == today)
        )
    )

    if existing and existing.check_in:
        return {"success": True, "message": "Already clocked in today", "check_in": existing.check_in.strftime("%H:%M:%S")}

    now = datetime.utcnow()
    if not existing:
        record = AttendanceRecord(
            employee_id=user.employee.id,
            date=today,
            check_in=now,
            work_mode=payload.work_mode,
            status=AttendanceStatus.PRESENT,
            notes=payload.notes or "Online portal clock-in",
        )
        db.add(record)
    else:
        existing.check_in = now
        existing.work_mode = payload.work_mode
        existing.status = AttendanceStatus.PRESENT
        if payload.notes:
            existing.notes = payload.notes

    db.commit()
    return {"success": True, "message": "Clock-in recorded successfully", "time": now.strftime("%H:%M:%S")}


@router.post("/attendance/clock-out")
def clock_out(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    today = date.today()
    record = db.scalar(
        select(AttendanceRecord).where(
            and_(AttendanceRecord.employee_id == user.employee.id, AttendanceRecord.date == today)
        )
    )

    if not record or not record.check_in:
        raise HTTPException(status_code=400, detail="You must clock in before clocking out.")

    now = datetime.utcnow()
    record.check_out = now
    db.commit()

    duration_hours = round((record.check_out - record.check_in).total_seconds() / 3600, 2)
    return {"success": True, "message": "Clock-out recorded successfully", "hours_logged": duration_hours}


# -------------------------------------------------------------------------
# 3. PAYROLL & COMPENSATION
# -------------------------------------------------------------------------
@router.get("/payroll")
def get_payroll(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    struct = db.scalar(select(SalaryStructure).where(SalaryStructure.employee_id == user.employee.id))
    payslips = db.scalars(
        select(Payslip)
        .where(Payslip.employee_id == user.employee.id)
        .order_by(Payslip.year.desc(), Payslip.month.desc())
    ).all()

    return {
        "structure": {
            "base_salary": struct.base_salary if struct else 0.0,
            "hra": struct.hra if struct else 0.0,
            "special_allowance": struct.special_allowance if struct else 0.0,
            "pf_deduction": struct.pf_deduction if struct else 0.0,
            "tax_deduction": struct.tax_deduction if struct else 0.0,
            "net_monthly": struct.net_monthly if struct else 0.0,
            "currency": struct.currency if struct else "USD",
        } if struct else None,
        "payslips": [
            {
                "id": p.id,
                "month": p.month,
                "year": p.year,
                "period": f"{p.year}-{p.month:02d}",
                "gross_amount": p.gross_amount,
                "total_deductions": p.total_deductions,
                "net_amount": p.net_amount,
                "status": p.status.value,
                "paid_on": str(p.paid_on) if p.paid_on else None,
            }
            for p in payslips
        ],
    }


# -------------------------------------------------------------------------
# 4. COMPANY ASSETS
# -------------------------------------------------------------------------
@router.get("/assets")
def get_assets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    assets = db.scalars(select(CompanyAsset).where(CompanyAsset.assigned_to_id == user.employee.id)).all()

    return [
        {
            "id": a.id,
            "asset_tag": a.asset_tag,
            "name": a.name,
            "category": a.category.value,
            "serial_number": a.serial_number,
            "assigned_date": str(a.assigned_date) if a.assigned_date else None,
            "status": a.status.value,
        }
        for a in assets
    ]


# -------------------------------------------------------------------------
# 5. PERFORMANCE & REVIEWS
# -------------------------------------------------------------------------
@router.get("/reviews")
def get_reviews(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile")

    reviews = db.scalars(
        select(PerformanceReview)
        .where(PerformanceReview.employee_id == user.employee.id)
        .order_by(PerformanceReview.created_at.desc())
    ).all()

    return [
        {
            "id": rev.id,
            "cycle": rev.cycle,
            "rating": rev.rating,
            "reviewer_name": rev.reviewer.full_name,
            "strengths": rev.strengths,
            "growth_areas": rev.growth_areas,
            "goals_summary": rev.goals_summary,
            "status": rev.status.value,
            "created_at": rev.created_at.strftime("%Y-%m-%d"),
        }
        for rev in reviews
    ]


# -------------------------------------------------------------------------
# 6. ORGANIZATIONAL HIERARCHY CHART
# -------------------------------------------------------------------------
@router.get("/org-chart")
def get_org_chart(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    employees = db.scalars(select(Employee)).all()

    # Build adjacency tree
    nodes = [
        {
            "id": e.id,
            "name": e.full_name,
            "email": e.user.email,
            "job_title": e.job_title,
            "department": e.department,
            "role": e.user.role.value,
            "manager_id": e.manager_id,
            "manager_name": e.manager.full_name if e.manager else None,
            "team": e.team.name if e.team else None,
        }
        for e in employees
    ]

    return {"nodes": nodes}
