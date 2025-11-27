"""URL validation and healing service for fixing broken company URLs."""

import logging
import re
from typing import Optional

import requests
from bs4 import BeautifulSoup

from src.infrastructure.database.models import Company
from src.core.interfaces.base_service import BaseService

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

            # Validate with relaxed criteria:
            # 1. Platform marker + job elements (strict check for known platforms)
            # 2. Multiple job indicators (relaxed - for JS-heavy platforms like Eightfold)
            if has_platform and len(job_elements) > 0:
                return True

            # Accept pages with strong job indicators even without CSS classes
            # (handles JavaScript-rendered job boards like Eightfold)
            if indicator_count >= 4:
                logger.info(
                    f"Page validation for {company_name}: "
                    f"{indicator_count} indicators (strong match), "
                    f"accepting without job elements"
                )
                return True

            # Still require job elements for weaker matches
            if indicator_count >= 3 and len(job_elements) > 0:
                return True

            logger.info(
                f"Page validation for {company_name}: "
                f"{indicator_count} indicators, "
                f"platform={has_platform}, "
                f"{len(job_elements)} job elements - rejected"
            )

            return False

        except Exception as e:
            logger.error(f"Error analyzing page content: {e}")
            return False

    def find_careers_url(self, company_name: str, domain: Optional[str] = None) -> Optional[str]:
        """Find the careers page URL for a company using Brave Search.

        Args:
            company_name: Name of company
            domain: Optional company domain to help search

        Returns:
            Suggested careers URL or None
        """
        if not self.brave_search_enabled:
            logger.warning("Brave Search not enabled, cannot find careers URL")
            return None

        try:
            # Use MCP Brave Search to find careers page
            search_query = f"{company_name} careers jobs page"
            logger.info(f"Searching for: {search_query}")

            # Import MCP client (will use the mcp__brave-search__brave_web_search tool)
            import subprocess
            import json

            # Call brave_web_search via MCP
            # This is a simplified approach - in production you'd use proper MCP client
            # For now, we'll rely on the scraper service calling this during auto-heal
            # and the system having MCP available

            # Search for company careers page
            from urllib.parse import urlparse

            # Try to construct likely URLs first based on company name and domain
            if domain:
                # Clean domain
                parsed = urlparse(domain if domain.startswith('http') else f'https://{domain}')
                base_domain = parsed.netloc or domain

                # Try common patterns
                candidates = [
                    f"https://{base_domain}/careers",
                    f"https://{base_domain}/jobs",
                    f"https://careers.{base_domain}",
                    f"https://jobs.{base_domain}",
                ]

                # Also try searching for the company + careers
                logger.info(f"Trying heuristic URLs for {company_name}")
                return candidates[0] if candidates else None

            # Fallback: could integrate with MCP search here
            # For now, return None and rely on pattern matching
            logger.info(f"No domain provided, cannot construct heuristic URLs")
            return None

        except Exception as e:
            logger.error(f"Error finding careers URL: {e}")
            return None

    def heal_company_url(self, company: Company) -> tuple[bool, Optional[str]]:
        """Attempt to heal a company's broken URL.

        Args:
            company: Company with broken URL

        Returns:
            Tuple of (success, new_url)
        """
        # Extract clean domain from company.domain if it's a full URL
        from urllib.parse import urlparse
        clean_domain = None

        if company.domain:
            # If domain starts with http, extract the domain part
            if company.domain.startswith('http'):
                parsed = urlparse(company.domain)
                clean_domain = parsed.netloc
            else:
                clean_domain = company.domain

            # If domain extraction failed or looks invalid, try company name
            if not clean_domain or '/' in clean_domain or clean_domain.startswith('apply.'):
                # Use company name to construct likely domain
                clean_domain = f"{company.name.lower().replace(' ', '')}.com"
                logger.info(f"Invalid domain, using company name: {clean_domain}")

        # Try common careers page patterns
        if clean_domain:
            common_patterns = [
                f"https://{clean_domain}/careers",
                f"https://{clean_domain}/jobs",
                f"https://www.{clean_domain}/careers",
                f"https://www.{clean_domain}/jobs",
                f"https://careers.{clean_domain}",
                f"https://jobs.{clean_domain}",
            ]

            for url in common_patterns:
                logger.info(f"Trying URL pattern: {url}")
                is_valid, error_type, _ = self.validate_url(url, company.name)

                if is_valid:
                    logger.info(f"✓ Found working URL: {url}")
                    # Update company domain to the clean domain
                    company.domain = clean_domain
                    return True, url

        # If patterns fail, try Brave Search
        if self.brave_search_enabled:
            suggested_url = self.find_careers_url(company.name, clean_domain)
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
