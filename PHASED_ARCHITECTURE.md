# 3-Phase Architecture with Intelligent Caching

This document describes the optimized 3-phase scraping and matching architecture implemented in Job Sentinel.

## Overview

The system now operates in 3 distinct phases, each with intelligent caching to avoid redundant work:

1. **Phase 1: Company Scraping** - Find job boards and scrape job listings
2. **Phase 2: Job Detail Scraping** - Gather detailed requirements and descriptions
3. **Phase 3: Matching** - Match jobs with user profiles

## Why Phased Processing?

**Previous Architecture** (Interleaved):
- Worker scrapes Company A → Matches Company A jobs
- Worker scrapes Company B → Matches Company B jobs
- Problems:
  - Matching happens immediately with incomplete data
  - Can't optimize across all jobs
  - Hard to track what needs rematching

**New Architecture** (Phased):
- Phase 1: Scrape ALL companies (in parallel)
- Phase 2: Process ALL job details (in parallel)
- Phase 3: Match ALL jobs (in parallel)
- Benefits:
  - Better resource utilization
  - Clearer progress tracking
  - Smart caching prevents redundant work
  - Easy to identify what needs processing

## Phase 1: Company Scraping (Skip-if-Recent)

### Goal
Discover new job postings from company career pages.

### Skip Logic
Companies are intelligently skipped if scraped recently:

```python
from src.utils.caching import should_skip_company_scrape

should_skip, reason = should_skip_company_scrape(company, force_scrape=False)
```

### Adaptive Frequency
Scraping frequency adapts based on stability:

| Consecutive Successes | Frequency Multiplier |
|----------------------|---------------------|
| 10+ (very stable)    | 2x base (14 days)   |
| 5-9 (stable)         | 1x base (7 days)    |
| 2-4 (recently stable)| 0.75x base (5 days) |
| 0-1 (unstable/new)   | 0.5x base (3.5 days)|

### Database Fields

**[Company](src/database/models.py:26) model:**
- `last_successful_scrape` - When company was last successfully scraped
- `consecutive_success_count` - Number of consecutive successful scrapes (for adaptive frequency)
- `scrape_frequency_days` - Base frequency in days (default: 7)

### Usage Example

```python
from src.database.session import get_session
from src.database.models import Company
from src.utils.caching import should_skip_company_scrape, mark_company_scrape_success

with get_session() as db:
    companies = db.query(Company).filter(Company.status == "active").all()

    for company in companies:
        should_skip, reason = should_skip_company_scrape(company)

        if should_skip:
            print(f"Skipping {company.name}: {reason}")
            continue

        # Scrape company...
        try:
            jobs = scraper.scrape_company(company.name, company.website)
            mark_company_scrape_success(company)
        except Exception as e:
            mark_company_scrape_failure(company, str(e))

        db.commit()
```

## Phase 2: Job Detail Scraping (Hash-based Change Detection)

### Goal
Detect when job content actually changes to avoid reprocessing identical jobs.

### Hash Detection
Each job's content is hashed (SHA-256) and compared:

```python
from src.utils.caching import has_job_content_changed, update_job_content_hash

has_changed, new_hash = has_job_content_changed(existing_job, new_job_data)
```

### What's Hashed
The hash includes fields that indicate actual content changes:
- title
- description
- requirements
- nice_to_have
- salary (min/max)
- location
- remote_policy
- seniority_level
- employment_type

**Excluded** from hash (metadata that changes on every scrape):
- last_seen_at
- updated_at
- status

### Database Fields

**[JobPosting](src/database/models.py:85) model:**
- `content_hash` - SHA-256 hash of job content
- `last_content_changed` - When job content actually changed (not just scraped)
- `needs_rematch` - Flag set to True when content changes

### Usage Example

```python
from src.utils.caching import has_job_content_changed, update_job_content_hash

# After scraping a job
for job_data in scraped_jobs:
    existing_job = db.query(JobPosting).filter(JobPosting.url == job_data['url']).first()

    if existing_job:
        has_changed, new_hash = has_job_content_changed(existing_job, job_data)

        if not has_changed:
            # Just update last_seen
            existing_job.last_seen_at = datetime.utcnow()
            print(f"Job {existing_job.id} unchanged, skipping update")
        else:
            # Content changed - update job and flag for rematch
            update_job(existing_job, job_data)
            update_job_content_hash(existing_job, job_data, has_changed, new_hash)
            print(f"Job {existing_job.id} content changed, flagged for rematch")
    else:
        # New job - calculate initial hash
        new_job = JobPosting(**job_data)
        new_hash = calculate_job_content_hash(job_data)
        new_job.content_hash = new_hash
        new_job.last_content_changed = datetime.utcnow()
        new_job.needs_rematch = True
        db.add(new_job)

    db.commit()
```

## Phase 3: Matching (Smart Rematch Logic)

### Goal
Only rematch jobs when necessary - when job content or user profile changes.

### Rematch Triggers

A job needs rematching if:
1. **Explicitly flagged**: `job.needs_rematch == True`
2. **Recent content change**: Job content changed within last 24 hours
3. **Profile version changed**: User profile was updated since last match

### Batch Rematch Query

