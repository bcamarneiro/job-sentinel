#!/usr/bin/env python3
"""Async batch scraper for all companies in the database."""

import asyncio
import logging
from typing import List
from sqlalchemy.orm import Session

from src.database import get_db
from src.database.models import Company, JobPosting
from src.scrapers import GenericPlaywrightScraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def scrape_company_async(company: Company, db: Session, semaphore: asyncio.Semaphore) -> tuple[str, int]:
    """Scrape jobs for a single company asynchronously.

    Args:
        company: Company object from database
        db: Database session
        semaphore: Semaphore to limit concurrent scraping

    Returns:
        Tuple of (company_name, job_count)
    """
    async with semaphore:
        if not company.website:
            logger.warning(f"Skipping {company.name} - no website URL")
            return (company.name, 0)

        logger.info(f"Scraping {company.name} ({company.website})")

        try:
            # Run the scraper in a thread pool since Playwright is sync
            loop = asyncio.get_event_loop()
            jobs = await loop.run_in_executor(
                None,
                lambda: scrape_company_sync(company.name, company.website)
            )

            if jobs:
                logger.info(f"Found {len(jobs)} jobs for {company.name}")

                # Save jobs to database
                saved_count = 0
                for job_data in jobs:
                    # Check if job already exists
                    existing = db.query(JobPosting).filter(JobPosting.url == job_data.url).first()
                    if existing:
                        continue

                    # Create job posting
                    job = JobPosting(
                        company_id=company.id,
                        **job_data.to_dict(),
                    )
                    db.add(job)
                    saved_count += 1

                db.commit()
                logger.info(f"✓ Saved {saved_count} new jobs for {company.name}")
                return (company.name, saved_count)
            else:
                logger.warning(f"No jobs found for {company.name}")
                return (company.name, 0)

        except Exception as e:
            logger.error(f"Error scraping {company.name}: {e}")
            return (company.name, 0)


def scrape_company_sync(company_name: str, website: str) -> list:
    """Synchronous scraping function to be run in thread pool."""
    with GenericPlaywrightScraper() as scraper:
        return scraper.scrape_company(company_name, website)


async def scrape_all_companies(companies: List[Company], db: Session, max_concurrent: int = 5):
    """Scrape all companies concurrently with a limit.

    Args:
        companies: List of Company objects
        db: Database session
        max_concurrent: Maximum number of concurrent scraping tasks
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    logger.info(f"Starting async scraping with max {max_concurrent} concurrent tasks")

    # Create tasks for all companies
    tasks = [
        scrape_company_async(company, db, semaphore)
        for company in companies
    ]

    # Run all tasks and gather results
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Process results
    total_jobs = 0
    successful = 0
    failed = 0

    for result in results:
        if isinstance(result, Exception):
            logger.error(f"Task failed with exception: {result}")
            failed += 1
        else:
            company_name, job_count = result
            if job_count > 0:
                total_jobs += job_count
                successful += 1
            else:
                failed += 1

    return total_jobs, successful, failed


def main():
    """Main function to scrape all companies."""
    db = next(get_db())

    # Get all companies with websites
    companies = db.query(Company).filter(Company.website.isnot(None)).all()

    logger.info(f"Found {len(companies)} companies with websites to scrape")

    # Run async scraping
    total_jobs, successful, failed = asyncio.run(
        scrape_all_companies(companies, db, max_concurrent=10)
    )

    logger.info(f"\n{'='*60}")
    logger.info(f"Scraping complete!")
    logger.info(f"Total companies: {len(companies)}")
    logger.info(f"Successful: {successful}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Total jobs found: {total_jobs}")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    main()
