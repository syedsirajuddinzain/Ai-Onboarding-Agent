"""Full HRMS + Knowledge Tool Registry for the Ultron Brain.

Every tool has:
- Vendor-neutral parameter schema (converted automatically to Gemini or OpenAI/Groq/xAI)
- Tool kind (`read` | `action` | `rag` | `memory`) for UI execution badges
- RBAC role enforcement via `app.agent.policy`
- Atomic database persistence + audit logging for all state-changing actions
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.agent.policy import ROLE_RESTRICTIONS, is_allowed
from app.agent.tools.employees import get_employee_profile
from app.agent.tools.github import search_github
from app.agent.tools.hrms import (
    get_my_assigned_assets,
    get_my_attendance_record,
    get_my_compensation,
    get_my_leave_balances,
)
from app.agent.tools.messages import search_messages
from app.agent.tools.onboarding import get_onboarding_progress
from app.agent.tools.tickets import create_access_request, create_ticket
from app.models.brain import AgentMemory
from app.models.enums import (
    AttendanceStatus,
    LeaveRequestStatus,
    OnboardingTaskStatus,
    TicketCategory,
    TicketStatus,
    UserRole,
    WorkMode,
)
from app.models.hrms import (
    AttendanceRecord,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    Payslip,
    PerformanceReview,
)
from app.models.messaging import Channel, ChannelMessage
from app.models.onboarding import EmployeeOnboardingTask
from app.models.org import Employee, User
from app.models.tickets import Ticket
from app.rag.retriever import RetrievedChunk, overall_confidence, retrieve
from app.services.audit import log_action


@dataclass
class ToolExecContext:
    db: Session
    user: User
    collected_sources: list[RetrievedChunk] = field(default_factory=list)


def _normalize_leave_code(raw: str) -> str:
    val = (raw or "").strip().upper()
    mapping = {
        "CL": "CL",
        "CASUAL": "CL",
        "CASUAL LEAVE": "CL",
        "SL": "SL",
        "SICK": "SL",
        "SICK LEAVE": "SL",
        "MEDICAL": "SL",
        "EL": "EL",
        "EARNED": "EL",
        "EARNED LEAVE": "EL",
        "ANNUAL": "EL",
        "VACATION": "EL",
        "PL": "PL",
        "PARENTAL": "PL",
        "PARENTAL LEAVE": "PL",
    }
    return mapping.get(val, val)


# ---------------------------------------------------------------------------
# Self-Service Read Tools
# ---------------------------------------------------------------------------
def _tool_get_my_profile(ctx: ToolExecContext, _args: dict) -> dict:
    return get_employee_profile(ctx.db, ctx.user)


def _tool_get_my_leave_balances(ctx: ToolExecContext, _args: dict) -> dict:
    res = get_my_leave_balances(ctx.db, ctx.user)
    res.pop("formatted", None)
    return res


def _tool_get_my_leave_requests(ctx: ToolExecContext, args: dict) -> dict:
    if not ctx.user.employee:
        return {"error": "No employee profile found."}
    limit = max(1, min(20, int(args.get("limit") or 10)))
    reqs = ctx.db.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == ctx.user.employee.id)
        .order_by(LeaveRequest.created_at.desc())
        .limit(limit)
    ).all()
    return {
        "requests": [
            {
                "id": r.id,
                "leave_type": r.leave_type.name,
                "code": r.leave_type.code,
                "start_date": str(r.start_date),
                "end_date": str(r.end_date),
                "days": r.days_count,
                "reason": r.reason,
                "status": r.status.value,
                "manager_note": r.manager_note,
            }
            for r in reqs
        ]
    }


def _tool_get_my_attendance(ctx: ToolExecContext, args: dict) -> dict:
    if not ctx.user.employee:
        return {"error": "No employee profile found."}
    today_res = get_my_attendance_record(ctx.db, ctx.user)
    days = max(1, min(30, int(args.get("days") or 7)))
    records = ctx.db.scalars(
        select(AttendanceRecord)
        .where(AttendanceRecord.employee_id == ctx.user.employee.id)
        .order_by(AttendanceRecord.date.desc())
        .limit(days)
    ).all()
    return {
        "today_date": str(date.today()),
        "today_status": today_res.get("status", "UNKNOWN"),
        "today_summary": today_res.get("formatted", ""),
        "recent_records": [
            {
                "date": str(r.date),
                "check_in": r.check_in.strftime("%H:%M:%S") if r.check_in else None,
                "check_out": r.check_out.strftime("%H:%M:%S") if r.check_out else None,
                "work_mode": r.work_mode.value,
                "status": r.status.value,
                "notes": r.notes,
            }
            for r in records
        ],
    }


def _tool_get_my_payroll(ctx: ToolExecContext, _args: dict) -> dict:
    comp = get_my_compensation(ctx.db, ctx.user)
    if "error" in comp or not ctx.user.employee:
        return comp
    payslips = ctx.db.scalars(
        select(Payslip)
        .where(Payslip.employee_id == ctx.user.employee.id)
        .order_by(Payslip.year.desc(), Payslip.month.desc())
        .limit(6)
    ).all()
    return {
        "breakdown": comp.get("formatted", ""),
        "net_monthly": comp.get("salary"),
        "payslips": [
            {
                "period": f"{p.year}-{p.month:02d}",
                "gross": p.gross_amount,
                "deductions": p.total_deductions,
                "net": p.net_amount,
                "status": p.status.value,
                "paid_on": str(p.paid_on) if p.paid_on else None,
            }
            for p in payslips
        ],
    }


def _tool_get_my_assets(ctx: ToolExecContext, _args: dict) -> dict:
    return get_my_assigned_assets(ctx.db, ctx.user)


def _tool_get_my_reviews(ctx: ToolExecContext, _args: dict) -> dict:
    if not ctx.user.employee:
        return {"error": "No employee profile found."}
    reviews = ctx.db.scalars(
        select(PerformanceReview)
        .where(PerformanceReview.employee_id == ctx.user.employee.id)
        .order_by(PerformanceReview.created_at.desc())
    ).all()
    return {
        "reviews": [
            {
                "cycle": rev.cycle,
                "rating": rev.rating,
                "reviewer": rev.reviewer.full_name if rev.reviewer else None,
                "strengths": rev.strengths,
                "growth_areas": rev.growth_areas,
                "goals_summary": rev.goals_summary,
                "status": rev.status.value,
            }
            for rev in reviews
        ]
    }


def _tool_get_my_onboarding(ctx: ToolExecContext, _args: dict) -> dict:
    if not ctx.user.employee:
        return {"error": "No employee profile found."}
    base = get_onboarding_progress(ctx.db, ctx.user)
    tasks = ctx.db.scalars(
        select(EmployeeOnboardingTask)
        .where(EmployeeOnboardingTask.employee_id == ctx.user.employee.id)
        .order_by(EmployeeOnboardingTask.order_index)
    ).all()
    base["tasks"] = [
        {
            "id": t.id,
            "title": t.title,
            "status": t.status.value,
            "estimated_minutes": t.estimated_minutes,
        }
        for t in tasks
    ]
    return base


def _tool_get_my_tickets(ctx: ToolExecContext, _args: dict) -> dict:
    if not ctx.user.employee:
        return {"error": "No employee profile found."}
    tickets = ctx.db.scalars(
        select(Ticket)
        .where(Ticket.employee_id == ctx.user.employee.id)
        .order_by(Ticket.created_at.desc())
        .limit(15)
    ).all()
    return {
        "tickets": [
            {
                "id": t.id,
                "code": t.code,
                "category": t.category.value,
                "subject": t.subject,
                "status": t.status.value,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tickets
        ]
    }


def _tool_lookup_org_directory(ctx: ToolExecContext, args: dict) -> dict:
    q = (args.get("query") or "").strip().lower()
    stmt = select(Employee).where(Employee.is_active.is_(True))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Employee.full_name.ilike(like),
                Employee.department.ilike(like),
                Employee.job_title.ilike(like),
            )
        )
    emps = ctx.db.scalars(stmt.order_by(Employee.full_name).limit(20)).all()
    return {
        "employees": [
            {
                "id": e.id,
                "full_name": e.full_name,
                "email": e.user.email if e.user else None,
                "role": e.user.role.value if e.user else None,
                "job_title": e.job_title,
                "department": e.department,
                "team": e.team.name if e.team else None,
                "project": e.project.name if e.project else None,
                "manager": e.manager.full_name if e.manager else None,
            }
            for e in emps
        ]
    }


def _tool_search_knowledge_base(ctx: ToolExecContext, args: dict) -> dict:
    query = (args.get("query") or "").strip()
    if not query:
        return {"error": "query is required", "results": []}
    chunks = retrieve(ctx.db, query=query, user=ctx.user)
    ctx.collected_sources.extend(chunks)
    return {
        "confidence": round(overall_confidence(chunks), 3),
        "results": [
            {
                "document_title": c.document_title,
                "version": c.version_number,
                "similarity": round(c.similarity, 3),
                "content": c.content[:1200],
            }
            for c in chunks
        ],
    }


def _tool_search_codebase(ctx: ToolExecContext, args: dict) -> dict:
    return search_github((args.get("query") or "").strip())


def _tool_search_channel_messages(ctx: ToolExecContext, args: dict) -> dict:
    query = (args.get("query") or "").strip()
    if query:
        res = search_messages(ctx.db, query)
        if res.get("results"):
            return res
    rows = ctx.db.execute(
        select(ChannelMessage, Channel)
        .join(Channel, ChannelMessage.channel_id == Channel.id)
        .order_by(ChannelMessage.created_at.desc())
        .limit(8)
    ).all()
    return {
        "results": [
            {
                "channel": f"#{ch.name}",
                "author": m.author_display_name,
                "content": m.content,
                "posted_at": m.created_at.isoformat(),
            }
            for m, ch in rows
        ]
    }


def _tool_recall_user_preferences(ctx: ToolExecContext, args: dict) -> dict:
    q = (args.get("query") or "").strip().lower()
    rows = ctx.db.scalars(
        select(AgentMemory)
        .where(AgentMemory.user_id == ctx.user.id)
        .order_by(AgentMemory.updated_at.desc())
    ).all()
    items = [
        {"key": r.mem_key, "value": r.mem_value, "updated_at": r.updated_at.isoformat()}
        for r in rows
        if not q or q in r.mem_key.lower() or q in r.mem_value.lower()
    ]
    return {"memories": items}


# ---------------------------------------------------------------------------
# Employee Self-Service ACTION Tools
# ---------------------------------------------------------------------------
def _tool_apply_for_leave(ctx: ToolExecContext, args: dict) -> dict:
    emp = ctx.user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    code = _normalize_leave_code(str(args.get("leave_type_code") or "CL"))
    start_str = str(args.get("start_date") or "").strip()
    end_str = str(args.get("end_date") or start_str).strip()
    reason = str(args.get("reason") or "").strip()

    if not start_str:
        return {"error": "start_date (YYYY-MM-DD) is required."}
    if not reason:
        return {"error": "reason is required to submit a leave request."}

    try:
        s_date = datetime.strptime(start_str, "%Y-%m-%d").date()
        e_date = datetime.strptime(end_str, "%Y-%m-%d").date()
    except ValueError:
        return {"error": "Invalid date format. Use YYYY-MM-DD."}

    if e_date < s_date:
        return {"error": "end_date cannot be earlier than start_date."}

    days = float((e_date - s_date).days + 1)
    l_type = ctx.db.scalar(select(LeaveType).where(LeaveType.code == code))
    if not l_type:
        return {"error": f"Unknown leave type code '{code}'. Valid codes: CL, SL, EL, PL."}

    balance = ctx.db.scalar(
        select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == emp.id, LeaveBalance.leave_type_id == l_type.id)
        )
    )
    if not balance:
        return {"error": f"No {l_type.name} balance record found for this employee."}

    available = max(0.0, balance.allocated_days - balance.used_days - balance.pending_days)
    if days > available:
        return {
            "error": f"Insufficient {l_type.name} balance: requested {days} day(s), available {available} day(s)."
        }

    balance.pending_days += days
    req = LeaveRequest(
        employee_id=emp.id,
        leave_type_id=l_type.id,
        start_date=s_date,
        end_date=e_date,
        days_count=days,
        reason=reason,
        status=LeaveRequestStatus.PENDING,
    )
    ctx.db.add(req)
    ctx.db.commit()
    ctx.db.refresh(req)

    log_action(
        ctx.db,
        user=ctx.user,
        action="APPLY_LEAVE",
        resource=f"{l_type.code} {s_date}..{e_date} ({days}d)",
        success=True,
    )
    return {
        "success": True,
        "request_id": req.id,
        "leave_type": l_type.name,
        "code": l_type.code,
        "start_date": str(s_date),
        "end_date": str(e_date),
        "days_count": days,
        "status": req.status.value,
        "remaining_available": max(0.0, balance.allocated_days - balance.used_days - balance.pending_days),
    }


def _tool_cancel_my_leave_request(ctx: ToolExecContext, args: dict) -> dict:
    emp = ctx.user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    req_id = str(args.get("request_id") or "").strip()
    if not req_id:
        pending = ctx.db.scalars(
            select(LeaveRequest)
            .where(and_(LeaveRequest.employee_id == emp.id, LeaveRequest.status == LeaveRequestStatus.PENDING))
            .order_by(LeaveRequest.created_at.desc())
        ).all()
        if not pending:
            return {"error": "You have no pending leave requests to cancel."}
        if len(pending) > 1:
            return {
                "error": "Multiple pending leave requests found; pass the specific request_id.",
                "pending_requests": [
                    {"id": r.id, "type": r.leave_type.code, "start_date": str(r.start_date), "end_date": str(r.end_date), "reason": r.reason}
                    for r in pending
                ],
            }
        req = pending[0]
    else:
        req = ctx.db.get(LeaveRequest, req_id)
        if not req or req.employee_id != emp.id:
            return {"error": "Leave request not found for your account."}

    if req.status != LeaveRequestStatus.PENDING:
        return {"error": f"Only PENDING leave requests can be cancelled (current status: {req.status.value})."}

    balance = ctx.db.scalar(
        select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == emp.id, LeaveBalance.leave_type_id == req.leave_type_id)
        )
    )
    if balance:
        balance.pending_days = max(0.0, balance.pending_days - req.days_count)
    req.status = LeaveRequestStatus.CANCELLED
    ctx.db.commit()

    log_action(ctx.db, user=ctx.user, action="CANCEL_LEAVE", resource=req.id, success=True)
    return {
        "success": True,
        "request_id": req.id,
        "status": req.status.value,
        "restored_days": req.days_count,
    }


def _tool_clock_in_attendance(ctx: ToolExecContext, args: dict) -> dict:
    emp = ctx.user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    raw_mode = str(args.get("work_mode") or "OFFICE").strip().upper()
    if raw_mode in ("WFH", "WORK FROM HOME", "HOME"):
        raw_mode = "REMOTE"
    try:
        mode = WorkMode(raw_mode)
    except ValueError:
        mode = WorkMode.OFFICE

    notes = str(args.get("notes") or "Clocked in via Ultron AI Brain").strip()
    today = date.today()
    existing = ctx.db.scalar(
        select(AttendanceRecord).where(
            and_(AttendanceRecord.employee_id == emp.id, AttendanceRecord.date == today)
        )
    )
    if existing and existing.check_in:
        return {
            "already_clocked_in": True,
            "date": str(today),
            "check_in": existing.check_in.strftime("%H:%M:%S UTC"),
            "work_mode": existing.work_mode.value,
        }

    now = datetime.utcnow()
    if not existing:
        existing = AttendanceRecord(
            employee_id=emp.id,
            date=today,
            check_in=now,
            work_mode=mode,
            status=AttendanceStatus.PRESENT,
            notes=notes,
        )
        ctx.db.add(existing)
    else:
        existing.check_in = now
        existing.work_mode = mode
        existing.status = AttendanceStatus.PRESENT
        existing.notes = notes

    ctx.db.commit()
    log_action(ctx.db, user=ctx.user, action="CLOCK_IN", resource=f"{today} {mode.value}", success=True)
    return {
        "success": True,
        "date": str(today),
        "check_in": now.strftime("%H:%M:%S UTC"),
        "work_mode": mode.value,
        "notes": notes,
    }


def _tool_clock_out_attendance(ctx: ToolExecContext, _args: dict) -> dict:
    emp = ctx.user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    today = date.today()
    record = ctx.db.scalar(
        select(AttendanceRecord).where(
            and_(AttendanceRecord.employee_id == emp.id, AttendanceRecord.date == today)
        )
    )
    if not record or not record.check_in:
        return {"error": f"You have not clocked in yet today ({today})."}
    if record.check_out:
        hours = round((record.check_out - record.check_in).total_seconds() / 3600, 2)
        return {
            "already_clocked_out": True,
            "check_out": record.check_out.strftime("%H:%M:%S UTC"),
            "hours_logged": hours,
        }

    now = datetime.utcnow()
    record.check_out = now
    ctx.db.commit()
    hours = round((record.check_out - record.check_in).total_seconds() / 3600, 2)
    log_action(ctx.db, user=ctx.user, action="CLOCK_OUT", resource=f"{today} ({hours}h)", success=True)
    return {
        "success": True,
        "date": str(today),
        "check_in": record.check_in.strftime("%H:%M:%S UTC"),
        "check_out": now.strftime("%H:%M:%S UTC"),
        "hours_logged": hours,
    }


def _tool_complete_onboarding_task(ctx: ToolExecContext, args: dict) -> dict:
    emp = ctx.user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    target = str(args.get("task_id_or_title") or "").strip()
    if not target:
        return {"error": "task_id_or_title is required."}

    raw_status = str(args.get("status") or "COMPLETED").strip().upper()
    try:
        new_status = OnboardingTaskStatus(raw_status)
    except ValueError:
        return {"error": f"Invalid status '{raw_status}'. Use PENDING, IN_PROGRESS, or COMPLETED."}

    tasks = list(
        ctx.db.scalars(
            select(EmployeeOnboardingTask)
            .where(EmployeeOnboardingTask.employee_id == emp.id)
            .order_by(EmployeeOnboardingTask.order_index)
        )
    )
    matched = next((t for t in tasks if t.id == target), None)
    if not matched:
        low = target.lower()
        matches = [t for t in tasks if low in t.title.lower()]
        if len(matches) == 1:
            matched = matches[0]
        elif len(matches) > 1:
            return {
                "error": "Multiple onboarding tasks match that phrase. Specify the exact task title or ID.",
                "matches": [{"id": t.id, "title": t.title, "status": t.status.value} for t in matches],
            }

    if not matched:
        return {"error": f"No onboarding task found matching '{target}'."}

    matched.status = new_status
    matched.completed_at = datetime.utcnow() if new_status == OnboardingTaskStatus.COMPLETED else None
    ctx.db.commit()

    log_action(ctx.db, user=ctx.user, action="UPDATE_ONBOARDING_TASK", resource=matched.title, success=True)
    completed_count = sum(1 for t in tasks if t.status == OnboardingTaskStatus.COMPLETED)
    total = len(tasks)
    return {
        "success": True,
        "task_id": matched.id,
        "title": matched.title,
        "new_status": matched.status.value,
        "percent_complete": round((completed_count / total) * 100, 1) if total else 0.0,
        "completed_tasks": completed_count,
        "total_tasks": total,
    }


def _tool_create_it_ticket(ctx: ToolExecContext, args: dict) -> dict:
    raw_cat = str(args.get("category") or "OTHER").strip().upper()
    try:
        cat = TicketCategory(raw_cat)
    except ValueError:
        cat = TicketCategory.OTHER
    subject = str(args.get("subject") or f"{cat.value.replace('_', ' ').title()}").strip()
    desc = str(args.get("description") or subject).strip()
    return create_ticket(ctx.db, ctx.user, category=cat, subject=subject, description=desc)


def _tool_create_access_request(ctx: ToolExecContext, args: dict) -> dict:
    resource = str(args.get("resource") or "").strip()
    if not resource:
        return {"error": "resource is required."}
    justification = str(args.get("justification") or "").strip()
    return create_access_request(ctx.db, ctx.user, resource=resource, justification=justification)


def _tool_save_user_preference(ctx: ToolExecContext, args: dict) -> dict:
    key = str(args.get("key") or "").strip()[:120]
    value = str(args.get("value") or "").strip()
    if not key or not value:
        return {"error": "Both key and value are required."}

    existing = ctx.db.scalar(
        select(AgentMemory).where(and_(AgentMemory.user_id == ctx.user.id, AgentMemory.mem_key == key))
    )
    if existing:
        existing.mem_value = value
    else:
        ctx.db.add(AgentMemory(user_id=ctx.user.id, mem_key=key, mem_value=value))
    ctx.db.commit()
    return {"success": True, "saved": {"key": key, "value": value}}


# ---------------------------------------------------------------------------
# Manager / HR / Admin Elevated Tools
# ---------------------------------------------------------------------------
def _tool_get_pending_leave_approvals(ctx: ToolExecContext, _args: dict) -> dict:
    query = select(LeaveRequest).where(LeaveRequest.status == LeaveRequestStatus.PENDING)
    if ctx.user.role == UserRole.MANAGER and ctx.user.employee:
        sub_ids = [
            e.id for e in ctx.db.scalars(select(Employee).where(Employee.manager_id == ctx.user.employee.id))
        ]
        if not sub_ids:
            return {"pending_approvals": []}
        query = query.where(LeaveRequest.employee_id.in_(sub_ids))

    pending = ctx.db.scalars(query.order_by(LeaveRequest.created_at.desc())).all()
    return {
        "pending_approvals": [
            {
                "request_id": r.id,
                "employee_name": r.employee.full_name,
                "department": r.employee.department,
                "leave_type": f"{r.leave_type.name} ({r.leave_type.code})",
                "start_date": str(r.start_date),
                "end_date": str(r.end_date),
                "days": r.days_count,
                "reason": r.reason,
            }
            for r in pending
        ]
    }


def _tool_review_leave_request(ctx: ToolExecContext, args: dict) -> dict:
    req_id = str(args.get("request_id") or "").strip()
    action = str(args.get("action") or "").strip().upper()
    note = str(args.get("manager_note") or "").strip()

    if not req_id:
        return {"error": "request_id is required."}
    if action not in ("APPROVE", "REJECT"):
        return {"error": "action must be 'APPROVE' or 'REJECT'."}

    req = ctx.db.get(LeaveRequest, req_id)
    if not req:
        return {"error": f"Leave request '{req_id}' not found."}
    if req.status != LeaveRequestStatus.PENDING:
        return {"error": f"Request is already {req.status.value}."}

    # Managers may only review their direct reports unless Admin/HR
    if ctx.user.role == UserRole.MANAGER:
        if not ctx.user.employee or req.employee.manager_id != ctx.user.employee.id:
            return {"error": "Managers can only approve or reject leave requests from their direct reports."}

    balance = ctx.db.scalar(
        select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == req.employee_id, LeaveBalance.leave_type_id == req.leave_type_id)
        )
    )
    if action == "APPROVE":
        req.status = LeaveRequestStatus.APPROVED
        if balance:
            balance.pending_days = max(0.0, balance.pending_days - req.days_count)
            balance.used_days += req.days_count
    else:
        req.status = LeaveRequestStatus.REJECTED
        if balance:
            balance.pending_days = max(0.0, balance.pending_days - req.days_count)

    req.approver_id = ctx.user.employee.id if ctx.user.employee else None
    req.manager_note = note or None
    req.reviewed_at = datetime.utcnow()
    ctx.db.commit()

    log_action(
        ctx.db,
        user=ctx.user,
        action=f"{action}_LEAVE",
        resource=f"{req.employee.full_name} ({req.id})",
        success=True,
    )
    return {
        "success": True,
        "request_id": req.id,
        "employee_name": req.employee.full_name,
        "new_status": req.status.value,
        "manager_note": req.manager_note,
    }


def _tool_update_ticket_status(ctx: ToolExecContext, args: dict) -> dict:
    ref = str(args.get("ticket_code_or_id") or "").strip()
    raw_status = str(args.get("status") or "").strip().upper()
    if not ref or not raw_status:
        return {"error": "ticket_code_or_id and status are required."}

    try:
        new_status = TicketStatus(raw_status)
    except ValueError:
        return {"error": f"Invalid ticket status '{raw_status}'. Use OPEN, IN_PROGRESS, RESOLVED, or REJECTED."}

    ticket = ctx.db.scalar(select(Ticket).where(or_(Ticket.code == ref.upper(), Ticket.id == ref)))
    if not ticket:
        return {"error": f"Ticket '{ref}' not found."}

    ticket.status = new_status
    ctx.db.commit()
    log_action(ctx.db, user=ctx.user, action="UPDATE_TICKET", resource=f"{ticket.code} -> {new_status.value}", success=True)
    return {"success": True, "ticket_code": ticket.code, "status": ticket.status.value}


def _tool_post_channel_announcement(ctx: ToolExecContext, args: dict) -> dict:
    ch_name = str(args.get("channel_name") or "general").strip().lstrip("#").lower()
    content = str(args.get("content") or "").strip()
    if not content:
        return {"error": "content is required."}

    channel = ctx.db.scalar(select(Channel).where(Channel.name == ch_name))
    if not channel:
        return {"error": f"Channel '#{ch_name}' not found."}

    author_name = ctx.user.employee.full_name if ctx.user.employee else ctx.user.email
    msg = ChannelMessage(
        channel_id=channel.id,
        author_id=ctx.user.id,
        author_display_name=author_name,
        content=content,
    )
    ctx.db.add(msg)
    ctx.db.commit()
    log_action(ctx.db, user=ctx.user, action="POST_ANNOUNCEMENT", resource=f"#{ch_name}", success=True)
    return {"success": True, "channel": f"#{ch_name}", "message_id": msg.id}


# ---------------------------------------------------------------------------
# Tool Registry (Declarations + Handlers + Kind)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RegisteredTool:
    kind: str  # "read" | "action" | "rag" | "memory"
    declaration: dict[str, Any]
    handler: Callable[[ToolExecContext, dict[str, Any]], dict[str, Any]]


TOOL_REGISTRY: dict[str, RegisteredTool] = {
    "get_my_profile": RegisteredTool(
        kind="read",
        handler=_tool_get_my_profile,
        declaration={
            "name": "get_my_profile",
            "description": "Get the signed-in employee's profile: full name, role, job title, department, team, project, manager, and joining date.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_leave_balances": RegisteredTool(
        kind="read",
        handler=_tool_get_my_leave_balances,
        declaration={
            "name": "get_my_leave_balances",
            "description": "Get the employee's remaining Casual (CL), Sick (SL), Earned (EL), and Parental (PL) leave balances for 2026.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_leave_requests": RegisteredTool(
        kind="read",
        handler=_tool_get_my_leave_requests,
        declaration={
            "name": "get_my_leave_requests",
            "description": "List the employee's recent submitted leave requests (IDs, dates, leave types, statuses, manager notes).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "limit": {"type": "INTEGER", "description": "Max records to return (default 10)."},
                },
            },
        },
    ),
    "get_my_attendance": RegisteredTool(
        kind="read",
        handler=_tool_get_my_attendance,
        declaration={
            "name": "get_my_attendance",
            "description": "Check today's clock-in/clock-out status, work mode (OFFICE/REMOTE/HYBRID), and recent attendance logs.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "days": {"type": "INTEGER", "description": "Number of recent history days to include (default 7)."},
                },
            },
        },
    ),
    "get_my_payroll": RegisteredTool(
        kind="read",
        handler=_tool_get_my_payroll,
        declaration={
            "name": "get_my_payroll",
            "description": "Get the employee's monthly compensation structure (base, HRA, allowances, PF/tax deductions, net monthly) and recent payslips.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_assets": RegisteredTool(
        kind="read",
        handler=_tool_get_my_assets,
        declaration={
            "name": "get_my_assets",
            "description": "List assigned company hardware assets (laptops, YubiKeys, monitors, asset tags, serial numbers).",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_reviews": RegisteredTool(
        kind="read",
        handler=_tool_get_my_reviews,
        declaration={
            "name": "get_my_reviews",
            "description": "Retrieve the employee's performance reviews, ratings, strengths, growth areas, and goals.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_onboarding": RegisteredTool(
        kind="read",
        handler=_tool_get_my_onboarding,
        declaration={
            "name": "get_my_onboarding",
            "description": "Get onboarding completion percentage, task IDs, statuses, and recommended next tasks.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "get_my_tickets": RegisteredTool(
        kind="read",
        handler=_tool_get_my_tickets,
        declaration={
            "name": "get_my_tickets",
            "description": "List IT/HR support tickets created by this employee and their current statuses.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "lookup_org_directory": RegisteredTool(
        kind="read",
        handler=_tool_lookup_org_directory,
        declaration={
            "name": "lookup_org_directory",
            "description": "Search the company org chart / directory by employee name, department, or job title (non-sensitive public directory fields only).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "Optional name, department, or role filter; empty lists everyone."},
                },
            },
        },
    ),
    "search_knowledge_base": RegisteredTool(
        kind="rag",
        handler=_tool_search_knowledge_base,
        declaration={
            "name": "search_knowledge_base",
            "description": (
                "Search Nexora's official policy, HR, IT, Engineering, and Architecture knowledge base using Hybrid RAG (dense vectors + BM25). "
                "Always call this before answering questions about company rules, leave policy, WFH policy, VPN setup, git workflow, or service architecture."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "Focused search query about company policies, setup guides, or technical architecture."},
                },
                "required": ["query"],
            },
        },
    ),
    "search_codebase": RegisteredTool(
        kind="rag",
        handler=_tool_search_codebase,
        declaration={
            "name": "search_codebase",
            "description": "Search company code repository files and implementation snippets (e.g. JWT validation, payment webhook retry, services).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "Code symbol, feature, or keyword to find."},
                },
                "required": ["query"],
            },
        },
    ),
    "search_channel_messages": RegisteredTool(
        kind="read",
        handler=_tool_search_channel_messages,
        declaration={
            "name": "search_channel_messages",
            "description": "Search internal team channels (#general, #engineering, #devops, #hr, #payments) for recent announcements, deployments, or updates.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "Keywords to search, or empty for latest announcements."},
                },
            },
        },
    ),
    "recall_user_preferences": RegisteredTool(
        kind="memory",
        handler=_tool_recall_user_preferences,
        declaration={
            "name": "recall_user_preferences",
            "description": "Look up facts or workplace preferences previously remembered for the current user.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {"type": "STRING", "description": "Optional filter keyword; leave empty to list all saved preferences."},
                },
            },
        },
    ),
    # --- Employee Actions ---
    "apply_for_leave": RegisteredTool(
        kind="action",
        handler=_tool_apply_for_leave,
        declaration={
            "name": "apply_for_leave",
            "description": (
                "ACTION: Submit a real leave application on behalf of the employee, verifying available balance and reserving pending days."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "leave_type_code": {"type": "STRING", "description": "Leave code: CL (Casual), SL (Sick), EL (Earned), or PL (Parental)."},
                    "start_date": {"type": "STRING", "description": "Start date in YYYY-MM-DD format."},
                    "end_date": {"type": "STRING", "description": "End date in YYYY-MM-DD format (defaults to start_date for 1-day leave)."},
                    "reason": {"type": "STRING", "description": "Reason for the leave request."},
                },
                "required": ["leave_type_code", "start_date", "reason"],
            },
        },
    ),
    "cancel_my_leave_request": RegisteredTool(
        kind="action",
        handler=_tool_cancel_my_leave_request,
        declaration={
            "name": "cancel_my_leave_request",
            "description": "ACTION: Cancel a PENDING leave request submitted by the employee and restore pending leave days.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "request_id": {"type": "STRING", "description": "Specific LeaveRequest ID to cancel (if omitted, cancels the single pending request if unambiguous)."},
                },
            },
        },
    ),
    "clock_in_attendance": RegisteredTool(
        kind="action",
        handler=_tool_clock_in_attendance,
        declaration={
            "name": "clock_in_attendance",
            "description": "ACTION: Clock the employee in for today's attendance with their chosen work mode (OFFICE, REMOTE, or HYBRID).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "work_mode": {"type": "STRING", "description": "Work mode: OFFICE, REMOTE, or HYBRID (default OFFICE)."},
                    "notes": {"type": "STRING", "description": "Optional clock-in note."},
                },
            },
        },
    ),
    "clock_out_attendance": RegisteredTool(
        kind="action",
        handler=_tool_clock_out_attendance,
        declaration={
            "name": "clock_out_attendance",
            "description": "ACTION: Clock the employee out for today and calculate hours logged.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "complete_onboarding_task": RegisteredTool(
        kind="action",
        handler=_tool_complete_onboarding_task,
        declaration={
            "name": "complete_onboarding_task",
            "description": "ACTION: Update the status of one of the employee's onboarding checklist tasks (COMPLETED, IN_PROGRESS, or PENDING).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "task_id_or_title": {"type": "STRING", "description": "Task UUID or clear partial/exact title from get_my_onboarding."},
                    "status": {"type": "STRING", "description": "COMPLETED, IN_PROGRESS, or PENDING (default COMPLETED)."},
                },
                "required": ["task_id_or_title"],
            },
        },
    ),
    "create_it_ticket": RegisteredTool(
        kind="action",
        handler=_tool_create_it_ticket,
        declaration={
            "name": "create_it_ticket",
            "description": "ACTION: Create an IT or HR support ticket in the Nexora ticketing system.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING", "description": "One of: VPN_ACCESS, GITHUB_ACCESS, HARDWARE, SOFTWARE, HR_QUERY, OTHER."},
                    "subject": {"type": "STRING", "description": "Short ticket title."},
                    "description": {"type": "STRING", "description": "Details of what is needed."},
                },
                "required": ["category", "subject"],
            },
        },
    ),
    "create_access_request": RegisteredTool(
        kind="action",
        handler=_tool_create_access_request,
        declaration={
            "name": "create_access_request",
            "description": "ACTION: Create a formal system/repository/cloud access request record for approval.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "resource": {"type": "STRING", "description": "System or resource name (e.g. 'Production AWS ReadOnly', 'nexora-payments repo')."},
                    "justification": {"type": "STRING", "description": "Business justification for access."},
                },
                "required": ["resource"],
            },
        },
    ),
    "save_user_preference": RegisteredTool(
        kind="memory",
        handler=_tool_save_user_preference,
        declaration={
            "name": "save_user_preference",
            "description": "Save a persistent preference or fact about this user across future conversations (e.g. preferred work_mode=REMOTE).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "key": {"type": "STRING", "description": "Short identifier key."},
                    "value": {"type": "STRING", "description": "Fact or preference value."},
                },
                "required": ["key", "value"],
            },
        },
    ),
    # --- Manager / HR / Admin Actions ---
    "get_pending_leave_approvals": RegisteredTool(
        kind="read",
        handler=_tool_get_pending_leave_approvals,
        declaration={
            "name": "get_pending_leave_approvals",
            "description": "MANAGER/HR/ADMIN ONLY: List pending leave requests awaiting manager or HR approval.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ),
    "review_leave_request": RegisteredTool(
        kind="action",
        handler=_tool_review_leave_request,
        declaration={
            "name": "review_leave_request",
            "description": "MANAGER/HR/ADMIN ONLY ACTION: Approve or reject a pending leave request by request_id.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "request_id": {"type": "STRING", "description": "LeaveRequest ID from get_pending_leave_approvals."},
                    "action": {"type": "STRING", "description": "APPROVE or REJECT."},
                    "manager_note": {"type": "STRING", "description": "Optional note explaining the decision."},
                },
                "required": ["request_id", "action"],
            },
        },
    ),
    "update_ticket_status": RegisteredTool(
        kind="action",
        handler=_tool_update_ticket_status,
        declaration={
            "name": "update_ticket_status",
            "description": "MANAGER/HR/ADMIN ONLY ACTION: Update the status of a support ticket (OPEN, IN_PROGRESS, RESOLVED, REJECTED).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "ticket_code_or_id": {"type": "STRING", "description": "Ticket code (e.g. VPN-1001) or UUID."},
                    "status": {"type": "STRING", "description": "OPEN, IN_PROGRESS, RESOLVED, or REJECTED."},
                },
                "required": ["ticket_code_or_id", "status"],
            },
        },
    ),
    "post_channel_announcement": RegisteredTool(
        kind="action",
        handler=_tool_post_channel_announcement,
        declaration={
            "name": "post_channel_announcement",
            "description": "HR/ADMIN ONLY ACTION: Post an official announcement message to an internal company channel (#general, #hr, #engineering, #devops, #payments).",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "channel_name": {"type": "STRING", "description": "Channel name without # (e.g. general, hr, engineering)."},
                    "content": {"type": "STRING", "description": "Announcement message content."},
                },
                "required": ["channel_name", "content"],
            },
        },
    ),
}


def declarations_for_role(role: UserRole) -> list[dict[str, Any]]:
    """Return tool declarations visible to `role`."""
    decls = []
    for name, entry in TOOL_REGISTRY.items():
        allowed = ROLE_RESTRICTIONS.get(name)
        if allowed is not None and role not in allowed:
            continue
        decls.append(entry.declaration)
    return decls


def execute_tool(ctx: ToolExecContext, name: str, args: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Execute one tool with strict RBAC policy gating. Returns (result_dict, tool_kind)."""
    allowed, reason = is_allowed(name, ctx.user.role)
    if not allowed:
        return {"error": reason}, "error"

    entry = TOOL_REGISTRY.get(name)
    if not entry:
        return {"error": f"Unknown tool '{name}'."}, "error"

    try:
        res = entry.handler(ctx, args or {})
        return res, entry.kind
    except Exception as exc:
        try:
            ctx.db.rollback()
        except Exception:
            pass
        return {"error": f"Tool execution error in '{name}': {exc}"}, "error"
