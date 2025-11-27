#!/usr/bin/env python3
"""Test the LLM scraper with a simpler company (GitLab via Greenhouse)."""

import logging
from src.infrastructure.scrapers import LLMPlaywrightScraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Test with GitLab which uses Greenhouse (simpler HTML structure)
test_cases = [
    ("GitLab", "https://boards.greenhouse.io/gitlab"),
]

MODEL = "qwen2.5-coder:14b"

for company_name, careers_url in test_cases:
    logger.info(f"\n{'='*60}")
    logger.info(f"Testing {company_name}")
    logger.info(f"{'='*60}")

    try:
        with LLMPlaywrightScraper(model=MODEL) as scraper:
            jobs = scraper.scrape_company(company_name, careers_url)

            logger.info(f"\nFound {len(jobs)} jobs for {company_name}")

            if jobs:
                logger.info("\nFirst 5 jobs:")
                for i, job in enumerate(jobs[:5], 1):
                    logger.info(f"\n{i}. {job.title}")
                    logger.info(f"   URL: {job.url}")
                    logger.info(f"   Location: {job.location}")
                    logger.info(f"   Remote: {job.remote_policy}")
                    if job.tech_stack:
                        logger.info(f"   Tech: {', '.join(job.tech_stack)}")
                    if job.description:
                        logger.info(f"   Description: {job.description[:100]}...")
            else:
                logger.warning(f"No jobs found for {company_name}")

    except Exception as e:
        logger.error(f"Error testing {company_name}: {e}", exc_info=True)
