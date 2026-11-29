import os
import sys
import time
import logging
from sqlalchemy import text, select

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("startup")

def wait_for_db():
    from app.database import engine
    logger.info("Connecting to database...")
    for i in range(1, 31):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                conn.commit()
            logger.info("Database connection established and pgvector extension verified.")
            return True
        except Exception as e:
            logger.warning(f"Database not ready yet (attempt {i}/30): {e}")
            time.sleep(2)
    logger.error("Could not connect to database after 30 attempts.")
    return False

def initialize_and_seed():
    from app.database import Base, engine, SessionLocal
    from app.models.org import User
    from app.seed import seed
    from app.seed_hrms import seed_hrms_data

    logger.info("Ensuring database tables exist...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        user_count = db.scalar(select(User).limit(1))
        if not user_count:
            logger.info("Database is empty. Running initial system & HRMS seed...")
            seed()
            seed_hrms_data()
            logger.info("Initial seed completed successfully!")
        else:
            logger.info("Database already seeded. Skipping initial data population.")
    except Exception as e:
        logger.error(f"Error during initialization/seed: {e}")
    finally:
        db.close()

def main():
    if not wait_for_db():
        sys.exit(1)

    initialize_and_seed()

    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    logger.info(f"Starting Uvicorn server on 0.0.0.0:{port}...")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, log_level="info")

if __name__ == "__main__":
    main()
