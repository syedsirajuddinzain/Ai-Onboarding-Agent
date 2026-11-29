"""
Seeds comprehensive real HRMS data:
- Leave types & balances per employee
- Sample leave requests (approved & pending approval)
- Daily attendance logs with timestamps & modes
- Salary structures & generated monthly payslips
- Assigned company hardware assets
- Performance reviews & goals
"""
import logging
from datetime import datetime, date, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models.org import Employee
from app.models.enums import (
    LeaveRequestStatus,
    AttendanceStatus,
    WorkMode,
    PayslipStatus,
    AssetCategory,
    AssetStatus,
    ReviewStatus,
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seed_hrms")


def seed_hrms_data():
    db = SessionLocal()
    try:
        if db.scalar(select(LeaveType)):
            logger.info("HRMS data already present -- skipping.")
            return

        logger.info("Seeding comprehensive HRMS dataset...")

        # 1. Leave Types
        leave_types = [
            LeaveType(name="Casual Leave", code="CL", default_days=12, description="Short-term planned personal time off."),
            LeaveType(name="Sick Leave", code="SL", default_days=10, description="Medical and health recovery days."),
            LeaveType(name="Earned Leave", code="EL", default_days=15, description="Accrued annual vacation time."),
            LeaveType(name="Parental Leave", code="PL", default_days=90, description="Maternity / paternity bonding leave."),
        ]
        for lt in leave_types:
            db.add(lt)
        db.flush()

        employees = db.scalars(select(Employee)).all()
        cl_type = next(lt for lt in leave_types if lt.code == "CL")
        sl_type = next(lt for lt in leave_types if lt.code == "SL")
        el_type = next(lt for lt in leave_types if lt.code == "EL")

        manager = next((e for e in employees if "Manager" in e.job_title), employees[0])

        for emp in employees:
            # 2. Leave Balances for 2026
            b_cl = LeaveBalance(employee_id=emp.id, leave_type_id=cl_type.id, year=2026, allocated_days=12.0, used_days=2.0, pending_days=1.0)
            b_sl = LeaveBalance(employee_id=emp.id, leave_type_id=sl_type.id, year=2026, allocated_days=10.0, used_days=1.0, pending_days=0.0)
            b_el = LeaveBalance(employee_id=emp.id, leave_type_id=el_type.id, year=2026, allocated_days=15.0, used_days=0.0, pending_days=0.0)
            db.add_all([b_cl, b_sl, b_el])

            # 3. Sample Leave Requests
            # A past approved leave
            req_approved = LeaveRequest(
                employee_id=emp.id,
                leave_type_id=cl_type.id,
                start_date=date.today() - timedelta(days=20),
                end_date=date.today() - timedelta(days=19),
                days_count=2.0,
                reason="Family wedding and travel",
                status=LeaveRequestStatus.APPROVED,
                approver_id=manager.id,
                manager_note="Approved. Have a great time!",
                created_at=datetime.utcnow() - timedelta(days=25),
                reviewed_at=datetime.utcnow() - timedelta(days=24),
            )
            # A pending leave request
            req_pending = LeaveRequest(
                employee_id=emp.id,
                leave_type_id=cl_type.id,
                start_date=date.today() + timedelta(days=5),
                end_date=date.today() + timedelta(days=5),
                days_count=1.0,
                reason="Personal doctor consultation",
                status=LeaveRequestStatus.PENDING,
                created_at=datetime.utcnow() - timedelta(days=1),
            )
            db.add_all([req_approved, req_pending])

            # 4. Attendance Records (Last 14 days)
            today = date.today()
            for d in range(14, 0, -1):
                cur_date = today - timedelta(days=d)
                if cur_date.weekday() >= 5:  # skip weekends
                    continue
                mode = WorkMode.OFFICE if d % 2 == 0 else WorkMode.REMOTE
                check_in_time = datetime(cur_date.year, cur_date.month, cur_date.day, 9, 15 + (d % 20))
                check_out_time = datetime(cur_date.year, cur_date.month, cur_date.day, 18, 5 + (d % 30))
                att = AttendanceRecord(
                    employee_id=emp.id,
                    date=cur_date,
                    check_in=check_in_time,
                    check_out=check_out_time,
                    work_mode=mode,
                    status=AttendanceStatus.PRESENT,
                    notes="Verified biometric & VPN sign-in",
                )
                db.add(att)

            # 5. Salary Structure & Payslips
            base_map = {
                "Platform Administrator": 95000,
                "People Operations Lead": 90000,
                "Engineering Manager": 135000,
                "Backend Developer": 110000,
                "Frontend Developer": 105000,
            }
            annual = base_map.get(emp.job_title, 85000)
            monthly_gross = round(annual / 12, 2)
            base_sal = round(monthly_gross * 0.50, 2)
            hra = round(monthly_gross * 0.30, 2)
            special = round(monthly_gross * 0.20, 2)
            pf = round(base_sal * 0.12, 2)
            tax = round(monthly_gross * 0.15, 2)
            net_monthly = round(monthly_gross - pf - tax, 2)

            sal_struct = SalaryStructure(
                employee_id=emp.id,
                base_salary=base_sal,
                hra=hra,
                special_allowance=special,
                pf_deduction=pf,
                tax_deduction=tax,
                net_monthly=net_monthly,
                currency="USD",
            )
            db.add(sal_struct)

            # 3 generated payslips
            for month_offset in [2, 1, 0]:
                pay_month = (today.month - month_offset) if (today.month - month_offset) > 0 else 12
                pay_year = today.year if (today.month - month_offset) > 0 else (today.year - 1)
                payslip = Payslip(
                    employee_id=emp.id,
                    month=pay_month,
                    year=pay_year,
                    gross_amount=monthly_gross,
                    total_deductions=round(pf + tax, 2),
                    net_amount=net_monthly,
                    status=PayslipStatus.PAID,
                    paid_on=date(pay_year, pay_month, 28),
                )
                db.add(payslip)

            # 6. Assigned Company Hardware Asset
            laptop_tag = f"NX-LAP-{emp.full_name[:3].upper()}-01"
            laptop_asset = CompanyAsset(
                asset_tag=laptop_tag,
                name="Apple MacBook Pro 16\" (M3 Pro, 36GB Unified RAM, 1TB SSD)",
                category=AssetCategory.LAPTOP,
                serial_number=f"C02G{emp.id[:6].upper()}MD6",
                assigned_to_id=emp.id,
                assigned_date=emp.joining_date,
                status=AssetStatus.ASSIGNED,
            )
            key_tag = f"NX-SEC-{emp.full_name[:3].upper()}-02"
            key_asset = CompanyAsset(
                asset_tag=key_tag,
                name="Yubico YubiKey 5C NFC FIPS Security Key",
                category=AssetCategory.SECURITY_KEY,
                serial_number=f"YK{emp.id[:8].upper()}",
                assigned_to_id=emp.id,
                assigned_date=emp.joining_date,
                status=AssetStatus.ASSIGNED,
            )
            db.add_all([laptop_asset, key_asset])

            # 7. Performance Reviews
            review = PerformanceReview(
                employee_id=emp.id,
                reviewer_id=manager.id,
                cycle="2026 H1 Review",
                rating=4.7 if "Developer" in emp.job_title else 4.8,
                strengths="Exceptional delivery speed, proactive communication, deep technical rigor in architectural design.",
                growth_areas="Mentoring junior teammates on observability pipelines and cross-functional documentation.",
                goals_summary="1. Lead the v2 migration to microservices\n2. Achieve 90%+ automated test coverage\n3. Reduce latency by 35%",
                status=ReviewStatus.FINALIZED,
            )
            db.add(review)

        db.commit()
        logger.info("Successfully seeded all HRMS data (Leaves, Attendance, Payroll, Assets, Reviews)!")
    except Exception as e:
        db.rollback()
        logger.error("Error seeding HRMS data: %s", e)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_hrms_data()
