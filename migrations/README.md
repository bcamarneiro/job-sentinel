# Database Migrations

This directory contains database migration scripts for the Job Sentinel application.

## Available Migrations

### add_board_config.py
Adds `board_type` and `board_identifier` columns to the `companies` table.
These columns are required for the scraping functionality to know which job board scraper to use and what identifier (company slug) to pass to it.

```bash
python migrations/add_board_config.py
```

### add_match_fields.py
Adds `reasons` and `missing_skills` columns to the `match_scores` table.
These JSON columns provide structured information about why a job matched and what skills the candidate is missing.

```bash
python migrations/add_match_fields.py
```

### add_error_tracking.py
Adds error tracking columns to the `companies` table for better failure monitoring.
Tracks `last_error`, `last_error_at`, `error_type`, `needs_url_fix`, and `status`.

```bash
python migrations/add_error_tracking.py
```

### add_observability_tables.py ⭐ NEW
Creates three new tables for comprehensive observability and insights:

- **scraping_attempts**: Detailed scraping logs including:
  - ATS detection (which scraper was used and why)
  - Brave Search usage for finding correct URLs
  - Performance metrics (page load, parsing time)
  - Error tracking (unknown ATS, 404s, parsing errors)
  - Success/failure rates per company

- **job_quality_metrics**: Job data quality assessment including:
  - Field completeness scores
  - Tech stack extraction quality
  - Requirements classification (hard vs soft)
  - Remote eligibility inference
  - LLM parser confidence scores

- **matching_insights**: Detailed match reasoning including:
  - Skills gap analysis (what you have vs what's needed)
  - Tech stack match breakdown
  - Requirement flexibility analysis
  - Improvement suggestions (skills to learn)
  - Estimated score with improvements

```bash
python migrations/add_observability_tables.py
```

## Running Migrations

Migrations are safe to run multiple times - they check if tables/columns already exist before attempting to create them.

To run all migrations:
```bash
source venv/bin/activate
python migrations/add_board_config.py
python migrations/add_match_fields.py
python migrations/add_error_tracking.py
python migrations/add_observability_tables.py
```

## Note

These migrations are designed for SQLite. If you're using a different database, you may need to adjust the SQL syntax (particularly the PRAGMA commands for checking existing columns).
