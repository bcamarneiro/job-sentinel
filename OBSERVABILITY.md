# Observability System

This document describes the comprehensive observability system added to Job Sentinel for tracking scraping operations, job quality, and matching insights.

## Overview

The observability system provides detailed tracking and insights across three key areas:

1. **Scraping Attempts** - Detailed logs of scraping operations
2. **Job Quality Metrics** - Assessment of scraped job data completeness and quality
3. **Matching Insights** - Detailed analysis of job matches with improvement suggestions

## Database Schema

### ScrapingAttempt Table

Tracks every scraping attempt with detailed metadata:

**Timing & Performance:**
- `started_at`, `completed_at`, `duration_seconds`
- `page_load_time_seconds`, `parsing_time_seconds`

**ATS Detection:**
- `detected_ats` - Which ATS was detected (greenhouse, lever, etc.)
- `scraper_used` - Which scraper was actually used
- `detection_method` - How the ATS was detected (url_pattern, llm, manual)
- `detection_confidence` - Confidence score (0-1)

**URL & Search:**
- `target_url` - URL that was scraped
- `used_brave_search` - Whether Brave Search was used
- `brave_search_query`, `brave_search_found_url`, `brave_search_successful`

**Results:**
- `success` - Overall success/failure
- `jobs_found`, `jobs_created`, `jobs_updated` - Result counts

**Error Tracking:**
- `error_type`, `error_message`, `http_status_code`
- `is_unknown_ats`, `unknown_ats_indicators` - For unknown ATS detection

**Additional Data:**
- `context_data` - JSON field for additional context

### JobQualityMetrics Table

Assesses the quality and completeness of scraped job data:

**Overall Quality:**
- `overall_quality_score` - 0-100 score based on completeness

**Field Completeness:**
- `has_description`, `has_requirements`, `has_nice_to_have`
- `has_salary`, `has_location`, `has_remote_policy`, `has_tech_stack`

**Content Quality:**
- `description_quality`, `requirements_quality` - 0-100 scores based on content length

**Tech Stack:**
- `tech_stack_count` - Number of technologies identified
- `primary_tech_stack` - JSON with top technologies
- `tech_stack_confidence` - Confidence score (0-1)

**Requirements Analysis:**
- `requirements_count` - Total requirements
- `hard_requirements`, `soft_requirements` - JSON with categorized requirements
- `requirement_flexibility_score` - How flexible requirements are (0-100)

**Remote Work:**
- `remote_eligible`, `accepts_international`
- `location_restrictions` - JSON with location constraints
- `remote_confidence` - Confidence score (0-1)

**LLM Metadata:**
- `llm_parser_used` - Which LLM parser was used
- `llm_confidence_score` - LLM's confidence (0-1)
- `parsing_errors` - JSON with any parsing issues

### MatchingInsights Table

Provides detailed analysis of job matches:

**Job Completeness:**
- `job_info_complete` - Whether job has complete info
- `missing_job_fields` - JSON with missing fields
- `job_quality_score` - Reference to quality metrics

**Tech Stack Match:**
- `primary_tech_stack` - JSON with main technologies
- `tech_stack_match_score` - Match percentage (0-100)
- `matched_technologies`, `missing_technologies` - JSON with details

**Skills Gap Analysis:**
- `matched_skills` - JSON with skills you have
- `missing_skills` - JSON with skills you don't have
- `transferable_skills` - JSON with related skills
- `skill_gap_severity` - How severe the gap is (0-100)

**Requirements Flexibility:**
- `hard_requirements_met/total` - Critical requirements you meet
- `soft_requirements_met/total` - Nice-to-have requirements you meet
- `flexibility_advantage` - Score indicating flexibility benefit

**Match Quality:**
- `is_strong_match` - Boolean for >= 85 score
- `is_dealbreaker` - Boolean for < 50 score
- `dealbreaker_reasons` - JSON with why it's a dealbreaker

**Improvement Suggestions:**
- `skills_to_learn` - JSON with skills to develop
- `profile_improvements` - JSON with profile enhancement suggestions
- `estimated_score_with_improvements` - Projected score after improvements

**Recommendation:**
- `recommendation` - apply/consider/skip
- `recommendation_reasoning` - Why this recommendation

**LLM Metadata:**
- `llm_matcher_used` - Which LLM matcher was used
- `llm_confidence` - Matcher's confidence (0-1)
- `matching_duration_seconds` - Time taken to match

## Integration Points

### Scraping Worker

The [ScrapingWorker](src/workers/scraping_worker.py:47) automatically creates `ScrapingAttempt` records for each company scraping operation:

```python
# Create attempt at start
attempt = ScrapingAttempt(
    company_id=company.id,
    detected_ats=company.board_type,
    scraper_used=company.board_type,
    detection_method="url_pattern",
    detection_confidence=1.0,
    target_url=target_url,
    used_brave_search=False,
)

# Update with timing and results
attempt.completed_at = datetime.utcnow()
attempt.duration_seconds = time.time() - start_time
attempt.page_load_time_seconds = page_load_time
attempt.parsing_time_seconds = parsing_time
attempt.success = True
attempt.jobs_found = len(jobs)
attempt.jobs_created = new_jobs
attempt.jobs_updated = updated_jobs
```

