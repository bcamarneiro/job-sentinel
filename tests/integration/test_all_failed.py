#!/usr/bin/env python3
"""Test self-healing for all failed companies."""

import logging
from src.infrastructure.database import get_session, Company
from src.application.scraping.orchestrator import ScraperService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_failed_companies():
    """Test self-healing for failed companies."""
    # Company IDs from the original test: Buffer, Automattic, SafetyWing, Designity, Filestage
    company_ids = [18, 19, 20, 21, 24]

    with get_session() as db:
        scraper_service = ScraperService(db)

        for company_id in company_ids:
            company = db.query(Company).filter(Company.id == company_id).first()
            if not company:
                logger.warning(f"Company ID {company_id} not found")
                continue

            logger.info("=" * 80)
            logger.info(f"Testing: {company.name} (ID: {company.id})")
            logger.info(f"  Current Website: {company.website}")
            logger.info(f"  Current Board Type: {company.board_type}")
            logger.info(f"  Current Board Identifier: {company.board_identifier}")
            logger.info("")

            # Attempt to scrape
            try:
                jobs, auto_configured = scraper_service.auto_configure_and_scrape_company(company)

                logger.info("")
                logger.info(f"Results for {company.name}:")
                logger.info(f"  Jobs found: {len(jobs)}")
                logger.info(f"  Auto-configured: {auto_configured}")
                logger.info(f"  Final Website: {company.website}")
                logger.info(f"  Final Board Type: {company.board_type}")
                logger.info(f"  Final Board Identifier: {company.board_identifier}")
                logger.info(f"  Status: {company.status}")

                if len(jobs) > 0:
                    logger.info(f"  ✅ SUCCESS - Found {len(jobs)} jobs")
                    for job in jobs[:2]:
                        logger.info(f"    - {job.title}")
                elif company.board_type == "generic":
                    logger.info(f"  ✅ Configured generic/LLM scraper (may need Ollama)")
                else:
                    logger.warning(f"  ⚠️  No jobs found and not generic scraper")

            except Exception as e:
                logger.error(f"  ❌ Error: {e}")

            logger.info("")

        logger.info("=" * 80)
        logger.info("Test complete!")

if __name__ == "__main__":
    test_failed_companies()
