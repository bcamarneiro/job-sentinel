"""Job service for business logic."""

import csv
import json
import logging
from datetime import datetime
from io import StringIO
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.database.models import Company, JobPosting, MatchScore
from src.scrapers.base import JobData
from src.services.base import BaseService

logger = logging.getLogger(__name__)


class JobService(BaseService):
    """Service for job-related operations."""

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
