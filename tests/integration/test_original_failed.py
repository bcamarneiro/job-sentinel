#!/usr/bin/env python3
"""Test self-healing for originally failed companies."""

import logging
from src.infrastructure.database import get_session, Company
from src.application.scraping.orchestrator import ScraperService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_original_failed():
    """Test self-healing for Automattic, SafetyWing, Designity."""
    company_names = ['Automattic', 'SafetyWing', 'Designity']

    with get_session() as db:
        scraper_service = ScraperService(db)

        for company_name in company_names:
            company = db.query(Company).filter(Company.name == company_name).first()
            if not company:
                logger.warning(f"{company_name} not found")
                continue

            logger.info("=" * 80)
            logger.info(f"Testing: {company.name} (ID: {company.id})")
            logger.info(f"  Before - Website: {company.website}")
            logger.info(f"  Before - Board Type: {company.board_type}")
            logger.info("")

            # Attempt to scrape
            try:
                jobs, auto_configured = scraper_service.auto_configure_and_scrape_company(company)

                logger.info("")
                logger.info(f"Results for {company.name}:")
                logger.info(f"  Jobs found: {len(jobs)}")
                logger.info(f"  Auto-configured: {auto_configured}")
                logger.info(f"  After - Website: {company.website}")
                logger.info(f"  After - Board Type: {company.board_type}")
                logger.info(f"  After - Board Identifier: {company.board_identifier}")
                logger.info(f"  Status: {company.status}")

                if len(jobs) > 0:
                    logger.info(f"  ✅ SUCCESS - Found {len(jobs)} jobs")
                    for job in jobs[:2]:
                        logger.info(f"    - {job.title}")
                elif company.board_type == "generic":
                    logger.info(f"  ✅ Configured generic/LLM scraper")
                else:
                    logger.warning(f"  ⚠️  No jobs found")
                    if company.last_error:
                        logger.warning(f"  Last Error: {company.last_error[:200]}")

            except Exception as e:
                logger.error(f"  ❌ Error: {e}", exc_info=True)

            logger.info("")

        logger.info("=" * 80)
        logger.info("Test complete!")

if __name__ == "__main__":
    test_original_failed()
