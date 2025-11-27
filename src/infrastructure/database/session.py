"""Database session management."""

from contextlib import contextmanager
from typing import Generator
import time

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from src.config import settings

# SQLite-specific configuration for concurrent access
sqlite_args = {}
if "sqlite" in settings.database_url:
    sqlite_args = {
        "check_same_thread": False,
        "timeout": 30.0,  # Wait up to 30 seconds for locks
    }

# Create engine with connection pooling for concurrent access
engine = create_engine(
    settings.database_url,
    echo=settings.log_level == "DEBUG",
    connect_args=sqlite_args,
    pool_size=20,  # Maximum number of persistent connections
    max_overflow=30,  # Additional connections when pool is exhausted
    pool_timeout=60,  # Wait up to 60 seconds for a connection
    pool_recycle=3600,  # Recycle connections after 1 hour
    pool_pre_ping=True,  # Verify connections before using them
)

# Enable WAL mode for SQLite to improve concurrent access
if "sqlite" in settings.database_url:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")  # 30 seconds
        cursor.close()

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get database session with proper context management and retry logic.

    This is the recommended way to get a database session.
    Automatically handles commits and rollbacks, with retry on database locks.

    Usage:
        with get_session() as db:
            # database operations
            # auto-commits on success, auto-rollbacks on exception
    """
    session = SessionLocal()
    max_retries = 3
    retry_delay = 0.1  # Start with 100ms

    try:
        yield session

        # Commit with retry logic for database locks
        for attempt in range(max_retries):
            try:
                session.commit()
                break
            except Exception as e:
                if attempt < max_retries - 1 and "database is locked" in str(e).lower():
                    session.rollback()
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    raise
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
    """Initialize database tables using Alembic migrations.

    This function runs all pending Alembic migrations to bring the database
    schema up to date. If the database is brand new, it will create all tables.

    Note: This replaces the old approach of using Base.metadata.create_all()
    which didn't provide migration tracking or versioning.
    """
    from alembic import command
    from alembic.config import Config
    import os

    # Get the project root directory (where alembic.ini is located)
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    alembic_cfg = Config(os.path.join(project_root, "alembic.ini"))

    # Run migrations to head (latest version)
    command.upgrade(alembic_cfg, "head")
