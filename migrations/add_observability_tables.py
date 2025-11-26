"""Add observability tables for scraping and matching insights."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from src.database.session import get_session


def migrate():
    """Create new observability tables for detailed scraping and matching tracking."""
    with get_session() as db:
        try:
            # Check if tables already exist
            result = db.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
            existing_tables = [row[0] for row in result.fetchall()]

            # Create scraping_attempts table
            if "scraping_attempts" not in existing_tables:
                db.execute(
                    text(
                        """
                    CREATE TABLE scraping_attempts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        company_id INTEGER NOT NULL,
                        started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        completed_at DATETIME,
                        duration_seconds FLOAT,

                        -- ATS detection and scraper selection
                        detected_ats VARCHAR(50),
                        scraper_used VARCHAR(50) NOT NULL,
                        detection_method VARCHAR(50),
                        detection_confidence FLOAT,

                        -- URL and search
                        target_url VARCHAR(1000) NOT NULL,
                        used_brave_search BOOLEAN DEFAULT 0,
                        brave_search_query VARCHAR(500),
                        brave_search_found_url VARCHAR(1000),
                        brave_search_successful BOOLEAN,

                        -- Results
                        success BOOLEAN NOT NULL,
                        jobs_found INTEGER DEFAULT 0,
                        jobs_created INTEGER DEFAULT 0,
                        jobs_updated INTEGER DEFAULT 0,

                        -- Error handling
                        error_type VARCHAR(50),
                        error_message TEXT,
                        http_status_code INTEGER,

                        -- Unknown ATS tracking
                        is_unknown_ats BOOLEAN DEFAULT 0,
                        unknown_ats_indicators TEXT,

                        -- Performance metrics
                        page_load_time_seconds FLOAT,
                        parsing_time_seconds FLOAT,

                        -- Additional context
                        context_data TEXT,

                        FOREIGN KEY (company_id) REFERENCES companies(id)
                    )
                """
                    )
                )
                # Create indexes
                db.execute(
                    text("CREATE INDEX idx_scraping_attempts_company ON scraping_attempts(company_id)")
                )
                db.execute(
                    text("CREATE INDEX idx_scraping_attempts_started ON scraping_attempts(started_at)")
                )
                db.execute(
                    text("CREATE INDEX idx_scraping_attempts_success ON scraping_attempts(success)")
                )
                db.execute(
                    text("CREATE INDEX idx_scraping_attempts_error_type ON scraping_attempts(error_type)")
                )
                db.execute(
                    text("CREATE INDEX idx_scraping_attempts_unknown_ats ON scraping_attempts(is_unknown_ats)")
                )
                print("✓ Created scraping_attempts table with indexes")
            else:
                print("ℹ scraping_attempts table already exists")

            # Create job_quality_metrics table
            if "job_quality_metrics" not in existing_tables:
                db.execute(
                    text(
                        """
                    CREATE TABLE job_quality_metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        job_id INTEGER NOT NULL UNIQUE,
                        scraping_attempt_id INTEGER,

                        -- Overall quality
                        overall_quality_score FLOAT NOT NULL,

                        -- Field completeness
                        has_description BOOLEAN NOT NULL,
                        has_requirements BOOLEAN NOT NULL,
                        has_nice_to_have BOOLEAN NOT NULL,
                        has_salary BOOLEAN NOT NULL,
                        has_location BOOLEAN NOT NULL,
                        has_remote_policy BOOLEAN NOT NULL,
                        has_tech_stack BOOLEAN NOT NULL,

                        -- Content quality
                        description_quality FLOAT,
                        requirements_quality FLOAT,

                        -- Tech stack
                        tech_stack_count INTEGER DEFAULT 0,
                        primary_tech_stack TEXT,
                        tech_stack_confidence FLOAT,

                        -- Requirements analysis
                        requirements_count INTEGER DEFAULT 0,
                        hard_requirements TEXT,
                        soft_requirements TEXT,
                        requirement_flexibility_score FLOAT,

                        -- Remote work analysis
                        remote_eligible BOOLEAN,
                        accepts_international BOOLEAN,
                        location_restrictions TEXT,
                        remote_confidence FLOAT,

                        -- LLM metadata
                        llm_parser_used VARCHAR(50),
                        llm_confidence_score FLOAT,
                        parsing_errors TEXT,

                        -- Timestamps
                        analyzed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        last_updated DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

                        FOREIGN KEY (job_id) REFERENCES job_postings(id),
                        FOREIGN KEY (scraping_attempt_id) REFERENCES scraping_attempts(id)
                    )
                """
                    )
                )
                # Create indexes
                db.execute(
                    text("CREATE UNIQUE INDEX idx_job_quality_job ON job_quality_metrics(job_id)")
                )
                db.execute(
                    text("CREATE INDEX idx_job_quality_attempt ON job_quality_metrics(scraping_attempt_id)")
                )
                print("✓ Created job_quality_metrics table with indexes")
            else:
                print("ℹ job_quality_metrics table already exists")

            # Create matching_insights table
            if "matching_insights" not in existing_tables:
                db.execute(
                    text(
                        """
                    CREATE TABLE matching_insights (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        match_score_id INTEGER NOT NULL UNIQUE,
                        job_id INTEGER NOT NULL,
                        user_profile_version INTEGER NOT NULL,

                        -- Job information completeness
                        job_info_complete BOOLEAN NOT NULL,
                        missing_job_fields TEXT,
                        job_quality_score FLOAT,

                        -- Primary tech stack match
                        primary_tech_stack TEXT,
                        tech_stack_match_score FLOAT NOT NULL,
                        matched_technologies TEXT,
                        missing_technologies TEXT,

                        -- Skills gap analysis
                        matched_skills TEXT NOT NULL,
                        missing_skills TEXT NOT NULL,
                        transferable_skills TEXT,
                        skill_gap_severity FLOAT,

                        -- Requirement flexibility
                        hard_requirements_met INTEGER DEFAULT 0,
                        hard_requirements_total INTEGER DEFAULT 0,
                        soft_requirements_met INTEGER DEFAULT 0,
                        soft_requirements_total INTEGER DEFAULT 0,
                        flexibility_advantage FLOAT,

                        -- Match quality
                        is_strong_match BOOLEAN DEFAULT 0,
                        is_dealbreaker BOOLEAN DEFAULT 0,
                        dealbreaker_reasons TEXT,

                        -- Improvement suggestions
                        skills_to_learn TEXT,
                        profile_improvements TEXT,
                        estimated_score_with_improvements FLOAT,

                        -- Recommendation
                        recommendation VARCHAR(20) NOT NULL,
                        recommendation_reasoning TEXT,

                        -- LLM metadata
                        llm_matcher_used VARCHAR(50),
                        llm_confidence FLOAT,
                        matching_duration_seconds FLOAT,

                        -- Timestamps
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

                        FOREIGN KEY (match_score_id) REFERENCES match_scores(id),
                        FOREIGN KEY (job_id) REFERENCES job_postings(id)
                    )
                """
                    )
                )
                # Create indexes
                db.execute(
                    text("CREATE UNIQUE INDEX idx_matching_insights_match ON matching_insights(match_score_id)")
                )
                db.execute(
                    text("CREATE INDEX idx_matching_insights_job ON matching_insights(job_id)")
                )
                print("✓ Created matching_insights table with indexes")
            else:
                print("ℹ matching_insights table already exists")

            db.commit()
            print("\n✓ Observability tables migration completed successfully")
            print("\n📊 New tables added:")
            print("  - scraping_attempts: Detailed scraping logs with ATS detection")
            print("  - job_quality_metrics: Job data quality and completeness tracking")
            print("  - matching_insights: Detailed match reasoning and improvement suggestions")

        except Exception as e:
            print(f"\n✗ Migration failed: {e}")
            db.rollback()
            raise


if __name__ == "__main__":
    migrate()
