"""Caching utilities for 3-phase architecture.

Provides smart caching logic for:
- Phase 1: Company scraping with skip-if-recent logic
- Phase 2: Job detail scraping with hash-based change detection
- Phase 3: Matching with rematch logic based on changes
"""

import hashlib
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from src.infrastructure.database.models import Company, JobPosting, UserProfile

logger = logging.getLogger(__name__)


def should_skip_company_scrape(company: Company, force_scrape: bool = False) -> tuple[bool, str]:
    """Determine if a company scrape should be skipped (Phase 1 logic).

    Args:
        company: Company to check
        force_scrape: Force scrape regardless of cache

    Returns:
        Tuple of (should_skip, reason)
    """
    if force_scrape:
        return False, "Force scrape requested"

    if not company.last_successful_scrape:
        return False, "Never successfully scraped"

    # Calculate time since last successful scrape
    time_since_scrape = datetime.utcnow() - company.last_successful_scrape
    hours_since_scrape = time_since_scrape.total_seconds() / 3600

    # Adaptive frequency based on consecutive successes
    # More stable companies = less frequent scraping
    base_frequency_hours = company.scrape_frequency_days * 24

    if company.consecutive_success_count >= 10:
        # Very stable - scrape less frequently (2x base)
        frequency_hours = base_frequency_hours * 2
    elif company.consecutive_success_count >= 5:
        # Stable - scrape at base frequency
        frequency_hours = base_frequency_hours
    elif company.consecutive_success_count >= 2:
        # Recently stable - scrape a bit more often (0.75x)
        frequency_hours = base_frequency_hours * 0.75
    else:
        # Unstable or new - scrape more frequently (0.5x)
        frequency_hours = base_frequency_hours * 0.5

    if hours_since_scrape < frequency_hours:
        return True, f"Scraped {hours_since_scrape:.1f}h ago (threshold: {frequency_hours:.1f}h)"

    return False, f"Last scrape {hours_since_scrape:.1f}h ago exceeds threshold"


def calculate_job_content_hash(job_data: dict) -> str:
    """Calculate SHA-256 hash of job content (Phase 2 logic).

    Args:
        job_data: Dictionary with job fields (title, description, requirements, etc.)

    Returns:
        Hex string of SHA-256 hash
    """
    # Combine relevant fields that indicate content changes
    # Exclude fields like last_seen_at, updated_at which change on every scrape
    content_fields = [
        job_data.get('title', ''),
        job_data.get('description', ''),
        job_data.get('requirements', ''),
        job_data.get('nice_to_have', ''),
        str(job_data.get('salary_min', '')),
        str(job_data.get('salary_max', '')),
        job_data.get('location', ''),
        job_data.get('remote_policy', ''),
        job_data.get('seniority_level', ''),
        job_data.get('employment_type', ''),
    ]

    # Normalize whitespace and create stable string
    normalized = '|'.join(str(f).strip().lower() for f in content_fields)

    # Calculate hash
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def has_job_content_changed(job: JobPosting, new_job_data: dict) -> tuple[bool, Optional[str]]:
    """Check if job content has actually changed (Phase 2 logic).

    Args:
        job: Existing JobPosting from database
        new_job_data: New job data scraped

    Returns:
        Tuple of (has_changed, new_hash)
    """
    new_hash = calculate_job_content_hash(new_job_data)

    if not job.content_hash:
        # First time calculating hash - assume changed
        return True, new_hash

    return job.content_hash != new_hash, new_hash


def should_rematch_job(job: JobPosting, profile: Optional[UserProfile] = None) -> tuple[bool, str]:
    """Determine if a job needs rematching (Phase 3 logic).

    Args:
        job: Job to check
        profile: Optional user profile to check version changes

    Returns:
        Tuple of (needs_rematch, reason)
    """
    # Check if job is flagged for rematch
    if job.needs_rematch:
        return True, "Job flagged for rematch"

    # Check if job content changed recently
    if job.last_content_changed:
        time_since_change = datetime.utcnow() - job.last_content_changed
        if time_since_change < timedelta(hours=1):
            return True, f"Job content changed {time_since_change.total_seconds() / 60:.0f}m ago"

    # Check if profile version changed since last match
    if profile:
        from src.infrastructure.database.models import MatchScore
        # Note: This requires db session - see should_rematch_jobs_batch() for efficient batch checking
        pass

    return False, "No rematch needed"


