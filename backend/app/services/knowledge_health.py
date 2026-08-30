"""
Knowledge Health (Sections 27-30). All numbers here are computed live from
the database each time this is called -- nothing is precomputed/hardcoded.
"""
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.conversations import Message
from app.models.documents import Document, DocumentVersion
from app.models.knowledge import DocumentConflict, KnowledgeGap

settings = get_settings()

# Numeric-notice-period style statements, e.g. "3 days in advance",
# "5 business days notice". A lightweight, explainable contradiction
# detector: same topic phrase, different numbers -> flag it. This is
# intentionally a heuristic (Section 29 explicitly says it doesn't need
# to be perfect) rather than a black-box LLM judgment, so it's auditable.
# Preceding-context capture: anything except digits/newlines, so markdown
# punctuation (**, quotes, etc.) doesn't truncate the topic phrase --
# _keywords() below strips non-alpha content anyway.
_NOTICE_PATTERN = re.compile(r"([^\d\n]{3,80})\b(\d+)\s*(day|days|business day|business days|hour|hours)\b", re.I)


def compute_staleness(db: Session) -> dict:
    threshold = datetime.utcnow() - timedelta(days=settings.STALE_DOCUMENT_DAYS)
    docs = list(db.scalars(select(Document)))

    total = len(docs)
    stale = 0
    missing_owner = 0
    current_count = 0
    stale_list = []

    for d in docs:
        if not d.owner_id:
            missing_owner += 1
        version = d.current_version
        if version:
            current_count += 1
            if version.updated_at < threshold:
                stale += 1
                stale_list.append({
                    "document_id": d.id,
                    "title": d.title,
                    "last_updated": version.updated_at.isoformat(),
                    "days_old": (datetime.utcnow() - version.updated_at).days,
                })

    return {
        "total_documents": total,
        "current": current_count,
        "potentially_stale": stale,
        "missing_owner": missing_owner,
        "stale_threshold_days": settings.STALE_DOCUMENT_DAYS,
        "stale_documents": stale_list,
    }


_STOPWORDS = {"a", "an", "the", "is", "are", "at", "to", "of", "in", "on", "for",
              "with", "as", "least", "have", "has", "be", "been", "expected",
              "within", "general", "rule", "must", "through", "off", "following"}


def _keywords(phrase: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", phrase.lower()) if w not in _STOPWORDS and len(w) > 2}


def detect_conflicts(db: Session, *, persist: bool = True) -> list[dict]:
    """Extracts "<topic> <number> <unit>" style statements from every
    *current* document version and flags pairs across different documents
    that describe the same real-world topic with a different number.

    "Same topic" is judged by shared non-stopword keywords between the
    phrases immediately preceding each number (e.g. "leave requests
    submitted with" and "leave request notice period" both share
    "leave"/"request") rather than requiring the exact same phrase --
    two policies rarely word a rule identically even when they're about
    the same thing."""
    docs = list(db.scalars(select(Document)))
    entries = []  # (document, number, unit, matched_text, keyword_set)

    for d in docs:
        version = d.current_version
        if not version or not version.raw_text:
            continue
        for match in _NOTICE_PATTERN.finditer(version.raw_text):
            topic_phrase = re.sub(r"\s+", " ", match.group(1).strip())
            kws = _keywords(topic_phrase)
            if not kws:
                continue
            entries.append((d, match.group(2), match.group(3).lower(), match.group(0), kws))

    conflicts = []
    seen_pairs = set()
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            doc_a, num_a, unit_a, text_a, kws_a = entries[i]
            doc_b, num_b, unit_b, text_b, kws_b = entries[j]
            if doc_a.id == doc_b.id or num_a == num_b:
                continue
            if not (kws_a & kws_b):  # no shared keyword -> not the same topic
                continue
            pair_key = tuple(sorted([doc_a.id, doc_b.id])) + (text_a, text_b)
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            topic_label = " / ".join(sorted(kws_a & kws_b))
            conflicts.append({
                "topic": topic_label,
                "document_a": doc_a.title,
                "document_a_id": doc_a.id,
                "snippet_a": text_a,
                "document_b": doc_b.title,
                "document_b_id": doc_b.id,
                "snippet_b": text_b,
            })

    if persist:
        # Replace prior unresolved auto-detected conflicts with the fresh set.
        db.query(DocumentConflict).filter(DocumentConflict.resolved.is_(False)).delete()
        for c in conflicts:
            db.add(DocumentConflict(
                topic=c["topic"], document_a_id=c["document_a_id"], document_b_id=c["document_b_id"],
                snippet_a=c["snippet_a"], snippet_b=c["snippet_b"],
            ))
        db.commit()

    return conflicts


def detect_documentation_gaps(db: Session, *, persist: bool = True, min_questions: int = 3) -> list[dict]:
    """Groups low-confidence assistant answers by a simple topic key (first
    few words of the question they answered) and flags topics asked about
    repeatedly with poor retrieval confidence -- a real signal, built from
    stored conversation data, that documentation is missing (Section 30)."""
    assistant_msgs = list(db.scalars(select(Message).where(Message.role == "assistant")))

    topic_confidences: dict[str, list[float]] = defaultdict(list)
    for m in assistant_msgs:
        if m.confidence is None or m.confidence >= settings.RETRIEVAL_MIN_SIMILARITY:
            continue
        # Use the conversation's first user message as a topic proxy.
        conv = m.conversation
        first_user_msg = next((x for x in conv.messages if x.role == "user"), None)
        if not first_user_msg:
            continue
        topic_key = " ".join(first_user_msg.content.split()[:5]).lower()
        topic_confidences[topic_key].append(m.confidence)

    gaps = []
    for topic, confidences in topic_confidences.items():
        if len(confidences) < min_questions:
            continue
        gaps.append({
            "topic": topic,
            "question_count": len(confidences),
            "avg_confidence": round(sum(confidences) / len(confidences), 2),
        })
    gaps.sort(key=lambda g: g["question_count"], reverse=True)

    if persist:
        db.query(KnowledgeGap).delete()
        for g in gaps:
            db.add(KnowledgeGap(topic=g["topic"], question_count=g["question_count"], avg_confidence=g["avg_confidence"]))
        db.commit()

    return gaps


def knowledge_health_summary(db: Session) -> dict:
    staleness = compute_staleness(db)
    conflicts = detect_conflicts(db)
    gaps = detect_documentation_gaps(db)
    return {
        "documents": staleness["total_documents"],
        "current": staleness["current"],
        "potentially_stale": staleness["potentially_stale"],
        "conflicts": len(conflicts),
        "missing_owner": staleness["missing_owner"],
        "stale_documents": staleness["stale_documents"],
        "conflict_details": conflicts,
        "documentation_gaps": gaps,
    }
