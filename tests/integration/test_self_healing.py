#!/usr/bin/env python3
"""Test script to verify unsupported ATS detection and LLM scraper fallback."""

import logging
from src.infrastructure.database.session import get_db
from src.application.company.service import CompanyService
from src.application.scraping.board_detection import BoardDetectionService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_unsupported_ats_fallback():
    """Test unsupported ATS detection and automatic LLM scraper fallback."""
    db = next(get_db())
    company_service = CompanyService(db)
    board_detection_service = BoardDetectionService(db)

    # Get Netflix (uses Eightfold - unsupported)
    netflix = company_service.get_company_by_id(23)
    if not netflix:
        logger.error("Netflix not found in database")
        return

    logger.info(f"Testing unsupported ATS detection for: {netflix.name}")
    logger.info(f"Current config:")
    logger.info(f"  Website: {netflix.domain}")
    logger.info(f"  Board Type: {netflix.board_type}")
    logger.info(f"  Board Identifier: {netflix.board_identifier}")
    logger.info("")

    # Reset Netflix to force re-detection
    netflix.website = "https://netflix.com/jobs"
    netflix.board_type = None
    netflix.board_identifier = None
    db.commit()

    logger.info("Reset Netflix configuration to trigger detection")
    logger.info("")

    # Try to detect and configure - should detect Eightfold as unsupported
    # and fall back to generic (LLM) scraper
    success, message = board_detection_service.detect_and_configure_company(netflix)

    # Commit the changes to persist them
    db.commit()

    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Detection result: {message}")
    logger.info(f"Success: {success}")
    logger.info("")
    logger.info(f"Final config:")
    logger.info(f"  Website: {netflix.website}")
    logger.info(f"  Board Type: {netflix.board_type}")
    logger.info(f"  Board Identifier: {netflix.board_identifier}")
    logger.info(f"  Last Error: {netflix.last_error}")
    logger.info(f"  Error Type: {netflix.error_type}")
    logger.info("=" * 60)

    if netflix.board_type == "generic":
        logger.info("")
        logger.info("✅ SUCCESS: Unsupported ATS detected, fell back to LLM scraper")
        logger.info("📊 Run 'python -m src.cli.commands ats-stats' to see statistics")
    else:
        logger.warning("⚠️  Expected board_type to be 'generic' for LLM scraper fallback")


if __name__ == "__main__":
    test_unsupported_ats_fallback()
