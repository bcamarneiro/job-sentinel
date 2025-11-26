"""Add reasons and missing_skills columns to match_scores table."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.session import get_session

def migrate():
    """Add reasons and missing_skills columns to match_scores table."""
    with get_session() as db:
        try:
            # Check if columns already exist
            result = db.execute(text("PRAGMA table_info(match_scores)"))
            columns = [row[1] for row in result.fetchall()]

            # Add reasons column if it doesn't exist
            if "reasons" not in columns:
                db.execute(text("""
                    ALTER TABLE match_scores
                    ADD COLUMN reasons JSON
                """))
                print("✓ Added reasons column")
            else:
                print("ℹ reasons column already exists")

            # Add missing_skills column if it doesn't exist
            if "missing_skills" not in columns:
                db.execute(text("""
                    ALTER TABLE match_scores
                    ADD COLUMN missing_skills JSON
                """))
                print("✓ Added missing_skills column")
            else:
                print("ℹ missing_skills column already exists")

            db.commit()
            print("✓ Migration completed successfully")

        except Exception as e:
            print(f"✗ Migration failed: {e}")
            raise

if __name__ == "__main__":
    migrate()
