from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin_or_hr
from app.database import get_db
from app.models.messaging import Channel, ChannelMessage
from app.models.org import User

router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.get("/channels")
def list_channels(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    channels = db.scalars(select(Channel).order_by(Channel.name)).all()
    return [{"id": c.id, "name": c.name, "description": c.description} for c in channels]


@router.get("/channels/{channel_id}")
def channel_messages(channel_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    channel = db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    return [
        {"id": m.id, "author": m.author_display_name, "content": m.content, "created_at": m.created_at.isoformat()}
        for m in channel.messages
    ]


@router.post("/channels/{channel_id}")
def post_message(channel_id: str, content: str, db: Session = Depends(get_db), user: User = Depends(require_admin_or_hr)):
    channel = db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    msg = ChannelMessage(
        channel_id=channel.id, author_id=user.id,
        author_display_name=user.employee.full_name if user.employee else user.email, content=content,
    )
    db.add(msg)
    db.commit()
    return {"status": "posted", "id": msg.id}
