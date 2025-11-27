#!/usr/bin/env python3
"""Test self-healing for Buffer company."""

import logging
from src.infrastructure.database import get_session, Company
from src.application.scraping.orchestrator import ScraperService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_buffer_self_healing():
    """Test self-healing for Buffer."""
    with get_session() as db:
        scraper_service = ScraperService(db)

        # Get Buffer
        buffer = db.query(Company).filter(Company.name == 'Buffer').first()
        if not buffer:
            logger.error("Buffer not found in database")
            return

        logger.info(f"Testing self-healing for: {buffer.name}")
        logger.info(f"Current config:")
        logger.info(f"  Website: {buffer.website}")
        logger.info(f"  Domain: {buffer.domain}")
        logger.info(f"  Board Type: {buffer.board_type}")
        logger.info(f"  Board Identifier: {buffer.board_identifier}")
        logger.info("")

        # Attempt to scrape - should trigger 404 and self-healing
        logger.info("🔄 Attempting to scrape (expecting 404 and self-healing)...")
        jobs, auto_configured = scraper_service.auto_configure_and_scrape_company(buffer)

        logger.info("")
        logger.info("=" * 80)
        logger.info(f"✅ Scraping complete!")
        logger.info(f"  Jobs found: {len(jobs)}")
        logger.info(f"  Auto-configured: {auto_configured}")
        logger.info("")
        logger.info(f"Final config:")
        logger.info(f"  Website: {buffer.website}")
        logger.info(f"  Domain: {buffer.domain}")
        logger.info(f"  Board Type: {buffer.board_type}")
        logger.info(f"  Board Identifier: {buffer.board_identifier}")
        logger.info(f"  Status: {buffer.status}")
        logger.info(f"  Last Error: {buffer.last_error[:200] if buffer.last_error else None}")
        logger.info("=" * 80)

        if len(jobs) > 0:
            logger.info("")
            logger.info(f"🎉 Self-healing SUCCESS! Found {len(jobs)} jobs")
            logger.info("Sample jobs:")
            for job in jobs[:3]:
                logger.info(f"  - {job.title} ({job.location})")
        elif buffer.last_error and "UNSUPPORTED_ATS" in buffer.last_error:
            logger.info("")
            logger.info("ℹ️  Detected unsupported ATS, fell back to LLM scraper")
        else:
            logger.warning("")
            logger.warning("⚠️  Self-healing did not complete successfully")


if __name__ == "__main__":
    test_buffer_self_healing()
