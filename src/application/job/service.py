"""Job service for business logic."""

import csv
import json
import logging
from datetime import datetime
from io import StringIO
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.infrastructure.database.models import Company, JobPosting, MatchScore
from src.infrastructure.scrapers.base import JobData
from src.core.interfaces.base_service import BaseService
from src.utils.caching import (
    calculate_job_content_hash,
    has_job_content_changed,
    update_job_content_hash,
)

logger = logging.getLogger(__name__)


class JobService(BaseService):
    """Service for job-related operations."""

    def __init__(self, db: Session):
        """Initialize service."""
        super().__init__(db)
        self._last_save_stats = None

    def get_last_save_stats(self) -> Optional[dict]:
        """Get statistics from the last save_scraped_jobs call.

        Returns:
            Dictionary with keys: new, updated, unchanged, errors
        """
        return self._last_save_stats

    def add_jobs(self, jobs_data: list[JobData], company_id: int) -> int:
        """Bulk insert jobs for a company.

        Args:
            jobs_data: List of JobData objects from scrapers
            company_id: Company ID to associate jobs with

        Returns:
            Number of jobs added
        """
        added_count = 0

        for job_data in jobs_data:
            # Check if job already exists (by URL)
            existing = (
                self.db.query(JobPosting)
                .filter(JobPosting.url == job_data.url)
                .first()
            )

            if existing:
                # Update if status changed
                if existing.status != "active":
                    existing.status = "active"
                    existing.updated_at = datetime.utcnow()
                continue

            # Create new job
            job = JobPosting(
                company_id=company_id,
                title=job_data.title,
                url=job_data.url,
                source=job_data.source,
                description=job_data.description,
                requirements=job_data.requirements,
                nice_to_have=job_data.nice_to_have,
                seniority_level=job_data.seniority_level,
                employment_type=job_data.employment_type,
                salary_min=job_data.salary_min,
                salary_max=job_data.salary_max,
                currency=job_data.currency,
                location=job_data.location,
                remote_policy=job_data.remote_policy,
                tech_stack={"stack": job_data.tech_stack} if job_data.tech_stack else None,
                apply_deadline=job_data.apply_deadline,
                status="active",
            )
            self.db.add(job)
            added_count += 1

        if added_count > 0:
            self.db.flush()

        return added_count

    def get_job_by_id(self, job_id: int) -> Optional[JobPosting]:
        """Get a job by ID.

        Args:
            job_id: Job ID

        Returns:
            JobPosting instance or None
        """
        return self.db.query(JobPosting).filter(JobPosting.id == job_id).first()

    def get_unmatched_jobs(self, limit: int = 100) -> list[JobPosting]:
        """Get active jobs that haven't been matched yet.

        Args:
            limit: Maximum number of jobs to return

        Returns:
            List of JobPosting instances
        """
        return (
            self.db.query(JobPosting)
            .outerjoin(MatchScore)
            .filter(JobPosting.status == "active")
            .filter(MatchScore.id == None)
            .limit(limit)
            .all()
        )

    def get_company_jobs(
        self,
        company_id: int,
        status: Optional[str] = "active",
    ) -> list[JobPosting]:
        """Get all jobs for a company.

        Args:
            company_id: Company ID
            status: Job status filter (default: 'active')

        Returns:
            List of JobPosting instances
        """
        query = self.db.query(JobPosting).filter(JobPosting.company_id == company_id)

        if status:
            query = query.filter(JobPosting.status == status)

        return query.order_by(JobPosting.created_at.desc()).all()

    def get_matched_jobs(
        self,
        min_score: float = 70,
        limit: int = 20,
        company_name: Optional[str] = None,
    ) -> list[tuple[JobPosting, MatchScore, Company]]:
        """Get jobs with their match scores.

        Args:
            min_score: Minimum match score
            limit: Maximum number of results
            company_name: Optional company name filter

        Returns:
            List of tuples (JobPosting, MatchScore, Company)
        """
        query = (
            self.db.query(JobPosting, MatchScore, Company)
            .join(MatchScore, JobPosting.id == MatchScore.job_id)
            .join(Company, JobPosting.company_id == Company.id)
            .filter(JobPosting.status == "active")
            .filter(MatchScore.score >= min_score)
        )

        if company_name:
            query = query.filter(Company.name.ilike(f"%{company_name}%"))

        return query.order_by(MatchScore.score.desc()).limit(limit).all()

    def export_jobs(
        self,
        jobs_with_scores: list[tuple[JobPosting, MatchScore, Company]],
        format: str = "json",
    ) -> str:
        """Export jobs to various formats.

        Args:
            jobs_with_scores: List of tuples (JobPosting, MatchScore, Company)
            format: Export format ('json' or 'csv')

        Returns:
            Formatted string
        """
        if format == "json":
            return self._export_jobs_json(jobs_with_scores)
        elif format == "csv":
            return self._export_jobs_csv(jobs_with_scores)
        else:
            raise ValueError(f"Unsupported format: {format}")

    def _export_jobs_json(
        self,
        jobs_with_scores: list[tuple[JobPosting, MatchScore, Company]],
    ) -> str:
        """Export jobs to JSON format."""
        data = []
        for job, score, company in jobs_with_scores:
            data.append({
                "id": job.id,
                "title": job.title,
                "company": company.name,
                "url": job.url,
                "match_score": score.score,
                "location": job.location,
                "remote_policy": job.remote_policy,
                "employment_type": job.employment_type,
                "tech_stack": job.tech_stack.get("stack", []) if job.tech_stack else [],
                "created_at": job.created_at.isoformat(),
            })
        return json.dumps(data, indent=2)

    def _export_jobs_csv(
        self,
        jobs_with_scores: list[tuple[JobPosting, MatchScore, Company]],
    ) -> str:
        """Export jobs to CSV format."""
        output = StringIO()
        writer = csv.writer(output)

        # Header
        writer.writerow([
            "ID",
            "Title",
            "Company",
            "Match Score",
            "Location",
            "Remote Policy",
            "URL",
        ])

        # Data
        for job, score, company in jobs_with_scores:
            writer.writerow([
                job.id,
                job.title,
                company.name,
                score.score,
                job.location or "N/A",
                job.remote_policy or "N/A",
                job.url,
            ])

        return output.getvalue()

    def get_job_stats(self) -> dict:
        """Get statistics about jobs.

        Returns:
            Dictionary with job statistics
        """
        total_jobs = self.db.query(func.count(JobPosting.id)).scalar()

        active_jobs = (
            self.db.query(func.count(JobPosting.id))
            .filter(JobPosting.status == "active")
            .scalar()
        )

        matched_jobs = (
            self.db.query(func.count(func.distinct(MatchScore.job_id)))
            .join(JobPosting, MatchScore.job_id == JobPosting.id)
            .filter(JobPosting.status == "active")
            .scalar()
        )

        return {
            "total_jobs": total_jobs or 0,
            "active_jobs": active_jobs or 0,
            "matched_jobs": matched_jobs or 0,
        }

    def count_company_jobs(self, company_id: int, status: Optional[str] = "active") -> int:
        """Count jobs for a specific company.

        Args:
            company_id: Company ID
            status: Job status filter (default: 'active')

        Returns:
            Number of jobs
        """
        query = self.db.query(func.count(JobPosting.id)).filter(
            JobPosting.company_id == company_id
        )

        if status:
            query = query.filter(JobPosting.status == status)

        return query.scalar() or 0

    def save_scraped_jobs(self, company_id: int, jobs_data: list[JobData]) -> list[JobPosting]:
        """Save scraped jobs with hash-based change detection.

        Args:
            company_id: Company ID
            jobs_data: List of JobData objects from scrapers

        Returns:
            List of saved JobPosting instances
        """
        saved_jobs = []
        stats = {
            "new": 0,
            "updated": 0,
            "unchanged": 0,
            "errors": 0,
        }

        for job_data in jobs_data:
            try:
                # Convert JobData to dict for hash calculation
                job_dict = {
                    "title": job_data.title,
                    "description": job_data.description or "",
                    "requirements": job_data.requirements or "",
                    "nice_to_have": job_data.nice_to_have or "",
                    "salary_min": job_data.salary_min,
                    "salary_max": job_data.salary_max,
                    "location": job_data.location or "",
                    "remote_policy": job_data.remote_policy or "",
                    "seniority_level": job_data.seniority_level or "",
                    "employment_type": job_data.employment_type or "",
                }

                # Check if job already exists (by URL)
                existing = (
                    self.db.query(JobPosting)
                    .filter(JobPosting.url == job_data.url)
                    .first()
                )

                if existing:
                    # Check if content changed using hash
                    has_changed, new_hash = has_job_content_changed(existing, job_dict)

                    if has_changed:
                        # Content changed - update job
                        existing.title = job_data.title
                        existing.description = job_data.description
                        existing.requirements = job_data.requirements
                        existing.nice_to_have = job_data.nice_to_have
                        existing.seniority_level = job_data.seniority_level
                        existing.employment_type = job_data.employment_type
                        existing.salary_min = job_data.salary_min
                        existing.salary_max = job_data.salary_max
                        existing.currency = job_data.currency
                        existing.location = job_data.location
                        existing.remote_policy = job_data.remote_policy
                        existing.tech_stack = (
                            {"stack": job_data.tech_stack} if job_data.tech_stack else None
                        )
                        existing.apply_deadline = job_data.apply_deadline
                        existing.status = "active"
                        existing.updated_at = datetime.utcnow()
                        existing.last_seen_at = datetime.utcnow()

                        # Update hash and set rematch flag
                        update_job_content_hash(existing, job_dict, True, new_hash)

                        saved_jobs.append(existing)
                        stats["updated"] += 1

                        logger.info(f"Job {existing.id} content changed, flagged for rematch")
                    else:
                        # Content unchanged - just update last_seen
                        existing.last_seen_at = datetime.utcnow()
                        existing.status = "active"  # Ensure it's active
                        stats["unchanged"] += 1

                        logger.debug(f"Job {existing.id} unchanged, skipping update")
                else:
                    # New job - calculate initial hash
                    new_hash = calculate_job_content_hash(job_dict)

                    job = JobPosting(
                        company_id=company_id,
                        title=job_data.title,
                        url=job_data.url,
                        source=job_data.source,
                        description=job_data.description,
                        requirements=job_data.requirements,
                        nice_to_have=job_data.nice_to_have,
                        seniority_level=job_data.seniority_level,
                        employment_type=job_data.employment_type,
                        salary_min=job_data.salary_min,
                        salary_max=job_data.salary_max,
                        currency=job_data.currency,
                        location=job_data.location,
                        remote_policy=job_data.remote_policy,
                        tech_stack={"stack": job_data.tech_stack} if job_data.tech_stack else None,
                        apply_deadline=job_data.apply_deadline,
                        status="active",
                        content_hash=new_hash,
                        last_content_changed=datetime.utcnow(),
                        needs_rematch=True,
                        last_seen_at=datetime.utcnow(),
                    )
                    self.db.add(job)
                    saved_jobs.append(job)
                    stats["new"] += 1

                    logger.info(f"New job added: {job_data.title}")

            except Exception as e:
                logger.error(f"Error saving job {job_data.url}: {e}")
                stats["errors"] += 1

        # Update company last_scraped_at
        company = self.db.query(Company).filter(Company.id == company_id).first()
        if company:
            company.last_scraped_at = datetime.utcnow()

        self.db.flush()

        logger.info(
            f"Job save stats: {stats['new']} new, {stats['updated']} updated, "
            f"{stats['unchanged']} unchanged, {stats['errors']} errors"
        )

        # Store stats for UI display
        self._last_save_stats = stats

        return saved_jobs
