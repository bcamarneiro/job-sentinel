"""Scraping job management for concurrent scraping operations."""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class JobStatus(Enum):
    """Status of a scraping job."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ScrapingJobProgress:
    """Progress tracking for a single company within a scraping job."""
    company_name: str
    status: str = "pending"  # pending, config, fetch, parse, save, complete, error
    current_stage: str = ""
    jobs_found: int = 0
    auto_configured: bool = False
    board_type: Optional[str] = None
    error_message: Optional[str] = None
    completed_at: Optional[datetime] = None
    worker_id: Optional[int] = None  # Which worker processed this company


@dataclass
class ScrapingJob:
    """Represents a scraping job that can process multiple companies."""
    job_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    status: JobStatus = JobStatus.PENDING
    company_ids: list[int] = field(default_factory=list)
    company_names: list[str] = field(default_factory=list)

    # Progress tracking
    progress: dict[str, ScrapingJobProgress] = field(default_factory=dict)
    current_company_index: int = 0
    total_companies: int = 0

    # Statistics
    companies_completed: int = 0
    companies_failed: int = 0
    companies_skipped: int = 0
    total_jobs_scraped: int = 0
    auto_configured_count: int = 0

    # Timestamps
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Threading
    thread: Optional[threading.Thread] = None
    cancel_requested: bool = False
    max_workers: int = 5  # Number of concurrent workers
    active_workers: int = 0  # Current number of active workers
    worker_assignments: dict[int, Optional[str]] = field(default_factory=dict)  # Worker ID -> current company name
    lock: threading.Lock = field(default_factory=threading.Lock)  # For thread-safe updates

    def __post_init__(self):
        """Initialize progress tracking for each company."""
        self.total_companies = len(self.company_names)
        for company_name in self.company_names:
            self.progress[company_name] = ScrapingJobProgress(company_name=company_name)

        # Initialize worker assignments (all idle initially)
        for worker_id in range(self.max_workers):
            self.worker_assignments[worker_id] = None

    def start(self):
        """Mark job as started."""
        self.status = JobStatus.RUNNING
        self.started_at = datetime.now()

    def complete(self):
        """Mark job as completed."""
        self.status = JobStatus.COMPLETED
        self.completed_at = datetime.now()

    def fail(self, error: str):
        """Mark job as failed."""
        self.status = JobStatus.FAILED
        self.completed_at = datetime.now()

    def cancel(self):
        """Request job cancellation."""
        self.cancel_requested = True
        self.status = JobStatus.CANCELLED
        self.completed_at = datetime.now()

    def update_company_progress(self, company_name: str, stage: str, message: str, data: dict = None):
        """Update progress for a specific company (thread-safe)."""
        if company_name not in self.progress:
            return

        with self.lock:
            progress = self.progress[company_name]
            progress.status = stage
            progress.current_stage = message

            if data:
                if "job_count" in data:
                    progress.jobs_found = data["job_count"]
                    self.total_jobs_scraped += data["job_count"]

                if "board_type" in data:
                    progress.board_type = data["board_type"]

                if data.get("auto_configured"):
                    progress.auto_configured = True
                    self.auto_configured_count += 1

                if "error" in data:
                    progress.error_message = data["error"]

    def complete_company(self, company_name: str, success: bool, error: str = None, skipped: bool = False):
        """Mark a company as completed (thread-safe)."""
        if company_name not in self.progress:
            return

        with self.lock:
            progress = self.progress[company_name]
            progress.status = "complete" if success else "error"
            progress.completed_at = datetime.now()

            if skipped:
                self.companies_skipped += 1
                progress.status = "skip"
            elif error:
                progress.error_message = error
                self.companies_failed += 1
            else:
                self.companies_completed += 1

            self.current_company_index += 1

    def assign_worker(self, worker_id: int, company_name: str):
        """Assign a company to a worker (thread-safe)."""
        with self.lock:
            self.worker_assignments[worker_id] = company_name
            # Also set worker_id in progress so we can track which worker completed what
            if company_name in self.progress:
                self.progress[company_name].worker_id = worker_id

    def unassign_worker(self, worker_id: int):
        """Mark worker as idle (thread-safe)."""
        with self.lock:
            self.worker_assignments[worker_id] = None

    def get_progress_percentage(self) -> float:
        """Calculate overall progress percentage."""
        if self.total_companies == 0:
            return 0.0
        return (self.current_company_index / self.total_companies) * 100

    def get_summary(self) -> dict:
        """Get summary statistics for the job."""
        return {
            "job_id": self.job_id,
            "name": self.name,
            "status": self.status.value,
            "progress_pct": self.get_progress_percentage(),
            "current": self.current_company_index,
            "total": self.total_companies,
            "completed": self.companies_completed,
            "failed": self.companies_failed,
            "skipped": self.companies_skipped,
            "jobs_scraped": self.total_jobs_scraped,
            "auto_configured": self.auto_configured_count,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }

    def get_detailed_log(self) -> list[str]:
        """Get detailed log of all company progress."""
        logs = []
        logs.append(f"📊 Scraping Job: {self.name} ({self.job_id})")
        logs.append(f"Status: {self.status.value}")
        logs.append(f"Progress: {self.current_company_index}/{self.total_companies} companies")
        logs.append("")

        for company_name, progress in self.progress.items():
            status_emoji = {
                "pending": "⏳",
                "config": "🔍",
                "fetch": "🌐",
                "parse": "📄",
                "save": "💾",
                "complete": "✅",
                "error": "❌",
                "skip": "⏭️"
            }.get(progress.status, "⏺️")

            logs.append(f"{status_emoji} {company_name}")

            if progress.current_stage:
                logs.append(f"   {progress.current_stage}")

            if progress.board_type:
                config_note = " (auto-configured)" if progress.auto_configured else ""
                logs.append(f"   Board: {progress.board_type}{config_note}")

            if progress.jobs_found > 0:
                logs.append(f"   Jobs: {progress.jobs_found}")

            if progress.error_message:
                logs.append(f"   Error: {progress.error_message[:100]}")

            logs.append("")

        return logs


class ScrapingJobManager:
    """Manages multiple concurrent scraping jobs."""

    def __init__(self):
        """Initialize job manager."""
        self.jobs: dict[str, ScrapingJob] = {}

    def create_job(self, name: str, company_ids: list[int], company_names: list[str], max_workers: int = 5) -> ScrapingJob:
        """Create a new scraping job.

        Args:
            name: Name of the job
            company_ids: List of company IDs to scrape
            company_names: List of company names to scrape
            max_workers: Number of concurrent workers (default: 5)
        """
        job = ScrapingJob(
            name=name,
            company_ids=company_ids,
            company_names=company_names,
            max_workers=max_workers
        )
        self.jobs[job.job_id] = job
        return job

    def get_job(self, job_id: str) -> Optional[ScrapingJob]:
        """Get a job by ID."""
        return self.jobs.get(job_id)

    def get_active_jobs(self) -> list[ScrapingJob]:
        """Get all active (running or pending) jobs."""
        return [
            job for job in self.jobs.values()
            if job.status in (JobStatus.PENDING, JobStatus.RUNNING)
        ]

    def get_all_jobs(self) -> list[ScrapingJob]:
        """Get all jobs, sorted by creation time."""
        return sorted(self.jobs.values(), key=lambda j: j.created_at, reverse=True)

    def cancel_job(self, job_id: str):
        """Cancel a running job."""
        job = self.get_job(job_id)
        if job and job.status == JobStatus.RUNNING:
            job.cancel()

    def cleanup_old_jobs(self, keep_count: int = 10):
        """Keep only the most recent N jobs."""
        all_jobs = self.get_all_jobs()
        if len(all_jobs) > keep_count:
            # Remove oldest jobs
            for job in all_jobs[keep_count:]:
                if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                    del self.jobs[job.job_id]
