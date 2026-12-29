import logging
import threading
from sqlalchemy import text, select

logger = logging.getLogger("db_init")
_init_lock = threading.Lock()
_last_error: str = ""

def _reconcile_embeddings_if_needed(db):
    """If the container switched embedding backends (e.g. Render 512MB lightweight mode),
    re-embed active current chunks cleanly so dense cosine distances stay aligned."""
    from app.models.brain import BrainConfig
    from app.models.documents import DocumentVersion, DocumentChunk
    from app.rag.embeddings import get_embedding_provider, expected_embedding_signature

    sig = expected_embedding_signature()
    cfg = db.get(BrainConfig, "default")
    if not cfg:
        cfg = BrainConfig(id="default", embedding_signature=sig)
        db.add(cfg)
        db.commit()
        return

    if cfg.gemini_model == "gemini-2.5-flash" and not cfg.gemini_api_key:
        cfg.gemini_model = "gemini-3.1-flash-lite"
        db.commit()

    if not cfg.embedding_signature or cfg.embedding_signature == sig:
        if not cfg.embedding_signature:
            cfg.embedding_signature = sig
            db.commit()
        return

    chunks = db.scalars(
        select(DocumentChunk)
        .join(DocumentVersion, DocumentChunk.version_id == DocumentVersion.id)
        .where(DocumentVersion.is_current.is_(True))
    ).all()
    if chunks:
        logger.info("Re-aligning %d active document chunk embeddings to '%s'...", len(chunks), sig)
        embedder = get_embedding_provider()
        vectors = embedder.embed([c.content for c in chunks])
        for chunk, vec in zip(chunks, vectors):
            chunk.embedding = vec
    cfg.embedding_signature = sig
    db.commit()


def init_database_sync():
    """Initializes database tables and seeds demo data safely under a lock."""
    global _last_error
    from app.database import engine, Base, SessionLocal
    from app.models.org import User
    from app.models.documents import Document
    from app.models.hrms import LeaveType
    from app.seed import seed
    from app.seed_hrms import seed_hrms_data

    with _init_lock:
        logger.info("Attempting database connection and pgvector check...")
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                try:
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                    conn.commit()
                    logger.info("pgvector extension verified.")
                except Exception as ext_err:
                    logger.warning("Could not auto-create vector extension (may already exist or need admin): %s", ext_err)

            logger.info("Ensuring database tables exist...")
            Base.metadata.create_all(bind=engine)

            db = SessionLocal()
            try:
                has_users = db.scalar(select(User).limit(1))
                has_docs = db.scalar(select(Document).limit(1))
                has_hrms = db.scalar(select(LeaveType).limit(1))

                logger.info("Database check: has_users=%s, has_docs=%s, has_hrms=%s", bool(has_users), bool(has_docs), bool(has_hrms))

                if not has_users or not has_docs:
                    logger.info("Seeding core demo employees and documents (idempotent)...")
                    seed()
                else:
                    logger.info("Users and documents already present in database.")

                if not has_hrms:
                    logger.info("Seeding HRMS data (leaves, attendance, payroll, assets)...")
                    seed_hrms_data()
                else:
                    logger.info("HRMS data already present in database.")

                _reconcile_embeddings_if_needed(db)
                _last_error = ""
                logger.info("Database initialization and seed verification complete.")
            finally:
                db.close()
        except Exception as e:
            _last_error = str(e)
            logger.warning(
                "Could not connect to or initialize PostgreSQL database: %s\n"
                "--> If you are deployed on Render, add the 'DATABASE_URL' environment variable in your Render settings.",
                e
            )

