"""Scraper service for scraping orchestration."""

import logging
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import requests

from src.database.models import Company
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


def _get_board_detection_service(db):
    """Lazy import BoardDetectionService to avoid circular imports."""
    from src.services.board_detection import BoardDetectionService
    return BoardDetectionService(db)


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

    def auto_configure_and_scrape_company(
        self, company: Company, progress_callback=None
    ) -> tuple[list[JobData], bool]:
        """Automatically detect board configuration and scrape a company.

        If company lacks board configuration, attempts to auto-detect it first.

        Args:
            company: Company database object
            progress_callback: Optional callback function(stage, message, data) for progress updates

        Returns:
            Tuple of (list of JobData objects, whether auto-configuration occurred)
        """
        auto_configured = False

        def log_progress(stage: str, message: str, data: dict = None):
            """Helper to log progress via callback and logger."""
            logger.info(f"[{stage}] {message}")
            if progress_callback:
                progress_callback(stage, message, data or {})

        log_progress("init", f"Starting scrape for {company.name}", {"company": company.name})

        # Check if company needs board configuration
        if not company.board_type or not company.board_identifier:
            log_progress("config", "Board configuration missing, attempting auto-detection...")

            # Use BoardDetectionService to auto-configure
            board_detection_service = _get_board_detection_service(self.db)
            success, message = board_detection_service.detect_and_configure_company(
                company
            )

            if success:
                log_progress("config", f"Auto-configured: {company.board_type} ({company.board_identifier})", {
                    "board_type": company.board_type,
                    "board_identifier": company.board_identifier
                })
                auto_configured = True
                self.db.commit()  # Commit the configuration
            else:
                error_msg = f"Could not auto-configure board: {message}"
                log_progress("error", error_msg, {"error": message})
                self._record_error(company, error_msg, "board_config_failed")
                return [], auto_configured
        else:
            log_progress("config", f"Using existing configuration: {company.board_type} ({company.board_identifier})", {
                "board_type": company.board_type,
                "board_identifier": company.board_identifier
            })

        # Now scrape with the board configuration
        log_progress("scrape", f"Initializing {company.board_type} scraper...")

        jobs = self.scrape_company(
            company_name=company.name,
            board_type=company.board_type,
            board_identifier=company.board_identifier,
            company=company,
            progress_callback=progress_callback,
        )

        log_progress("complete", f"Scraping complete: {len(jobs)} jobs found", {
            "job_count": len(jobs)
        })

        return jobs, auto_configured

    def scrape_company(
        self,
        company_name: str,
        board_type: str,
        board_identifier: str,
        company: Optional[Company] = None,
        progress_callback=None,
    ) -> list[JobData]:
        """Scrape jobs for a company.

        Args:
            company_name: Name of the company
            board_type: Type of job board
            board_identifier: Board-specific identifier (domain, board ID, etc.)
            company: Optional Company database object for error tracking
            progress_callback: Optional callback function(stage, message, data) for progress updates

        Returns:
            List of JobData objects
        """
        def log_progress(stage: str, message: str, data: dict = None):
            """Helper to log progress via callback and logger."""
            if progress_callback:
                progress_callback(stage, message, data or {})

        try:
            log_progress("fetch", f"Fetching jobs from {board_type} board...")

            with self.get_scraper(board_type) as scraper:
                jobs = scraper.scrape_company(company_name, board_identifier)
                logger.info(f"Scraped {len(jobs)} jobs from {company_name}")

                log_progress("parse", f"Parsed {len(jobs)} jobs from response")

                # Clear any previous errors on success
                if company:
                    company.last_error = None
                    company.last_error_at = None
                    company.error_type = None
                    company.needs_url_fix = False
                    company.status = "active"
                    self.db.flush()

                return jobs
        except ValueError as e:
            error_msg = str(e)
            error_type = "invalid_board_type"
            logger.error(f"Invalid board type for {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type)

            return []
        except requests.exceptions.HTTPError as e:
            error_msg = str(e)

            # Categorize HTTP errors
            if e.response.status_code == 404:
                error_type = "http_404"
            elif e.response.status_code == 403:
                error_type = "http_403"
            elif e.response.status_code >= 500:
                error_type = "http_server_error"
            else:
                error_type = "http_error"

            logger.error(f"HTTP error scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type, needs_url_fix=True)

            return []
        except requests.exceptions.Timeout as e:
            error_msg = f"Request timeout: {str(e)}"
            error_type = "timeout"
            logger.error(f"Timeout scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type)

            return []
        except requests.exceptions.ConnectionError as e:
            error_msg = f"Connection error: {str(e)}"
            error_type = "connection_error"
            logger.error(f"Connection error scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type, needs_url_fix=True)

            return []
        except Exception as e:
            error_msg = str(e)
            error_type = "unknown_error"
            logger.error(f"Error scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type)

            return []

    def _record_error(
        self,
        company: Company,
        error_msg: str,
        error_type: str,
        needs_url_fix: bool = False,
    ) -> None:
        """Record scraping error in company record.

        Args:
            company: Company database object
            error_msg: Error message
            error_type: Type of error (http_404, timeout, etc.)
            needs_url_fix: Whether URL needs to be fixed
        """
        company.last_error = error_msg[:1000]  # Truncate long errors
        company.last_error_at = datetime.utcnow()
        company.error_type = error_type
        company.needs_url_fix = needs_url_fix
        company.status = "error"
        company.scrape_fail_count += 1

        self.db.flush()
        logger.info(f"Recorded error for {company.name}: {error_type}")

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
