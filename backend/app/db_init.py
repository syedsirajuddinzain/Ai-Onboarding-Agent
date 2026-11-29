import logging
from sqlalchemy import text, select

logger = logging.getLogger("db_init")

def init_database_sync():
    """Initializes database tables and seeds demo data in the background."""
    from app.database import engine, Base, SessionLocal
    from app.models.org import User
    from app.models.documents import Document
    from app.models.hrms import LeaveType
    from app.seed import seed
    from app.seed_hrms import seed_hrms_data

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

            logger.info("Database initialization and seed verification complete.")
        finally:
            db.close()
    except Exception as e:
        logger.warning(
            "Could not connect to or initialize PostgreSQL database: %s\n"
            "--> If you are deployed on Render, add the 'DATABASE_URL' environment variable in your Render settings.",
            e
        )