```python
from src.utils.caching import should_rematch_jobs_batch

with get_session() as db:
    profile = db.query(UserProfile).first()

    # Get up to 100 jobs that need rematching
    job_ids = should_rematch_jobs_batch(db, profile, limit=100)

    print(f"Found {len(job_ids)} jobs needing rematch")

    for job_id in job_ids:
        job = db.query(JobPosting).get(job_id)
        # Match job with profile...
        job.needs_rematch = False  # Clear flag after matching

    db.commit()
```

### Database Fields

**[JobPosting](src/database/models.py:85) model:**
- `needs_rematch` - Boolean flag (set by Phase 2 when content changes)

**[MatchingInsights](src/database/models.py:323) model:**
- `user_profile_version` - Track which profile version was used for matching

## Integration with Existing Code

The caching utilities are designed to be gradually integrated:

### Step 1: Add to Scraping Worker

Update [src/workers/scraping_worker.py](src/workers/scraping_worker.py) to use skip logic:

```python
from src.utils.caching import should_skip_company_scrape, mark_company_scrape_success

def scrape_single_company(company_id, db):
    company = db.query(Company).get(company_id)

    # Add skip check
    should_skip, reason = should_skip_company_scrape(company)
    if should_skip:
        logger.info(f"Skipping {company.name}: {reason}")
        return {"skipped": True, "reason": reason}

    # Existing scraping logic...
    try:
        jobs = scraper.scrape_company(company.name, company.website)
        mark_company_scrape_success(company)
        return {"success": True, "jobs_found": len(jobs)}
    except Exception as e:
        mark_company_scrape_failure(company, str(e))
        return {"success": False, "error": str(e)}
```

### Step 2: Add to Job Service

Update [src/services/job.py](src/services/job.py) to use hash detection:

```python
from src.utils.caching import has_job_content_changed, update_job_content_hash, calculate_job_content_hash

def save_scraped_jobs(self, company_id, jobs_data):
    """Save scraped jobs with hash-based change detection."""
    saved_jobs = []

    for job_data in jobs_data:
        existing_job = self.db.query(JobPosting).filter(
            JobPosting.url == job_data['url']
        ).first()

        if existing_job:
            has_changed, new_hash = has_job_content_changed(existing_job, job_data)

            if has_changed:
                # Update job content
                self._update_job_from_data(existing_job, job_data)
                update_job_content_hash(existing_job, job_data, True, new_hash)
                saved_jobs.append(existing_job)
            else:
                # Just update last_seen
                existing_job.last_seen_at = datetime.utcnow()
        else:
            # Create new job with initial hash
            new_job = self._create_job_from_data(job_data)
            new_job.content_hash = calculate_job_content_hash(job_data)
            new_job.last_content_changed = datetime.utcnow()
            new_job.needs_rematch = True
            self.db.add(new_job)
            saved_jobs.append(new_job)

    self.db.commit()
    return saved_jobs
```

### Step 3: Add to Matching Worker

Update matching worker to use rematch logic:

```python
from src.utils.caching import should_rematch_jobs_batch

def match_jobs_phase(db, num_workers=5):
    """Phase 3: Match all jobs that need (re)matching."""

    profile = db.query(UserProfile).first()

    # Get jobs needing rematch
    job_ids = should_rematch_jobs_batch(db, profile, limit=1000)

    logger.info(f"Found {len(job_ids)} jobs needing (re)match")

    # Match in parallel using workers...
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = [
            executor.submit(match_single_job, job_id, profile, db)
            for job_id in job_ids
        ]

        for future in futures:
            result = future.result()
            # Clear needs_rematch flag after matching...

    db.commit()
```

## Configuration

Add to [.env](src/config.py):

```bash
# Phase 1: Company scraping
SCRAPE_FREQUENCY_DAYS=7          # Base scraping frequency
FORCE_SCRAPE=false               # Bypass skip logic

# Phase 2: Job content hashing
DETECT_CONTENT_CHANGES=true      # Enable hash-based detection

# Phase 3: Matching
AUTO_REMATCH_ON_PROFILE_CHANGE=true    # Rematch when profile changes
REMATCH_RECENT_CHANGES_HOURS=24        # Rematch jobs changed within N hours
```

## Migration

Run the migration to add new fields:

```bash
PYTHONPATH=/Users/brunocamarneiro/Projects/bcamarneiro/job-sentinel ./venv/bin/python migrations/add_phase_fields.py
```

This adds:
- `companies.last_successful_scrape`
- `companies.consecutive_success_count`
- `job_postings.content_hash`
- `job_postings.last_content_changed`
- `job_postings.needs_rematch`

## Benefits

1. **Reduced API Calls**: Skip recently scraped companies
2. **Faster Processing**: Only update jobs that actually changed
3. **Better Matching**: Only rematch when job/profile changes
4. **Clear Progress**: Easy to see what's pending in each phase
5. **Adaptive Frequency**: Stable companies scraped less often
6. **Resource Efficiency**: Parallel processing within each phase

## Future Enhancements

1. **Dynamic Phase Scheduling**: Run phases at optimal times
2. **Priority Queues**: Prioritize high-match companies
3. **Incremental Updates**: Real-time job monitoring for key companies
4. **Cost Tracking**: Track API/LLM costs per phase
5. **Phase Analytics**: Detailed metrics on skip rates, change rates, etc.
