"""
Database configuration and session management.
Uses PostgreSQL with pgvector extension for vector similarity search.
"""
import os
from typing import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool


# PostgreSQL connection URL with psycopg3 (modern async-compatible driver)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/wardrobe"
)

# Engine configuration with connection pooling
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,  # Number of connections to maintain
    max_overflow=20,  # Additional connections when pool is exhausted
    pool_pre_ping=True,  # Verify connections before using
    pool_recycle=3600,  # Recycle connections after 1 hour
    echo=os.getenv("SQL_ECHO", "false").lower() == "true",  # Debug logging
)


# Session factory
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,  # Prevent lazy loading issues
)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency function for FastAPI to provide database sessions.
    Ensures session is properly closed after request.
    
    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db. close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """
    Context manager for database sessions outside FastAPI.
    
    Usage:
        with get_db_context() as db:
            # use db
    
    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
    except Exception: 
        db.rollback()
        raise
    finally:
        db.close()


# Event listener to enable pgvector extension on new connections
@event.listens_for(engine, "connect")
def receive_connect(dbapi_conn, connection_record):
    """Ensure pgvector extension is available on connection."""
    with dbapi_conn.cursor() as cursor:
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
        dbapi_conn.commit()