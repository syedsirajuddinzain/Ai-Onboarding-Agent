"""
HRMS Agent Tools for Dynamic Relational Data Lookups:
- Leave Balances & Accrual
- Today's Clock-in / Attendance History
- Current Compensation & Recent Payslips
- Hardware Asset Provisioning
"""
from datetime import date
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from app.models.hrms import (
    LeaveBalance,
    AttendanceRecord,
    SalaryStructure,
    Payslip,
    CompanyAsset,
    LeaveType,
)
from app.models.org import User


def get_my_leave_balances(db: Session, user: User) -> dict:
    if not user.employee:
        return {"error": "No employee profile found for this user account."}

    balances = db.scalars(
        select(LeaveBalance).where(LeaveBalance.employee_id == user.employee.id)
    ).all()

    if not balances:
        return {"balances": [], "summary": "No leave balance records found for 2026."}

    items = []
    lines = [f"**{user.employee.full_name}'s Leave Balances (2026):**"]
    for b in balances:
        avail = max(0.0, b.allocated_days - b.used_days - b.pending_days)
        items.append({
            "type": b.leave_type.name,
            "code": b.leave_type.code,
            "allocated": b.allocated_days,
            "used": b.used_days,
            "pending": b.pending_days,
            "available": avail,
        })
        lines.append(
            f"• **{b.leave_type.name} ({b.leave_type.code})**: **{avail} available** "
            f"({b.used_days} used, {b.pending_days} pending approval out of {b.allocated_days} allocated)"
        )

    return {"balances": items, "formatted": "\n".join(lines)}


def get_my_attendance_record(db: Session, user: User) -> dict:
    if not user.employee:
        return {"error": "No employee profile found."}

    today = date.today()
    record = db.scalar(
        select(AttendanceRecord).where(
            and_(AttendanceRecord.employee_id == user.employee.id, AttendanceRecord.date == today)
        )
    )

    if not record or not record.check_in:
        return {
            "status": "NOT_CHECKED_IN",
            "formatted": f"You haven't clocked in yet today ({today}). You can clock in anytime via the Attendance dashboard or say 'Clock me in'.",
        }

    status_str = f"You are clocked in for today ({today}) since **{record.check_in.strftime('%H:%M:%S')} UTC** in **{record.work_mode.value}** mode."
    if record.check_out:
        status_str += f"\nYou also clocked out at **{record.check_out.strftime('%H:%M:%S')} UTC**."

    return {"status": record.status.value, "formatted": status_str}


def get_my_compensation(db: Session, user: User) -> dict:
    if not user.employee:
        return {"error": "No employee profile found."}

    struct = db.scalar(select(SalaryStructure).where(SalaryStructure.employee_id == user.employee.id))
    recent_payslip = db.scalar(
        select(Payslip)
        .where(Payslip.employee_id == user.employee.id)
        .order_by(Payslip.year.desc(), Payslip.month.desc())
    )

    if not struct:
        return {"error": "No salary structure record found."}

    lines = [
        f"**{user.employee.full_name}'s Compensation Breakdown:**",
        f"• **Net Monthly Salary**: {struct.currency} {struct.net_monthly:,.2f}",
        f"• **Base Pay**: {struct.currency} {struct.base_salary:,.2f}",
        f"• **HRA Allowance**: {struct.currency} {struct.hra:,.2f}",
        f"• **Special Allowance**: {struct.currency} {struct.special_allowance:,.2f}",
        f"• **Deductions**: PF ({struct.currency} {struct.pf_deduction:,.2f}) + Tax ({struct.currency} {struct.tax_deduction:,.2f})",
    ]
    if recent_payslip:
        lines.append(f"• **Latest Payslip**: {recent_payslip.year}-{recent_payslip.month:02d} ({recent_payslip.status.value} on {recent_payslip.paid_on or 'N/A'})")

    return {"salary": struct.net_monthly, "formatted": "\n".join(lines)}


def get_my_assigned_assets(db: Session, user: User) -> dict:
    if not user.employee:
        return {"error": "No employee profile found."}

    assets = db.scalars(select(CompanyAsset).where(CompanyAsset.assigned_to_id == user.employee.id)).all()
    if not assets:
        return {"assets": [], "formatted": "No company hardware assets currently assigned to your record."}

    lines = [f"**Assigned Company Hardware Assets ({len(assets)}):**"]
    for a in assets:
        lines.append(f"• `[{a.asset_tag}]` **{a.name}** (S/N: `{a.serial_number}`, Status: {a.status.value})")

    return {"assets": [a.asset_tag for a in assets], "formatted": "\n".join(lines)}
