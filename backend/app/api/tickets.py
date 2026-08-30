from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models.enums import TicketCategory, TicketStatus, UserRole
from app.models.tickets import Ticket
from app.models.org import User
from app.schemas.tickets import TicketCreate, TicketOut, TicketUpdate
from app.services.audit import log_action

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


def _to_out(t: Ticket) -> TicketOut:
    return TicketOut(
        id=t.id, code=t.code, employee_id=t.employee_id, employee_name=t.employee.full_name if t.employee else None,
        category=t.category.value, subject=t.subject, description=t.description, status=t.status.value,
        created_via_agent=t.created_via_agent, created_at=t.created_at, updated_at=t.updated_at,
    )


@router.get("", response_model=list[TicketOut])
def list_tickets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = select(Ticket)
    if user.role == UserRole.EMPLOYEE:
        if not user.employee:
            return []
        query = query.where(Ticket.employee_id == user.employee.id)
    tickets = db.scalars(query.order_by(Ticket.created_at.desc())).all()
    return [_to_out(t) for t in tickets]


@router.post("", response_model=TicketOut)
def create_ticket_endpoint(payload: TicketCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.employee:
        raise HTTPException(status_code=400, detail="No employee profile linked to this account")
    try:
        category = TicketCategory(payload.category)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid category '{payload.category}'")

    import random
    ticket = Ticket(
        code=f"{category.value.split('_')[0][:4].upper()}-{random.randint(1000, 9999)}",
        employee_id=user.employee.id, category=category, subject=payload.subject,
        description=payload.description, status=TicketStatus.OPEN, created_via_agent=False,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    log_action(db, user=user, action="CREATE_TICKET", resource=ticket.code, success=True)
    return _to_out(ticket)


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(ticket_id: str, payload: TicketUpdate, db: Session = Depends(get_db), staff: User = Depends(require_roles(UserRole.ADMIN, UserRole.HR, UserRole.MANAGER))):
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    try:
        ticket.status = TicketStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status '{payload.status}'")
    db.commit()
    db.refresh(ticket)
    log_action(db, user=staff, action="UPDATE_TICKET", resource=ticket.code, success=True)
    return _to_out(ticket)
