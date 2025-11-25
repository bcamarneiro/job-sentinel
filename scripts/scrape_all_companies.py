#!/usr/bin/env python3
"""Batch scrape all companies in the database."""

import logging
from sqlalchemy.orm import Session

from src.database import get_db
from src.database.models import Company, JobPosting
from src.scrapers import GenericPlaywrightScraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def scrape_company(company: Company, db: Session) -> int:
    """Scrape jobs for a single company.

    Args:
        company: Company object from database
        db: Database session

    Returns:
        Number of jobs found
    """
    if not company.website:
        logger.warning(f"Skipping {company.name} - no website URL")
        return 0

    logger.info(f"Scraping {company.name} ({company.website})")

    # Try GenericPlaywrightScraper for all companies
    try:
        with GenericPlaywrightScraper() as scraper:
            jobs = scraper.scrape_company(company.name, company.website)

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
            logger.info(f"Saved {saved_count} new jobs for {company.name}")
            return saved_count
    except Exception as e:
        logger.error(f"Error scraping {company.name}: {e}")

    return 0


def main():
    """Scrape all companies in the database."""
    db = next(get_db())

    # Get all companies with websites
    companies = db.query(Company).filter(Company.website.isnot(None)).all()

    logger.info(f"Found {len(companies)} companies with websites to scrape")

    total_jobs = 0
    successful = 0
    failed = 0

    for i, company in enumerate(companies, 1):
        logger.info(f"[{i}/{len(companies)}] Processing {company.name}")

        try:
            job_count = scrape_company(company, db)
            if job_count > 0:
                total_jobs += job_count
                successful += 1
            else:
                failed += 1
        except Exception as e:
            logger.error(f"Failed to scrape {company.name}: {e}")
            failed += 1
            continue

    logger.info(f"\n{'='*60}")
    logger.info(f"Scraping complete!")
    logger.info(f"Total companies: {len(companies)}")
    logger.info(f"Successful: {successful}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Total jobs found: {total_jobs}")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    main()
