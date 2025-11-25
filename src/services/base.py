"""Base service class with common patterns."""

from sqlalchemy.orm import Session


class BaseService:
    """Base service with database session management.

    All service classes should inherit from this to ensure
    consistent session handling.
    """

    def __init__(self, db: Session):
        """Initialize service with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db
