"""Add board_type and board_identifier columns to companies table."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.session import get_session

def migrate():
    """Add board configuration columns to companies table."""
    with get_session() as db:
        try:
            # Check if columns already exist
            result = db.execute(text("PRAGMA table_info(companies)"))
            columns = [row[1] for row in result.fetchall()]

            # Add board_type column if it doesn't exist
            if "board_type" not in columns:
                db.execute(text("""
                    ALTER TABLE companies
                    ADD COLUMN board_type VARCHAR(50)
                """))
                print("✓ Added board_type column")
            else:
                print("ℹ board_type column already exists")

            # Add board_identifier column if it doesn't exist
            if "board_identifier" not in columns:
                db.execute(text("""
                    ALTER TABLE companies
                    ADD COLUMN board_identifier VARCHAR(255)
                """))
                print("✓ Added board_identifier column")
            else:
                print("ℹ board_identifier column already exists")

            db.commit()
            print("✓ Migration completed successfully")

        except Exception as e:
            print(f"✗ Migration failed: {e}")
            raise

if __name__ == "__main__":
    migrate()
