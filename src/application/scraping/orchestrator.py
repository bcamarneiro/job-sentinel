"""Scraper service for scraping orchestration."""

import logging
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx
import requests

from src.infrastructure.database.models import Company
from src.infrastructure.scrapers import (
    BambooHRScraper,
    GenericPlaywrightScraper,
    GreenhouseScraper,
    LeverScraper,
    WorkableScraper,
)
from src.infrastructure.scrapers.base import BaseScraper, JobData
from src.core.interfaces.base_service import BaseService

logger = logging.getLogger(__name__)


def _get_board_detection_service(db):
    """Lazy import BoardDetectionService to avoid circular imports."""
    from src.application.scraping.board_detection import BoardDetectionService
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
        except (requests.exceptions.HTTPError, httpx.HTTPStatusError) as e:
            error_msg = str(e)

            # Categorize HTTP errors (handle both requests and httpx)
            if isinstance(e, requests.exceptions.HTTPError):
                status_code = e.response.status_code
            else:  # httpx.HTTPStatusError
                status_code = e.response.status_code

            if status_code == 404:
                error_type = "http_404"
            elif status_code == 403:
                error_type = "http_403"
            elif status_code >= 500:
                error_type = "http_server_error"
            else:
                error_type = "http_error"

            logger.error(f"HTTP error scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type, needs_url_fix=True)

                # Attempt URL healing and retry for 404/403 errors
                if error_type in ("http_404", "http_403"):
                    healed_jobs = self._attempt_url_healing_and_retry(company, progress_callback)
                    if healed_jobs:
                        return healed_jobs

            return []
        except (requests.exceptions.Timeout, httpx.TimeoutException) as e:
            error_msg = f"Request timeout: {str(e)}"
            error_type = "timeout"
            logger.error(f"Timeout scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type)

            return []
        except (requests.exceptions.ConnectionError, httpx.ConnectError) as e:
            error_msg = f"Connection error: {str(e)}"
            error_type = "connection_error"
            logger.error(f"Connection error scraping {company_name}: {e}")

            if company:
                self._record_error(company, error_msg, error_type, needs_url_fix=True)

                # Attempt URL healing and retry for connection errors
                healed_jobs = self._attempt_url_healing_and_retry(company, progress_callback)
                if healed_jobs:
                    return healed_jobs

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
        """Record scraping error in company record with retry on database locks.

        Args:
            company: Company database object
            error_msg: Error message
            error_type: Type of error (http_404, timeout, etc.)
            needs_url_fix: Whether URL needs to be fixed
        """
        import time

        company.last_error = error_msg[:1000]  # Truncate long errors
        company.last_error_at = datetime.utcnow()
        company.error_type = error_type
        company.needs_url_fix = needs_url_fix
        company.status = "error"
        company.scrape_fail_count += 1

        # Retry flush on database locks
        max_retries = 3
        retry_delay = 0.1
        for attempt in range(max_retries):
            try:
                self.db.flush()
                logger.info(f"Recorded error for {company.name}: {error_type}")
                break
            except Exception as e:
                if attempt < max_retries - 1 and "database is locked" in str(e).lower():
                    logger.warning(f"Database locked, retrying... (attempt {attempt + 1}/{max_retries})")
                    self.db.rollback()
                    time.sleep(retry_delay)
                    retry_delay *= 2
                    # Re-apply changes after rollback
                    company.last_error = error_msg[:1000]
                    company.last_error_at = datetime.utcnow()
                    company.error_type = error_type
                    company.needs_url_fix = needs_url_fix
                    company.status = "error"
                    company.scrape_fail_count += 1
                else:
                    logger.error(f"Failed to record error after {max_retries} attempts: {e}")
                    raise

    def _attempt_url_healing_and_retry(
        self, company: Company, progress_callback=None
    ) -> list[JobData]:
        """Attempt to heal company URL and retry scraping.

        Args:
            company: Company database object
            progress_callback: Optional callback for progress updates

        Returns:
            List of JobData if healing and retry successful, empty list otherwise
        """
        def log_progress(stage: str, message: str, data: dict = None):
            """Helper to log progress via callback and logger."""
            logger.info(f"[{stage}] {message}")
            if progress_callback:
                progress_callback(stage, message, data or {})

        log_progress("healing", f"🔄 Attempting URL healing for {company.name}...")

        # Import URL healing service (lazy to avoid circular imports)
        from src.application.discovery.url_healing import URLHealingService
        healing_service = URLHealingService(self.db)

        # Attempt to heal the URL
        success, new_url = healing_service.heal_company_url(company)

        if not success or not new_url:
            log_progress("healing", f"❌ URL healing failed for {company.name}")
            return []

        log_progress("healing", f"✅ Healed URL: {new_url}")

        # Re-detect board type with new URL
        log_progress("config", f"🔍 Re-detecting board type for healed URL...")
        board_detection_service = _get_board_detection_service(self.db)

        # Clear old configuration to force re-detection
        # CRITICAL: Update company.website to the healed URL so board detection uses it
        company.website = new_url
        company.board_type = None
        company.board_identifier = None
        self.db.flush()

        detection_success, detection_message = board_detection_service.detect_and_configure_company(company)

        if not detection_success:
            log_progress("config", f"❌ Board detection failed: {detection_message}")
            return []

        log_progress("config", f"✅ Re-configured: {company.board_type} ({company.board_identifier})")
        self.db.commit()

        # Retry scraping with new configuration
        log_progress("fetch", f"🔄 Retrying scrape with healed configuration...")

        try:
            jobs = self.scrape_company(
                company_name=company.name,
                board_type=company.board_type,
                board_identifier=company.board_identifier,
                company=company,
                progress_callback=progress_callback,
            )

            if jobs:
                log_progress("complete", f"✅ Self-healing successful: {len(jobs)} jobs found", {
                    "job_count": len(jobs),
                    "auto_healed": True
                })

            return jobs

        except Exception as e:
            log_progress("error", f"❌ Retry after healing failed: {str(e)}")
            logger.error(f"Retry after healing failed for {company.name}: {e}")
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
