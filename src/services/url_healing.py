"""URL validation and healing service for fixing broken company URLs."""

import logging
import re
from typing import Optional

import requests
from bs4 import BeautifulSoup

from src.database.models import Company
from src.services.base import BaseService

logger = logging.getLogger(__name__)


class URLHealingService(BaseService):
    """Service for validating and healing broken company URLs."""

    def __init__(self, db, brave_search_enabled: bool = False):
        """Initialize URL healing service.

        Args:
            db: Database session
            brave_search_enabled: Whether Brave Search API is available (via MCP)
        """
        super().__init__(db)
        self.brave_search_enabled = brave_search_enabled

    def validate_url(self, url: str, company_name: str) -> tuple[bool, Optional[str], Optional[str]]:
        """Validate if a URL exists and appears to be a job board.

        Args:
            url: URL to validate
            company_name: Name of company for context

        Returns:
            Tuple of (is_valid, error_type, error_message)
        """
        try:
            # Try to fetch the URL
            response = requests.get(url, timeout=10, allow_redirects=True)

            if response.status_code == 404:
                return False, "http_404", f"Page not found: {url}"

            if response.status_code == 403:
                return False, "http_403", f"Access forbidden: {url}"

            if response.status_code >= 500:
                return False, "http_server_error", f"Server error ({response.status_code}): {url}"

            response.raise_for_status()

            # Check if page content looks like a job board
            is_job_board = self._looks_like_job_board(response.text, company_name)

            if not is_job_board:
                return False, "not_job_board", f"URL does not appear to be a job board: {url}"

            return True, None, None

        except requests.exceptions.Timeout:
            return False, "timeout", f"Request timeout: {url}"

        except requests.exceptions.ConnectionError:
            return False, "connection_error", f"Connection error: {url}"

        except Exception as e:
            return False, "unknown_error", f"Error validating URL: {str(e)}"

    def _looks_like_job_board(self, html_content: str, company_name: str) -> bool:
        """Check if HTML content looks like a job board page.

        Args:
            html_content: HTML content to analyze
            company_name: Company name for context

        Returns:
            True if content appears to be a job board
        """
        try:
            soup = BeautifulSoup(html_content, "html.parser")
            text_lower = soup.get_text().lower()

            # Check for common job board indicators
            job_indicators = [
                "job",
                "career",
                "position",
                "opening",
                "apply",
                "hiring",
                "employment",
                "vacancy",
                "role",
            ]

            # Count how many indicators are present
            indicator_count = sum(1 for indicator in job_indicators if indicator in text_lower)

            # Check for specific job board platforms
            platform_indicators = [
                "greenhouse",
                "lever",
                "workable",
                "bamboohr",
                "ashby",
                "job board",
                "careers page",
            ]

            has_platform = any(platform in text_lower for platform in platform_indicators)

            # Check for job listing patterns (divs/sections with job-related classes)
            job_elements = soup.find_all(
                attrs={
                    "class": re.compile(
                        r"(job|position|opening|career|vacancy)", re.IGNORECASE
                    )
                }
            )

            # Validate: needs multiple indicators or platform marker + job elements
            if has_platform and len(job_elements) > 0:
                return True

            if indicator_count >= 3 and len(job_elements) > 0:
                return True

            logger.info(
                f"Page validation for {company_name}: "
                f"{indicator_count} indicators, "
                f"platform={has_platform}, "
                f"{len(job_elements)} job elements"
            )

            return False

        except Exception as e:
            logger.error(f"Error analyzing page content: {e}")
            return False

    def find_careers_url(self, company_name: str, domain: Optional[str] = None) -> Optional[str]:
        """Find the careers page URL for a company using search.

        This is a placeholder that would use Brave Search API via MCP.

        Args:
            company_name: Name of company
            domain: Optional company domain to help search

        Returns:
            Suggested careers URL or None
        """
        if not self.brave_search_enabled:
            logger.warning("Brave Search not enabled, cannot find careers URL")
            return None

        # This would be implemented by calling Brave Search via MCP
        # For now, return None as we need MCP integration
        logger.info(f"Would search for: {company_name} careers jobs")
        return None

    def heal_company_url(self, company: Company) -> tuple[bool, Optional[str]]:
        """Attempt to heal a company's broken URL.

        Args:
            company: Company with broken URL

        Returns:
            Tuple of (success, new_url)
        """
        # First, try to validate current URL
        if company.domain:
            # Try common careers page patterns
            common_patterns = [
                f"https://{company.domain}/careers",
                f"https://{company.domain}/jobs",
                f"https://{company.domain}/hiring",
                f"https://careers.{company.domain}",
                f"https://jobs.{company.domain}",
            ]

            for url in common_patterns:
                logger.info(f"Trying URL pattern: {url}")
                is_valid, error_type, _ = self.validate_url(url, company.name)

                if is_valid:
                    logger.info(f"✓ Found working URL: {url}")
                    return True, url

        # If patterns fail, try Brave Search
        if self.brave_search_enabled:
            suggested_url = self.find_careers_url(company.name, company.domain)
            if suggested_url:
                is_valid, error_type, _ = self.validate_url(suggested_url, company.name)
                if is_valid:
                    return True, suggested_url

        return False, None

    def batch_heal_companies(
        self, companies: list[Company], max_attempts: int = 10
    ) -> dict:
        """Attempt to heal URLs for multiple companies.

        Args:
            companies: List of companies with broken URLs
            max_attempts: Maximum number of companies to attempt healing

        Returns:
            Dictionary with healing statistics
        """
        healed = []
        failed = []

        for i, company in enumerate(companies[:max_attempts]):
            logger.info(f"Healing attempt {i+1}/{max_attempts}: {company.name}")

            success, new_url = self.heal_company_url(company)

            if success and new_url:
                # Update company with new URL
                company.domain = new_url.replace("https://", "").replace("http://", "").split("/")[0]
                company.website = new_url
                company.last_error = None
                company.error_type = None
                company.needs_url_fix = False
                company.status = "active"

                self.db.flush()
                healed.append(company.name)
                logger.info(f"✓ Healed {company.name}: {new_url}")
            else:
                failed.append(company.name)
                logger.warning(f"✗ Could not heal {company.name}")

        return {
            "attempted": min(len(companies), max_attempts),
            "healed": len(healed),
            "failed": len(failed),
            "healed_companies": healed,
            "failed_companies": failed,
        }
