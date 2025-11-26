"""Database session management."""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import settings

# Create engine with connection pooling for concurrent access
engine = create_engine(
    settings.database_url,
    echo=settings.log_level == "DEBUG",
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
    pool_size=20,  # Maximum number of persistent connections
    max_overflow=30,  # Additional connections when pool is exhausted
    pool_timeout=60,  # Wait up to 60 seconds for a connection
    pool_recycle=3600,  # Recycle connections after 1 hour
    pool_pre_ping=True,  # Verify connections before using them
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get database session with proper context management.

    This is the recommended way to get a database session.
    Automatically handles commits and rollbacks.

    Usage:
        with get_session() as db:
            # database operations
            # auto-commits on success, auto-rollbacks on exception
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """Get database session (generator for dependency injection).

    This is for FastAPI dependency injection compatibility.
    For direct usage, prefer get_session() instead.

    Usage (FastAPI):
        def endpoint(db: Session = Depends(get_db)):
            # use db
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database tables."""
    from .models import Base

    Base.metadata.create_all(bind=engine)
