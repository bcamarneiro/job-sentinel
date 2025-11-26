"""Add fields for 3-phase architecture with caching.

Phase 1: Company scraping with skip logic
Phase 2: Job detail scraping with hash-based change detection
Phase 3: Matching with rematch logic
"""

from datetime import datetime, timedelta
from sqlalchemy import text
from src.database.session import get_session

def add_phase_fields():
    """Add fields needed for 3-phase architecture."""

    with get_session() as db:
        print("Adding fields for 3-phase architecture...")

        # Add content_hash to job_postings for change detection
        try:
            db.execute(text("""
                ALTER TABLE job_postings
                ADD COLUMN content_hash VARCHAR(64)
            """))
            print("✓ Added content_hash to job_postings")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("  content_hash already exists in job_postings")
            else:
                print(f"  Error adding content_hash: {e}")

        # Add last_content_changed to track when job content actually changed
        try:
            db.execute(text("""
                ALTER TABLE job_postings
                ADD COLUMN last_content_changed DATETIME
            """))
            print("✓ Added last_content_changed to job_postings")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("  last_content_changed already exists in job_postings")
            else:
                print(f"  Error adding last_content_changed: {e}")

        # Add needs_rematch flag for jobs that need rematching
        try:
            db.execute(text("""
                ALTER TABLE job_postings
                ADD COLUMN needs_rematch BOOLEAN DEFAULT 1
            """))
            print("✓ Added needs_rematch to job_postings")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("  needs_rematch already exists in job_postings")
            else:
                print(f"  Error adding needs_rematch: {e}")

        # Add last_successful_scrape to companies for better skip logic
        try:
            db.execute(text("""
                ALTER TABLE companies
                ADD COLUMN last_successful_scrape DATETIME
            """))
            print("✓ Added last_successful_scrape to companies")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("  last_successful_scrape already exists in companies")
            else:
                print(f"  Error adding last_successful_scrape: {e}")

        # Add consecutive_success_count for adaptive frequency
        try:
            db.execute(text("""
                ALTER TABLE companies
                ADD COLUMN consecutive_success_count INTEGER DEFAULT 0
            """))
            print("✓ Added consecutive_success_count to companies")
        except Exception as e:
            if "duplicate column" in str(e).lower():
                print("  consecutive_success_count already exists in companies")
            else:
                print(f"  Error adding consecutive_success_count: {e}")

        db.commit()
        print("\n✓ Migration completed successfully!")

        # Set default values for existing records
        print("\nSetting default values for existing records...")

        # Mark all existing jobs as needing rematch
        result = db.execute(text("""
            UPDATE job_postings
            SET needs_rematch = 1
            WHERE needs_rematch IS NULL
        """))
        print(f"  Marked {result.rowcount} existing jobs as needs_rematch")

        # Set last_successful_scrape = last_scraped_at for companies with recent scrapes
        result = db.execute(text("""
            UPDATE companies
            SET last_successful_scrape = last_scraped_at
            WHERE last_scraped_at IS NOT NULL
              AND last_successful_scrape IS NULL
              AND status = 'active'
        """))
        print(f"  Set last_successful_scrape for {result.rowcount} companies")

        # Set consecutive_success_count based on recent scraping history
        result = db.execute(text("""
            UPDATE companies
            SET consecutive_success_count = 0
            WHERE consecutive_success_count IS NULL
        """))
        print(f"  Initialized consecutive_success_count for {result.rowcount} companies")

        db.commit()
        print("\n✓ All done!")

if __name__ == "__main__":
    add_phase_fields()
