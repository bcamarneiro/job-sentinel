"""Worker for parallel company scraping."""

import asyncio
import logging
import time
from datetime import datetime
from typing import Optional

from src.infrastructure.database import get_session
from src.infrastructure.database.models import Company, JobPosting, ScrapingAttempt
from src.infrastructure.scrapers import (
    AshbyScraper,
    BambooHRScraper,
    GreenhouseScraper,
    LeverScraper,
    RecruiteeScraper,
    WorkableScraper,
)
from src.infrastructure.workers.queue import WorkerQueue, WorkerTask

logger = logging.getLogger(__name__)

# Map board types to scraper classes
SCRAPER_MAP = {
    "greenhouse": GreenhouseScraper,
    "lever": LeverScraper,
    "workable": WorkableScraper,
    "bamboohr": BambooHRScraper,
    "ashby": AshbyScraper,
    "recruitee": RecruiteeScraper,
}


class ScrapingWorker:
    """Worker for scraping companies using parallel processing."""

    def __init__(self, num_workers: int = 3, max_retries: int = 2):
        """Initialize scraping worker.

        Args:
            num_workers: Number of parallel workers
            max_retries: Maximum retries for failed tasks
        """
        self.num_workers = num_workers
        self.max_retries = max_retries

    async def _scrape_company_task(self, task: WorkerTask) -> Optional[dict]:
        """Process a single company scraping task.

        Args:
            task: Task containing company_id

        Returns:
            Scraping result dict or None
        """
        company_id = task.data["company_id"]
        start_time = time.time()

        # Get company from database
        with get_session() as db:
            company = db.query(Company).filter(Company.id == company_id).first()
            if not company:
                logger.warning(f"Company {company_id} not found")
                return None

            # Check if board is configured
            if not company.board_type or not company.board_identifier:
                logger.warning(f"Company {company.name} has no board configuration")
                return None

            # Get scraper
            scraper_class = SCRAPER_MAP.get(company.board_type)
            if not scraper_class:
                logger.warning(f"No scraper for board type: {company.board_type}")
                return None

            logger.info(f"Scraping {company.name} ({company.board_type})")

            # Create scraping attempt record
            target_url = f"https://boards.greenhouse.io/embed/job_board?for={company.board_identifier}"
            attempt = ScrapingAttempt(
                company_id=company.id,
                detected_ats=company.board_type,
                scraper_used=company.board_type,
                detection_method="url_pattern",  # or "manual" if configured manually
                detection_confidence=1.0,
                target_url=target_url,
                used_brave_search=False,
            )
            db.add(attempt)
            db.flush()  # Get the attempt ID

            # Scrape jobs
            page_load_start = time.time()
            try:
                with scraper_class() as scraper:
                    jobs = scraper.scrape_company(company.name, company.board_identifier)
                    page_load_time = time.time() - page_load_start

                    if not jobs:
                        logger.info(f"No jobs found for {company.name}")

                        # Update attempt record - successful but no jobs
                        attempt.completed_at = datetime.utcnow()
                        attempt.duration_seconds = time.time() - start_time
                        attempt.page_load_time_seconds = page_load_time
                        attempt.success = True
                        attempt.jobs_found = 0

                        company.last_scraped_at = datetime.utcnow()
                        company.last_error = None
                        company.error_type = None
                        db.commit()
                        return {
                            "company_id": company.id,
                            "company_name": company.name,
                            "jobs_count": 0,
                            "new_jobs": 0,
                            "updated_jobs": 0,
                        }

                    # Save jobs to database
                    parsing_start = time.time()
                    new_jobs = 0
                    updated_jobs = 0

                    for job_data in jobs:
                        # Check if job already exists
                        existing_job = (
                            db.query(JobPosting)
                            .filter(JobPosting.url == job_data.url)
                            .first()
                        )

                        if existing_job:
                            # Update existing job
                            existing_job.title = job_data.title
                            existing_job.description = job_data.description
                            existing_job.requirements = job_data.requirements
                            existing_job.location = job_data.location
                            existing_job.remote_policy = job_data.remote_policy
                            updated_jobs += 1
                        else:
                            # Create new job
                            new_job = JobPosting(
                                company_id=company.id,
                                title=job_data.title,
                                url=job_data.url,
                                source=job_data.source,
                                description=job_data.description,
                                requirements=job_data.requirements,
                                location=job_data.location,
                                remote_policy=job_data.remote_policy,
                                status="active",
                            )
                            db.add(new_job)
                            new_jobs += 1

                    parsing_time = time.time() - parsing_start

                    # Update company metadata
                    company.last_scraped_at = datetime.utcnow()
                    company.total_jobs_posted = len(jobs)
                    company.last_error = None
                    company.error_type = None
                    company.status = "active"

                    # Update attempt record - success
                    attempt.completed_at = datetime.utcnow()
                    attempt.duration_seconds = time.time() - start_time
                    attempt.page_load_time_seconds = page_load_time
                    attempt.parsing_time_seconds = parsing_time
                    attempt.success = True
                    attempt.jobs_found = len(jobs)
                    attempt.jobs_created = new_jobs
                    attempt.jobs_updated = updated_jobs

                    db.commit()

                    logger.info(
                        f"✓ {company.name}: {new_jobs} new jobs, {updated_jobs} updated"
                    )

                    return {
                        "company_id": company.id,
                        "company_name": company.name,
                        "jobs_count": len(jobs),
                        "new_jobs": new_jobs,
                        "updated_jobs": updated_jobs,
                    }

            except Exception as e:
                logger.error(f"Error scraping {company.name}: {e}")

                # Update attempt record - failure
                attempt.completed_at = datetime.utcnow()
                attempt.duration_seconds = time.time() - start_time
                attempt.success = False
                attempt.error_type = type(e).__name__
                attempt.error_message = str(e)

                company.last_error = str(e)
                company.error_type = "scraping_error"
                company.last_error_at = datetime.utcnow()
                company.scrape_fail_count += 1
                db.commit()
                raise

    async def scrape_companies(
        self,
        company_ids: Optional[list[int]] = None,
        board_types: Optional[list[str]] = None,
        limit: Optional[int] = None,
    ) -> dict:
        """Scrape companies using worker queue.

        Args:
            company_ids: Specific company IDs to scrape
            board_types: Filter by board types
            limit: Maximum number of companies to scrape

        Returns:
            Statistics dictionary
        """
        # Get companies to scrape
        with get_session() as db:
            query = db.query(Company).filter(Company.status == "active")

            if company_ids:
                query = query.filter(Company.id.in_(company_ids))

            if board_types:
                query = query.filter(Company.board_type.in_(board_types))

            # Only scrape companies with configured boards
            query = query.filter(
                Company.board_type.isnot(None),
                Company.board_identifier.isnot(None),
            )

            if limit:
                query = query.limit(limit)

            companies = query.all()
            company_ids_to_scrape = [c.id for c in companies]

        if not company_ids_to_scrape:
            logger.info("No companies to scrape")
            return {
                "total_tasks": 0,
                "completed": 0,
                "failed": 0,
                "success_rate": 100.0,
            }

        logger.info(f"Found {len(company_ids_to_scrape)} companies to scrape")

        # Create tasks for worker queue
        tasks = [
            WorkerTask(
                id=f"scrape_{company_id}",
                task_type="scrape_company",
                data={"company_id": company_id},
            )
            for company_id in company_ids_to_scrape
        ]

        # Create worker queue
        queue = WorkerQueue(
            num_workers=self.num_workers,
            worker_fn=self._scrape_company_task,
            max_retries=self.max_retries,
            name="ScrapingWorker",
        )

        # Add tasks and run
        await queue.add_tasks(tasks)
        stats = await queue.run_until_complete()

        # Calculate totals from results
        total_new_jobs = 0
        total_updated_jobs = 0
        total_jobs = 0

        for task in queue.get_completed_tasks():
            if task.result:
                total_new_jobs += task.result.get("new_jobs", 0)
                total_updated_jobs += task.result.get("updated_jobs", 0)
                total_jobs += task.result.get("jobs_count", 0)

        stats["total_jobs"] = total_jobs
        stats["new_jobs"] = total_new_jobs
        stats["updated_jobs"] = total_updated_jobs

        logger.info(
            f"Scraping complete: {total_jobs} total jobs, "
            f"{total_new_jobs} new, {total_updated_jobs} updated, "
            f"{stats['failed']} companies failed"
        )

        return stats


# Convenience function for running from sync context
def scrape_companies_parallel(
    num_workers: int = 3,
    company_ids: Optional[list[int]] = None,
    board_types: Optional[list[str]] = None,
    limit: Optional[int] = None,
) -> dict:
    """Scrape companies using parallel workers (sync wrapper).

    Args:
        num_workers: Number of parallel workers
        company_ids: Specific company IDs to scrape
        board_types: Filter by board types
        limit: Maximum number of companies to scrape

    Returns:
        Statistics dictionary
    """
    worker = ScrapingWorker(num_workers=num_workers)
    return asyncio.run(worker.scrape_companies(company_ids, board_types, limit))
