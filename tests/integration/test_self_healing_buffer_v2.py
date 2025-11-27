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

        # Reset to broken Workable configuration to trigger self-healing
        logger.info("Setting up broken Workable configuration to test self-healing...")
        buffer.website = "https://apply.workable.com/buffer"
        buffer.board_type = "workable"
        buffer.board_identifier = "buffer"
        buffer.status = "active"
        buffer.last_error = None
        buffer.last_error_at = None
        buffer.error_type = None
        buffer.needs_url_fix = False
        db.commit()

        logger.info(f"Starting config:")
        logger.info(f"  Website: {buffer.website}")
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
        elif buffer.board_type == "generic":
            logger.info("")
            logger.info("✅ Self-healing configured generic/LLM scraper")
            logger.info("(Jobs might be 0 if LLM scraping needs Ollama/actual scraping)")
        else:
            logger.warning("")
            logger.warning("⚠️  Self-healing did not complete successfully")

if __name__ == "__main__":
    test_buffer_self_healing()
