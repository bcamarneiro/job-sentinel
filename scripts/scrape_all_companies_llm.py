#!/usr/bin/env python3
"""Batch scrape all companies using the LLM scraper with detailed statistics."""

import logging
import time
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from src.database import get_db
from src.database.models import Company, JobPosting
from src.scrapers import LLMPlaywrightScraper

# Setup detailed logging
log_dir = Path("data/logs")
log_dir.mkdir(parents=True, exist_ok=True)

log_file = log_dir / f"llm_scraping_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class ScrapingStatistics:
    """Track detailed scraping statistics."""

    def __init__(self):
        self.start_time = time.time()
        self.total_companies = 0
        self.attempted = 0
        self.successful = 0
        self.failed = 0
        self.skipped = 0
        self.total_jobs_found = 0
        self.total_jobs_saved = 0
        self.company_results = []

    def add_result(self, company_name: str, status: str, jobs_found: int, jobs_saved: int, duration: float, error: str = None):
        """Add a company scraping result."""
        self.attempted += 1

        if status == "success":
            self.successful += 1
            self.total_jobs_found += jobs_found
            self.total_jobs_saved += jobs_saved
        elif status == "failed":
            self.failed += 1
        elif status == "skipped":
            self.skipped += 1

        self.company_results.append({
            "company": company_name,
            "status": status,
            "jobs_found": jobs_found,
            "jobs_saved": jobs_saved,
            "duration": duration,
            "error": error
        })

    def get_elapsed_time(self) -> float:
        """Get elapsed time in seconds."""
        return time.time() - self.start_time

    def print_progress(self):
        """Print current progress."""
        elapsed = self.get_elapsed_time()
        avg_time = elapsed / self.attempted if self.attempted > 0 else 0
        remaining = (self.total_companies - self.attempted) * avg_time

        logger.info(f"\n{'='*70}")
        logger.info(f"PROGRESS: {self.attempted}/{self.total_companies} companies processed")
        logger.info(f"Success: {self.successful} | Failed: {self.failed} | Skipped: {self.skipped}")
        logger.info(f"Jobs found: {self.total_jobs_found} | Jobs saved: {self.total_jobs_saved}")
        logger.info(f"Elapsed: {elapsed/60:.1f}m | Est. remaining: {remaining/60:.1f}m")
        logger.info(f"{'='*70}\n")

    def print_final_report(self):
        """Print final statistics report."""
        elapsed = self.get_elapsed_time()

        logger.info(f"\n{'='*70}")
        logger.info(f"FINAL REPORT - LLM Web Scraper")
        logger.info(f"{'='*70}")
        logger.info(f"Total companies: {self.total_companies}")
        logger.info(f"Attempted: {self.attempted}")
        logger.info(f"Successful: {self.successful} ({self.successful/self.attempted*100:.1f}%)" if self.attempted > 0 else "Successful: 0")
        logger.info(f"Failed: {self.failed}")
        logger.info(f"Skipped: {self.skipped}")
        logger.info(f"\nJobs Statistics:")
        logger.info(f"Total jobs found: {self.total_jobs_found}")
        logger.info(f"Total jobs saved: {self.total_jobs_saved}")
        logger.info(f"Avg jobs per successful company: {self.total_jobs_found/self.successful:.1f}" if self.successful > 0 else "Avg: N/A")
        logger.info(f"\nTiming:")
        logger.info(f"Total time: {elapsed/60:.1f} minutes")
        logger.info(f"Avg time per company: {elapsed/self.attempted:.1f}s" if self.attempted > 0 else "Avg: N/A")

        # Top performers
        if self.company_results:
            logger.info(f"\nTop 10 Companies by Jobs Found:")
            sorted_results = sorted(
                [r for r in self.company_results if r["status"] == "success"],
                key=lambda x: x["jobs_found"],
                reverse=True
            )[:10]

            for i, result in enumerate(sorted_results, 1):
                logger.info(f"  {i}. {result['company']}: {result['jobs_found']} jobs ({result['duration']:.1f}s)")

        # Failures
        failed_results = [r for r in self.company_results if r["status"] == "failed"]
        if failed_results:
            logger.info(f"\nFailed Companies ({len(failed_results)}):")
            for result in failed_results[:10]:  # Show first 10
                error_msg = result['error'][:50] if result['error'] else "Unknown error"
                logger.info(f"  - {result['company']}: {error_msg}")

        logger.info(f"\nLog file saved to: {log_file}")
        logger.info(f"{'='*70}\n")


