"""Scraper service for scraping orchestration."""

import logging
from typing import Optional
from urllib.parse import urlparse

from src.scrapers import (
    BambooHRScraper,
    GenericPlaywrightScraper,
    GreenhouseScraper,
    LeverScraper,
    WorkableScraper,
)
from src.scrapers.base import BaseScraper, JobData
from src.services.base import BaseService

logger = logging.getLogger(__name__)


class ScraperService(BaseService):
    """Service for scraper orchestration."""

    def get_scraper(self, board_type: str) -> BaseScraper:
        """Get appropriate scraper instance for board type.

        Args:
            board_type: Type of job board (greenhouse, lever, etc.)

        Returns:
            Scraper instance

        Raises:
            ValueError: If board type is not supported
        """
        board_type = board_type.lower()

        scraper_map = {
            "greenhouse": GreenhouseScraper,
            "lever": LeverScraper,
            "workable": WorkableScraper,
            "bamboohr": BambooHRScraper,
            "generic": GenericPlaywrightScraper,
        }

        scraper_class = scraper_map.get(board_type)
        if not scraper_class:
            raise ValueError(f"Unsupported board type: {board_type}")

        return scraper_class()

    def scrape_company(
        self,
        company_name: str,
        board_type: str,
        board_identifier: str,
    ) -> list[JobData]:
        """Scrape jobs for a company.

        Args:
            company_name: Name of the company
            board_type: Type of job board
            board_identifier: Board-specific identifier (domain, board ID, etc.)

        Returns:
            List of JobData objects
        """
        try:
            with self.get_scraper(board_type) as scraper:
                jobs = scraper.scrape_company(company_name, board_identifier)
                logger.info(f"Scraped {len(jobs)} jobs from {company_name}")
                return jobs
        except Exception as e:
            logger.error(f"Error scraping {company_name}: {e}")
            return []

    def detect_board_type(self, url: str) -> Optional[str]:
        """Detect job board type from URL.

        Args:
            url: URL to analyze

        Returns:
            Board type or None if not detected
        """
        url_lower = url.lower()

        if "greenhouse.io" in url_lower or "greenhouse" in url_lower:
            return "greenhouse"
        elif "lever.co" in url_lower or "jobs.lever.co" in url_lower:
            return "lever"
        elif "workable.com" in url_lower:
            return "workable"
        elif "bamboohr.com" in url_lower:
            return "bamboohr"
        else:
            return None

    def extract_board_identifier(self, url: str, board_type: str) -> Optional[str]:
        """Extract board identifier from URL.

        Args:
            url: URL to parse
            board_type: Type of board

        Returns:
            Board identifier or None
        """
        try:
            parsed = urlparse(url)

            if board_type == "greenhouse":
                # Extract from boards.greenhouse.io/company or company.greenhouse.io
                if "boards.greenhouse.io" in parsed.netloc:
                    return parsed.path.split("/")[1] if len(parsed.path.split("/")) > 1 else None
                else:
                    return parsed.netloc.split(".")[0]

            elif board_type == "lever":
                # Extract from jobs.lever.co/company
                if "jobs.lever.co" in parsed.netloc:
                    return parsed.path.split("/")[1] if len(parsed.path.split("/")) > 1 else None
                else:
                    return parsed.netloc.split(".")[0]

            elif board_type == "workable":
                # Extract from company.workable.com or apply.workable.com/company
                if "apply.workable.com" in parsed.netloc:
                    return parsed.path.split("/")[1] if len(parsed.path.split("/")) > 1 else None
                else:
                    return parsed.netloc.split(".")[0]

            elif board_type == "bamboohr":
                # Extract from company.bamboohr.com/careers
                return parsed.netloc.split(".")[0]

        except Exception as e:
            logger.error(f"Error extracting board identifier from {url}: {e}")

        return None
