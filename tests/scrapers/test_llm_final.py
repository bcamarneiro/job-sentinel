#!/usr/bin/env python3
"""Final test of the LLM scraper with multiple companies."""

import logging
from src.infrastructure.scrapers import LLMPlaywrightScraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Test with multiple companies
test_companies = [
    ("GitLab", "https://boards.greenhouse.io/gitlab"),
    ("Stripe", "https://stripe.com/jobs/search"),
]

logger.info("="*60)
logger.info("Testing LLM-Powered Web Scraper")
logger.info("="*60)

total_jobs = 0

with LLMPlaywrightScraper() as scraper:
    for company_name, careers_url in test_companies:
        logger.info(f"\nTesting {company_name}...")

        try:
            jobs = scraper.scrape_company(company_name, careers_url)
            total_jobs += len(jobs)

            logger.info(f"✓ Found {len(jobs)} jobs for {company_name}")

            if jobs:
                # Show first 2 jobs
                for i, job in enumerate(jobs[:2], 1):
                    logger.info(f"\n  {i}. {job.title}")
                    logger.info(f"     URL: {job.url}")
                    logger.info(f"     Location: {job.location}")
                    logger.info(f"     Remote: {job.remote_policy}")
                    if job.tech_stack:
                        logger.info(f"     Tech: {', '.join(job.tech_stack[:5])}")

        except Exception as e:
            logger.error(f"✗ Error testing {company_name}: {e}")

logger.info(f"\n{'='*60}")
logger.info(f"Total jobs extracted: {total_jobs}")
logger.info(f"{'='*60}")
