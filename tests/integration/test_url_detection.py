#!/usr/bin/env python3
"""Test URL detection logic."""

import logging
from src.infrastructure.database import get_session, Company
from src.application.scraping.board_detection import BoardDetectionService

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_url_detection():
    """Test URL detection for Buffer with healed URL."""
    with get_session() as db:
        board_detection = BoardDetectionService(db)

        # Get Buffer
        buffer = db.query(Company).filter(Company.name == 'Buffer').first()
        if not buffer:
            logger.error("Buffer not found")
            return

        # Show current website
        logger.info(f"Current website: {buffer.website}")

        # Manually set to healed URL
        buffer.website = "https://buffer.com/jobs"
        buffer.board_type = None
        buffer.board_identifier = None
        db.flush()

        logger.info(f"Updated website to: {buffer.website}")

        # Test detect_from_url directly
        board_type, board_identifier = board_detection.detect_from_url(buffer.website)
        logger.info(f"detect_from_url result: board_type={board_type}, board_identifier={board_identifier}")

        # Now try full detection
        logger.info("Running full detection...")
        success, message = board_detection.detect_and_configure_company(buffer)

        logger.info(f"Detection result: success={success}, message={message}")
        logger.info(f"Final config: board_type={buffer.board_type}, board_identifier={buffer.board_identifier}")

if __name__ == "__main__":
    test_url_detection()