### Matching Worker

The [MatchingWorker](src/workers/matching_worker.py:31) automatically generates quality metrics and insights for each match:

```python
# Initialize observability service
obs_service = ObservabilityService(db)

# Generate job quality metrics
obs_service.generate_job_quality_metrics(job)

# Generate matching insights
obs_service.generate_matching_insights(match_score, job)
```

### Observability Service

The [ObservabilityService](src/services/observability.py) provides:

**Job Quality Assessment:**
- `generate_job_quality_metrics(job, scraping_attempt_id)` - Analyze a single job
- `batch_generate_job_metrics(limit)` - Backfill metrics for existing jobs

**Matching Insights:**
- `generate_matching_insights(match_score, job)` - Analyze a single match
- `batch_generate_match_insights(limit)` - Backfill insights for existing matches

## Usage

### Automatic Generation

Observability data is automatically generated when using the worker pools:

```python
# Scraping worker automatically logs attempts
from src.workers import scrape_companies_parallel
stats = scrape_companies_parallel(
    num_workers=5,
    company_ids=[1, 2, 3]
)

# Matching worker automatically generates metrics and insights
from src.workers.matching_worker import match_unmatched_jobs_parallel
stats = match_unmatched_jobs_parallel(
    num_workers=3,
    limit=100
)
```

### Manual Generation

For existing data, use the observability service directly:

```python
from src.database import get_session
from src.services.observability import ObservabilityService

with get_session() as db:
    obs_service = ObservabilityService(db)

    # Generate metrics for a specific job
    job = db.query(JobPosting).first()
    metrics = obs_service.generate_job_quality_metrics(job)

    # Generate insights for a specific match
    match = db.query(MatchScore).first()
    insights = obs_service.generate_matching_insights(match, job)

    db.commit()
```

### Batch Backfill

Use the backfill script to generate observability data for all existing records:

```bash
python scripts/backfill_observability.py
```

This will:
1. Generate `JobQualityMetrics` for all jobs missing them
2. Generate `MatchingInsights` for all matches missing them

## Querying Observability Data

### Find Scraping Issues

```python
# Find failed scraping attempts
failed_attempts = db.query(ScrapingAttempt).filter(
    ScrapingAttempt.success == False
).all()

# Find unknown ATS systems
unknown_ats = db.query(ScrapingAttempt).filter(
    ScrapingAttempt.is_unknown_ats == True
).all()

# Find slow scraping operations
slow_attempts = db.query(ScrapingAttempt).filter(
    ScrapingAttempt.duration_seconds > 30
).all()
```

### Analyze Job Quality

```python
# Find low quality jobs
low_quality = db.query(JobQualityMetrics).filter(
    JobQualityMetrics.overall_quality_score < 50
).all()

# Find jobs missing descriptions
no_description = db.query(JobQualityMetrics).filter(
    JobQualityMetrics.has_description == False
).all()

# Find jobs with good tech stack extraction
good_tech_stack = db.query(JobQualityMetrics).filter(
    JobQualityMetrics.tech_stack_count > 5,
    JobQualityMetrics.tech_stack_confidence > 0.8
).all()
```

### Get Matching Insights

```python
# Find strong matches
strong_matches = db.query(MatchingInsights).filter(
    MatchingInsights.is_strong_match == True
).all()

# Find matches with learning opportunities
learning_opps = db.query(MatchingInsights).filter(
    MatchingInsights.skills_to_learn.isnot(None)
).all()

# Find dealbreakers
dealbreakers = db.query(MatchingInsights).filter(
    MatchingInsights.is_dealbreaker == True
).all()

# Get recommendations
to_apply = db.query(MatchingInsights).filter(
    MatchingInsights.recommendation == "apply"
).all()
```

### Join Queries

```python
# Get jobs with quality metrics
jobs_with_metrics = db.query(JobPosting, JobQualityMetrics).join(
    JobQualityMetrics
).filter(
    JobPosting.status == "active"
).all()

# Get matches with insights
matches_with_insights = db.query(MatchScore, MatchingInsights).join(
    MatchingInsights
).filter(
    MatchScore.score >= 70
).all()

# Get scraping attempts for a company
company_attempts = db.query(Company, ScrapingAttempt).join(
    ScrapingAttempt
).filter(
    Company.id == company_id
).order_by(
    ScrapingAttempt.started_at.desc()
).all()
```

## Future Enhancements

Potential improvements for the observability system:

1. **Real-time Monitoring Dashboard** - Streamlit page showing live scraping/matching stats
2. **Alerting** - Notifications for repeated failures or low quality scores
3. **Trend Analysis** - Track quality and performance trends over time
4. **LLM Enhancement** - Use LLM to provide more detailed insights and suggestions
5. **A/B Testing** - Compare different scrapers or matching algorithms
6. **Cost Tracking** - Track LLM API costs per operation
7. **Export/Reporting** - Generate reports on scraping effectiveness and match quality

## Migration

The observability tables were created via migration script:

```bash
python migrations/add_observability_tables.py
```

See [migrations/README.md](migrations/README.md) for details.