def scrape_company(company: Company, db: Session, stats: ScrapingStatistics) -> int:
    """Scrape jobs for a single company with detailed logging.

    Args:
        company: Company object from database
        db: Database session
        stats: Statistics tracker

    Returns:
        Number of jobs saved
    """
    start_time = time.time()

    if not company.website:
        logger.warning(f"⊘ Skipping {company.name} - no website URL")
        stats.add_result(company.name, "skipped", 0, 0, 0)
        return 0

    logger.info(f"\n{'─'*70}")
    logger.info(f"🔍 Scraping: {company.name}")
    logger.info(f"   URL: {company.website}")
    logger.info(f"   Progress: {stats.attempted + 1}/{stats.total_companies}")

    try:
        with LLMPlaywrightScraper() as scraper:
            jobs = scraper.scrape_company(company.name, company.website)

        duration = time.time() - start_time

        if not jobs:
            logger.warning(f"⚠️  No jobs found for {company.name} (took {duration:.1f}s)")
            stats.add_result(company.name, "success", 0, 0, duration)
            return 0

        logger.info(f"✓ Found {len(jobs)} jobs for {company.name}")

        # Save jobs to database
        saved_count = 0
        duplicate_count = 0

        for job_data in jobs:
            # Check if job already exists
            existing = db.query(JobPosting).filter(
                JobPosting.url == job_data.url
            ).first()

            if existing:
                duplicate_count += 1
                continue

            # Create job posting
            job = JobPosting(
                company_id=company.id,
                **job_data.to_dict(),
            )
            db.add(job)
            saved_count += 1

        db.commit()

        logger.info(f"💾 Saved {saved_count} new jobs ({duplicate_count} duplicates)")
        logger.info(f"⏱️  Duration: {duration:.1f}s")

        stats.add_result(company.name, "success", len(jobs), saved_count, duration)
        return saved_count

    except Exception as e:
        duration = time.time() - start_time
        error_msg = str(e)
        logger.error(f"❌ Error scraping {company.name}: {error_msg}")
        logger.debug(f"   Traceback:", exc_info=True)
        stats.add_result(company.name, "failed", 0, 0, duration, error_msg)
        return 0


def main():
    """Scrape all companies with LLM scraper and collect statistics."""
    logger.info(f"\n{'='*70}")
    logger.info(f"LLM-Powered Web Scraper - Batch Processing")
    logger.info(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Model: llama3.2:3b")
    logger.info(f"{'='*70}\n")

    db = next(get_db())
    stats = ScrapingStatistics()

    # Get all companies with websites
    companies = db.query(Company).filter(
        Company.website.isnot(None)
    ).order_by(Company.name).all()

    stats.total_companies = len(companies)
    logger.info(f"Found {stats.total_companies} companies with websites to scrape\n")

    # Process each company
    for i, company in enumerate(companies, 1):
        try:
            scrape_company(company, db, stats)

            # Print progress every 10 companies
            if i % 10 == 0:
                stats.print_progress()

        except KeyboardInterrupt:
            logger.warning("\n\n⚠️  Scraping interrupted by user")
            break
        except Exception as e:
            logger.error(f"Unexpected error processing {company.name}: {e}")
            continue

    # Print final report
    stats.print_final_report()


if __name__ == "__main__":
    main()