def should_rematch_jobs_batch(db: Session, profile: UserProfile, limit: int = 100) -> list[int]:
    """Find jobs that need rematching in batch (Phase 3 logic).

    More efficient than checking individual jobs.

    Args:
        db: Database session
        profile: Current user profile
        limit: Maximum jobs to return

    Returns:
        List of job IDs that need rematching
    """
    from src.infrastructure.database.models import MatchScore, MatchingInsights

    # Find jobs that:
    # 1. Are flagged needs_rematch=True
    # 2. Had content change recently
    # 3. Were matched with old profile version

    jobs_needing_rematch = []

    # Option 1: Jobs explicitly flagged
    flagged_jobs = db.query(JobPosting.id).filter(
        JobPosting.needs_rematch == True,
        JobPosting.status == "active"
    ).limit(limit).all()
    jobs_needing_rematch.extend([j[0] for j in flagged_jobs])

    if len(jobs_needing_rematch) >= limit:
        return jobs_needing_rematch[:limit]

    # Option 2: Jobs with recent content changes (within last 24h)
    recent_change_cutoff = datetime.utcnow() - timedelta(hours=24)
    changed_jobs = db.query(JobPosting.id).filter(
        JobPosting.last_content_changed >= recent_change_cutoff,
        JobPosting.status == "active",
        JobPosting.id.notin_(jobs_needing_rematch) if jobs_needing_rematch else True
    ).limit(limit - len(jobs_needing_rematch)).all()
    jobs_needing_rematch.extend([j[0] for j in changed_jobs])

    if len(jobs_needing_rematch) >= limit:
        return jobs_needing_rematch[:limit]

    # Option 3: Jobs matched with old profile version
    old_profile_jobs = db.query(JobPosting.id).join(
        MatchScore, MatchScore.job_id == JobPosting.id
    ).join(
        MatchingInsights, MatchingInsights.match_score_id == MatchScore.id
    ).filter(
        MatchingInsights.user_profile_version < profile.version,
        JobPosting.status == "active",
        JobPosting.id.notin_(jobs_needing_rematch) if jobs_needing_rematch else True
    ).limit(limit - len(jobs_needing_rematch)).all()
    jobs_needing_rematch.extend([j[0] for j in old_profile_jobs])

    return jobs_needing_rematch[:limit]


def mark_company_scrape_success(company: Company) -> None:
    """Update company after successful scrape (Phase 1 tracking).

    Args:
        company: Company that was successfully scraped
    """
    company.last_successful_scrape = datetime.utcnow()
    company.consecutive_success_count += 1
    company.scrape_fail_count = 0  # Reset failure count on success
    company.last_error = None
    company.last_error_at = None


def mark_company_scrape_failure(company: Company, error_message: str) -> None:
    """Update company after failed scrape (Phase 1 tracking).

    Args:
        company: Company that failed to scrape
        error_message: Error message
    """
    company.consecutive_success_count = 0  # Reset success count on failure
    company.scrape_fail_count += 1
    company.last_error = error_message[:1000]  # Truncate long errors
    company.last_error_at = datetime.utcnow()


def update_job_content_hash(job: JobPosting, new_job_data: dict, has_changed: bool, new_hash: str) -> None:
    """Update job hash after scraping (Phase 2 tracking).

    Args:
        job: Job to update
        new_job_data: New job data
        has_changed: Whether content actually changed
        new_hash: New content hash
    """
    job.content_hash = new_hash

    if has_changed:
        job.last_content_changed = datetime.utcnow()
        job.needs_rematch = True  # Flag for Phase 3
        logger.info(f"Job {job.id} content changed, flagged for rematch")
    else:
        # Content unchanged, just update last_seen
        job.needs_rematch = False
