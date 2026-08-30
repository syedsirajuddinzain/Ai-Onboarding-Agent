"""Shared SQLAlchemy session factory used across all Nexora services."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine("postgresql://nexora:***@db.internal:5432/nexora")
SessionLocal = sessionmaker(bind=engine)
