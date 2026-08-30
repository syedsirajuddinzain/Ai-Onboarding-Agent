"""Tool: search_messages -- searches the seeded internal channel messages."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.messaging import ChannelMessage, Channel


def search_messages(db: Session, query: str) -> dict:
    query_terms = [t.lower() for t in query.split() if len(t) > 2]
    results = []
    stmt = select(ChannelMessage, Channel).join(Channel, ChannelMessage.channel_id == Channel.id)
    for msg, channel in db.execute(stmt).all():
        lowered = msg.content.lower()
        score = sum(lowered.count(term) for term in query_terms)
        if score > 0:
            results.append(
                {
                    "channel": f"#{channel.name}",
                    "author": msg.author_display_name,
                    "content": msg.content,
                    "posted_at": msg.created_at.isoformat(),
                    "score": score,
                }
            )
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"results": results[:5]}
