#!/usr/bin/env python3
"""Test the LLM-powered scraper on a real company."""

import logging
from src.infrastructure.scrapers import LLMPlaywrightScraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Test with a company that has a simple career page
test_cases = [
    ("Stripe", "https://stripe.com/jobs/search"),
    # ("Vercel", "https://vercel.com/careers"),
    # ("Linear", "https://linear.app/careers"),
]

# Use qwen2.5-coder:14b for better structured extraction
# You can also try: qwen2.5:7b, llama3:latest, or dolphin-mistral:latest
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
                logger.info("\nFirst 3 jobs:")
                for i, job in enumerate(jobs[:3], 1):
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
        logger.error(f"Error testing {company_name}: {e}")
