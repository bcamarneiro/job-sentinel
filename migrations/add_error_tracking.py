"""Add error tracking columns to companies table."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.session import get_session


def migrate():
    """Add error tracking columns to companies table."""
    with get_session() as db:
        try:
            # Check if columns already exist
            result = db.execute(text("PRAGMA table_info(companies)"))
            columns = [row[1] for row in result.fetchall()]

            # Add last_error column if it doesn't exist
            if "last_error" not in columns:
                db.execute(
                    text(
                        """
                    ALTER TABLE companies
                    ADD COLUMN last_error TEXT
                """
                    )
                )
                print("✓ Added last_error column")
            else:
                print("ℹ last_error column already exists")

            # Add last_error_at column if it doesn't exist
            if "last_error_at" not in columns:
                db.execute(
                    text(
                        """
                    ALTER TABLE companies
                    ADD COLUMN last_error_at DATETIME
                """
                    )
                )
                print("✓ Added last_error_at column")
            else:
                print("ℹ last_error_at column already exists")

            # Add error_type column if it doesn't exist
            if "error_type" not in columns:
                db.execute(
                    text(
                        """
                    ALTER TABLE companies
                    ADD COLUMN error_type VARCHAR(50)
                """
                    )
                )
                print("✓ Added error_type column")
            else:
                print("ℹ error_type column already exists")

            # Add needs_url_fix column if it doesn't exist
            if "needs_url_fix" not in columns:
                db.execute(
                    text(
                        """
                    ALTER TABLE companies
                    ADD COLUMN needs_url_fix BOOLEAN DEFAULT 0
                """
                    )
                )
                print("✓ Added needs_url_fix column")
            else:
                print("ℹ needs_url_fix column already exists")

            # Add status column if it doesn't exist
            if "status" not in columns:
                db.execute(
                    text(
                        """
                    ALTER TABLE companies
                    ADD COLUMN status VARCHAR(20) DEFAULT 'active'
                """
                    )
                )
                print("✓ Added status column")
            else:
                print("ℹ status column already exists")

            db.commit()
            print("✓ Migration completed successfully")

        except Exception as e:
            print(f"✗ Migration failed: {e}")
            raise


if __name__ == "__main__":
    migrate()
