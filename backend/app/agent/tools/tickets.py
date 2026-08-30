"""Tools: create_ticket, create_access_request (CONTROLLED sensitivity)."""
import random

from sqlalchemy.orm import Session

from app.models.tickets import Ticket, AccessRequest
from app.models.enums import TicketCategory, TicketStatus, AccessRequestStatus
from app.models.org import User
from app.services.audit import log_action


def _generate_code(category: TicketCategory) -> str:
    prefix = category.value.split("_")[0][:4].upper()
    return f"{prefix}-{random.randint(1000, 9999)}"


def create_ticket(db: Session, user: User, *, category: TicketCategory, subject: str, description: str = "") -> dict:
    emp = user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    ticket = Ticket(
        code=_generate_code(category),
        employee_id=emp.id,
        category=category,
        subject=subject,
        description=description,
        status=TicketStatus.OPEN,
        created_via_agent=True,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    log_action(db, user=user, action="CREATE_TICKET", resource=f"Ticket {ticket.code}", success=True)

    return {"ticket_code": ticket.code, "status": ticket.status.value, "category": ticket.category.value}


def create_access_request(db: Session, user: User, *, resource: str, justification: str = "") -> dict:
    emp = user.employee
    if not emp:
        return {"error": "No employee profile linked to this account."}

    req = AccessRequest(employee_id=emp.id, resource=resource, justification=justification)
    db.add(req)
    db.commit()
    db.refresh(req)

    log_action(db, user=user, action="CREATE_ACCESS_REQUEST", resource=resource, success=True)

    return {"access_request_id": req.id, "resource": req.resource, "status": req.status.value}
