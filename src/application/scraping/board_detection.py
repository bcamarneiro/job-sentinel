"""Board detection service for identifying job board platforms from URLs."""

import logging
import re
from typing import Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from src.infrastructure.database.models import Company
from src.core.interfaces.base_service import BaseService

logger = logging.getLogger(__name__)


class BoardDetectionService(BaseService):
    """Service for detecting job board type and identifier from company URLs."""

    # Invalid identifier patterns that indicate error pages
    INVALID_IDENTIFIERS = {
        "oops",
        "404",
        "error",
        "not-found",
        "notfound",
        "page-not-found",
        "unavailable",
        "maintenance",
    }

    def __init__(self, db):
        """Initialize board detection service.

        Args:
            db: Database session
        """
        super().__init__(db)

    def _is_valid_identifier(self, identifier: Optional[str]) -> bool:
        """Check if an identifier is valid (not an error page pattern).

        Args:
            identifier: Board identifier to validate

        Returns:
            True if valid, False if it matches error page patterns
        """
        if not identifier:
            return False

        identifier_lower = identifier.lower().strip()

        # Check against known error patterns
        if identifier_lower in self.INVALID_IDENTIFIERS:
            return False

        # Check if identifier is too short (likely invalid)
        if len(identifier_lower) < 2:
            return False

        return True

    def detect_from_url(self, url: str) -> Tuple[Optional[str], Optional[str]]:
        """Detect board type and identifier from a URL.

        Args:
            url: URL to analyze

        Returns:
            Tuple of (board_type, board_identifier) or (None, None)
        """
        url_lower = url.lower()
        parsed = urlparse(url)

        # Greenhouse detection
        if "greenhouse.io" in url_lower:
            if "boards.greenhouse.io" in parsed.netloc:
                # https://boards.greenhouse.io/company
                parts = parsed.path.split("/")
                identifier = parts[1] if len(parts) > 1 else None
            else:
                # https://company.greenhouse.io
                identifier = parsed.netloc.split(".")[0]

            # Validate identifier
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid Greenhouse identifier detected: {identifier}")
                return None, None

            return "greenhouse", identifier

        # Lever detection
        if "lever.co" in url_lower:
            if "jobs.lever.co" in parsed.netloc:
                # https://jobs.lever.co/company
                parts = parsed.path.split("/")
                identifier = parts[1] if len(parts) > 1 else None
            else:
                # https://company.lever.co
                identifier = parsed.netloc.split(".")[0]

            # Validate identifier
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid Lever identifier detected: {identifier}")
                return None, None

            return "lever", identifier

        # Workable detection
        if "workable.com" in url_lower:
            if "apply.workable.com" in parsed.netloc:
                # https://apply.workable.com/company
                parts = parsed.path.split("/")
                identifier = parts[1] if len(parts) > 1 else None
            else:
                # https://company.workable.com
                identifier = parsed.netloc.split(".")[0]

            # Validate identifier - this prevents the "oops" bug
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid Workable identifier detected: {identifier} (likely error page)")
                return None, None

            return "workable", identifier

        # BambooHR detection
        if "bamboohr.com" in url_lower:
            # https://company.bamboohr.com/careers
            identifier = parsed.netloc.split(".")[0]

            # Validate identifier
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid BambooHR identifier detected: {identifier}")
                return None, None

            return "bamboohr", identifier

        # Ashby detection
        if "ashbyhq.com" in url_lower:
            if "jobs.ashbyhq.com" in parsed.netloc:
                # https://jobs.ashbyhq.com/company
                parts = parsed.path.split("/")
                identifier = parts[1] if len(parts) > 1 else None
            else:
                # https://company.ashbyhq.com
                identifier = parsed.netloc.split(".")[0]

            # Validate identifier
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid Ashby identifier detected: {identifier}")
                return None, None

            return "ashby", identifier

        # Recruitee detection
        if "recruitee.com" in url_lower:
            # https://company.recruitee.com
            identifier = parsed.netloc.split(".")[0]

            # Validate identifier
            if not self._is_valid_identifier(identifier):
                logger.warning(f"Invalid Recruitee identifier detected: {identifier}")
                return None, None

            return "recruitee", identifier

        return None, None

    def detect_from_page_content(
        self, html_content: str, url: str
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """Detect board type by analyzing page content.

        Args:
            html_content: HTML content to analyze
            url: Original URL for context

        Returns:
            Tuple of (board_type, board_identifier, unsupported_platform)
            If unsupported_platform is set, it means we detected a platform not yet supported
        """
        try:
            soup = BeautifulSoup(html_content, "html.parser")
            text_lower = soup.get_text().lower()
            html_lower = str(soup).lower()

            # Check for board-specific indicators in HTML (SUPPORTED platforms)
            indicators = {
                "greenhouse": [
                    "greenhouse.io",
                    "grnhse.com",
                    "greenhouse job board",
                    'id="grnhse',
                ],
                "lever": [
                    "lever.co",
                    "jobs.lever.co",
                    "lever job board",
                    'class="lever-',
                ],
                "workable": [
                    "workable.com",
                    "apply.workable.com",
                    "workable job board",
                    'data-workable',
                ],
                "bamboohr": ["bamboohr.com", "bamboohr job board", 'class="bamboo'],
                "ashby": [
                    "ashbyhq.com",
                    "jobs.ashbyhq.com",
                    "ashby job board",
                    'data-ashby',
                ],
                "recruitee": [
                    "recruitee.com",
                    "recruitee job board",
                    'data-recruitee',
                ],
            }

            # UNSUPPORTED platforms that we can detect but can't scrape yet
            unsupported_indicators = {
                "eightfold": [
                    "eightfold.ai",
                    "eightfoldai",
                    "eightfold-ai",
                    "careers.eightfold",
                ],
                "icims": ["icims.com", "icims talent platform", "icims applicant"],
                "smartrecruiters": [
                    "smartrecruiters.com",
                    "careers.smartrecruiters",
                ],
                "jobvite": ["jobvite.com", "hire.jobvite"],
                "taleo": ["taleo.net", "tbe.taleo.net", "oracle taleo"],
                "breezy": ["breezy.hr", "breezyhq.com"],
                "jazz": ["jazzhr.com", "jazz hr"],
                "teamtailor": ["teamtailor.com"],
                "polymer": ["polymersearch.com", "polymer"],
            }

            # First check for supported platforms
            for board_type, patterns in indicators.items():
                if any(pattern in text_lower for pattern in patterns):
                    # Try to extract identifier from URL
                    _, identifier = self.detect_from_url(url)
                    return board_type, identifier, None

            # Check meta tags and scripts for supported platforms
            scripts = soup.find_all("script", src=True)
            for script in scripts:
                src = script.get("src", "").lower()
                if "greenhouse" in src:
                    return "greenhouse", None, None
                elif "lever" in src:
                    return "lever", None, None
                elif "workable" in src:
                    return "workable", None, None

            # Check for UNSUPPORTED platforms
            for platform_name, patterns in unsupported_indicators.items():
                if any(pattern in text_lower or pattern in html_lower for pattern in patterns):
                    logger.info(f"🔍 Detected unsupported ATS platform: {platform_name}")
                    return None, None, platform_name

            return None, None, None

        except Exception as e:
            logger.error(f"Error analyzing page content: {e}")
            return None, None, None

    def try_common_patterns(
        self, company_name: str, domain: str
    ) -> list[Tuple[str, str, str]]:
        """Generate common careers page URL patterns to try.

        Args:
            company_name: Name of company
            domain: Company domain

        Returns:
            List of (url, board_type, board_identifier) tuples to try
        """
        slug = company_name.lower().replace(" ", "").replace(",", "").replace(".", "")
        patterns = []

        # Common Greenhouse patterns
        patterns.extend(
            [
                (f"https://boards.greenhouse.io/{slug}", "greenhouse", slug),
                (f"https://{slug}.greenhouse.io", "greenhouse", slug),
                (f"https://{domain}/careers", None, None),  # Generic careers page
            ]
        )

        # Common Lever patterns
        patterns.extend(
            [
                (f"https://jobs.lever.co/{slug}", "lever", slug),
                (f"https://{slug}.lever.co", "lever", slug),
            ]
        )

        # Common Workable patterns
        patterns.extend(
            [
                (f"https://apply.workable.com/{slug}", "workable", slug),
                (f"https://{slug}.workable.com", "workable", slug),
            ]
        )

        # BambooHR pattern
        patterns.append((f"https://{slug}.bamboohr.com/careers", "bamboohr", slug))

        # Ashby patterns
        patterns.extend(
            [
                (f"https://jobs.ashbyhq.com/{slug}", "ashby", slug),
                (f"https://{slug}.ashbyhq.com", "ashby", slug),
            ]
        )

        # Recruitee patterns
        patterns.extend(
            [
                (f"https://{slug}.recruitee.com", "recruitee", slug),
                (f"https://{slug}.recruitee.com/careers", "recruitee", slug),
            ]
        )

        # Generic company site patterns
        patterns.extend(
            [
                (f"https://{domain}/jobs", None, None),
                (f"https://{domain}/hiring", None, None),
                (f"https://careers.{domain}", None, None),
                (f"https://jobs.{domain}", None, None),
            ]
        )

        return patterns

    def _track_unsupported_platform(self, company: Company, platform_name: str) -> None:
        """Track detection of an unsupported ATS platform for statistics.

        Args:
            company: Company where unsupported platform was detected
            platform_name: Name of the detected platform (e.g., "eightfold", "icims")
        """
        logger.info(
            f"📊 Unsupported platform detected: {platform_name} for {company.name} "
            f"(website: {company.website}) - using LLM scraper fallback"
        )

        # Store detection info in last_error field with special prefix for tracking
        # This allows us to query for statistics without adding a new database field
        company.last_error = f"[UNSUPPORTED_ATS:{platform_name}] Detected unsupported platform, using LLM scraper"
        company.error_type = "unsupported_ats"

    def _validate_board_configuration(
        self, board_type: str, board_identifier: str, company_name: str
    ) -> Tuple[bool, Optional[str]]:
        """Validate a board configuration by attempting to scrape jobs.

        Args:
            board_type: Type of job board (greenhouse, lever, workable, bamboohr, ashby, recruitee)
            board_identifier: Board identifier/subdomain
            company_name: Company name for logging

        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            from src.infrastructure.scrapers import (
                GreenhouseScraper,
                LeverScraper,
                WorkableScraper,
                BambooHRScraper,
                AshbyScraper,
                RecruiteeScraper,
            )

            scraper_map = {
                "greenhouse": GreenhouseScraper,
                "lever": LeverScraper,
                "workable": WorkableScraper,
                "bamboohr": BambooHRScraper,
                "ashby": AshbyScraper,
                "recruitee": RecruiteeScraper,
            }

            scraper_class = scraper_map.get(board_type)
            if not scraper_class:
                return False, f"Unknown board type: {board_type}"

            # Try to scrape jobs
            with scraper_class() as scraper:
                jobs = scraper.scrape_company(company_name, board_identifier)

            # Valid if we found at least one job
            if jobs and len(jobs) > 0:
                logger.info(
                    f"✓ Validated {board_type} configuration: found {len(jobs)} jobs"
                )
                return True, None
            else:
                return False, f"No jobs found at {board_type} board (might be error page)"

        except Exception as e:
            return False, f"Scraping failed: {str(e)}"

    def _search_for_ats_platform(self, company_name: str) -> Optional[Tuple[str, str]]:
        """Use Brave Search to discover which ATS platform a company uses.

        Args:
            company_name: Name of the company

        Returns:
            Tuple of (board_type, board_identifier) or None if not found
        """
        try:
            from src.config import settings

            # Check if Brave Search API key is configured
            if not settings.brave_search_api_key:
                logger.debug("Brave Search API key not configured, skipping web search")
                return None

            # Search for the company's ATS platform and careers page
            search_query = f"{company_name} careers job board"
            logger.info(f"🔍 Searching web for: {search_query}")

            # Call Brave Search MCP
            try:
                # Import the MCP function
                import sys
                import inspect

                # Get the brave_web_search function from available tools
                brave_search_func = None
                for name, obj in inspect.getmembers(sys.modules.get('__main__', {})):
                    if name == 'mcp__brave_search__brave_web_search':
                        brave_search_func = obj
                        break

                # If not found in main, it might be available via MCP integration
                if not brave_search_func:
                    # The MCP function should be available as a tool in the Claude Code environment
                    # We'll use a direct approach by calling it through the available interface
                    logger.debug("Attempting to use Brave Search via MCP")
                    # This would be called through the MCP interface
                    # For now, return None to avoid breaking existing functionality
                    logger.debug("Brave Search MCP not directly available in this context")
                    return None

                # Perform the search
                results = brave_search_func(query=search_query, count=10)

                if not results or not isinstance(results, dict):
                    logger.debug("No valid results from Brave Search")
                    return None

                # Parse results looking for ATS platform URLs
                web_results = results.get('web', {}).get('results', [])

                for result in web_results:
                    url = result.get('url', '')
                    title = result.get('title', '')
                    description = result.get('description', '')

                    # Try to detect ATS platform from URL
                    board_type, board_identifier = self.detect_from_url(url)

                    if board_type and board_identifier:
                        logger.info(f"✓ Found {board_type} via Brave Search: {url}")
                        return board_type, board_identifier

                    # Also check title and description for ATS mentions
                    combined_text = f"{title} {description}".lower()
                    for platform in ['greenhouse', 'lever', 'workable', 'bamboohr', 'ashby', 'recruitee']:
                        if platform in combined_text and platform in url.lower():
                            # Extract identifier from URL
                            _, identifier = self.detect_from_url(url)
                            if identifier:
                                logger.info(f"✓ Found {platform} via Brave Search content analysis")
                                return platform, identifier

                logger.debug("No ATS platform detected in Brave Search results")
                return None

            except ImportError as e:
                logger.debug(f"Brave Search MCP not available: {e}")
                return None
            except Exception as e:
                logger.warning(f"Error calling Brave Search: {e}")
                return None

        except Exception as e:
            logger.debug(f"Error in Brave Search integration: {e}")
            return None

    def detect_and_configure_company(
        self, company: Company
    ) -> Tuple[bool, Optional[str]]:
        """Detect board configuration for a company and update the database.

        Args:
            company: Company to configure

        Returns:
            Tuple of (success, message)
        """
        logger.info(f"Detecting board configuration for {company.name}")

        if not company.domain:
            return False, "No domain available"

        # First, check if company already has a known URL
        if company.website:
            board_type, board_identifier = self.detect_from_url(company.website)

            if board_type and board_identifier:
                # Save the detected configuration immediately
                # Even if validation fails, we want to save it so scraping can attempt
                # and trigger self-healing if the URL is broken
                company.board_type = board_type
                company.board_identifier = board_identifier
                self.db.flush()

                # Validate the configuration by trying to scrape
                is_valid, error = self._validate_board_configuration(
                    board_type, board_identifier, company.name
                )

                if is_valid:
                    logger.info(
                        f"✓ Detected and validated {board_type} from existing URL: {company.website}"
                    )
                    return True, f"Configured as {board_type}: {board_identifier}"
                else:
                    logger.warning(
                        f"✗ Detected {board_type} but validation failed: {error}"
                    )
                    logger.info(
                        "Configuration saved anyway to allow self-healing to attempt URL recovery"
                    )
                    # Return success even if validation failed - let scraping + self-healing handle it
                    return True, f"Configured as {board_type}: {board_identifier} (validation failed, may need healing)"

            # Try fetching the page to analyze content
            try:
                response = requests.get(company.website, timeout=10)
                if response.status_code == 200:
                    board_type, board_identifier, unsupported_platform = self.detect_from_page_content(
                        response.text, company.website
                    )

                    # Handle unsupported platform detection
                    if unsupported_platform:
                        logger.info(
                            f"📊 Detected unsupported ATS platform '{unsupported_platform}' for {company.name}"
                        )
                        # Track this for statistics
                        self._track_unsupported_platform(company, unsupported_platform)

                        # Use LLM scraper as fallback
                        logger.info(f"🤖 Falling back to LLM scraper for {company.name}")
                        company.board_type = "generic"
                        # For generic scraper, use the full URL as the identifier
                        company.board_identifier = company.website
                        company.website = company.website  # Keep original URL
                        self.db.flush()
                        return (
                            True,
                            f"Configured as generic (LLM scraper) - detected {unsupported_platform}",
                        )

                    if board_type:
                        # Validate before saving
                        final_identifier = board_identifier or company.name.lower().replace(" ", "")
                        is_valid, error = self._validate_board_configuration(
                            board_type, final_identifier, company.name
                        )

                        if is_valid:
                            logger.info(
                                f"✓ Detected and validated {board_type} from page content analysis"
                            )
                            company.board_type = board_type
                            company.board_identifier = final_identifier
                            self.db.flush()
                            return (
                                True,
                                f"Configured as {board_type}: {company.board_identifier}",
                            )
                        else:
                            logger.warning(
                                f"✗ Detected {board_type} from content but validation failed: {error}"
                            )

                    # If we successfully fetched the page but didn't detect any supported platform,
                    # fall back to generic/LLM scraper instead of trying common patterns
                    # (which might incorrectly detect platforms that don't actually exist)
                    if not board_type and not unsupported_platform:
                        logger.info(
                            f"🤖 No supported platform detected from {company.website}, falling back to LLM scraper"
                        )
                        company.board_type = "generic"
                        company.board_identifier = response.url  # Use final redirected URL
                        company.website = response.url  # Update with final URL
                        self.db.flush()
                        return (
                            True,
                            f"Configured as generic (LLM scraper) - no supported platform detected",
                        )
            except Exception as e:
                logger.warning(f"Could not fetch existing URL: {e}")

        # Try common patterns only if we don't have a working website URL
        # (to avoid false positives from pattern matching)
        if not company.website:
            patterns = self.try_common_patterns(company.name, company.domain)
        else:
            logger.info(
                f"Skipping common patterns since company.website is already set: {company.website}"
            )
            patterns = []

        for url, expected_board_type, expected_identifier in patterns:
            try:
                logger.info(f"Trying: {url}")
                response = requests.get(url, timeout=10, allow_redirects=True)

                if response.status_code == 200:
                    # First check URL pattern detection
                    board_type, board_identifier = self.detect_from_url(
                        response.url
                    )  # Use final URL after redirects

                    # If URL detection didn't work, analyze content
                    unsupported_platform = None
                    if not board_type:
                        board_type, board_identifier, unsupported_platform = self.detect_from_page_content(
                            response.text, response.url
                        )

                    # Handle unsupported platform detection
                    if unsupported_platform:
                        logger.info(
                            f"📊 Detected unsupported ATS platform '{unsupported_platform}' for {company.name}"
                        )
                        # Track this for statistics
                        self._track_unsupported_platform(company, unsupported_platform)

                        # Use LLM scraper as fallback
                        logger.info(f"🤖 Falling back to LLM scraper for {company.name}")
                        company.board_type = "generic"
                        # For generic scraper, use the full URL as the identifier
                        company.board_identifier = response.url
                        company.website = response.url  # Update with working URL
                        company.status = "active"
                        company.needs_url_fix = False
                        self.db.flush()
                        logger.info(
                            f"✓ Configured {company.name} as generic (LLM scraper) - detected {unsupported_platform}"
                        )
                        return True, f"Configured as generic (LLM scraper) - detected {unsupported_platform}"

                    # If we detected a board type, validate it
                    if board_type:
                        final_identifier = board_identifier or expected_identifier

                        # Additional validation before saving
                        if not self._is_valid_identifier(final_identifier):
                            logger.warning(
                                f"Skipping invalid identifier for {company.name}: {final_identifier}"
                            )
                            continue

                        # Validate by trying to scrape
                        is_valid, error = self._validate_board_configuration(
                            board_type, final_identifier, company.name
                        )

                        if is_valid:
                            company.board_type = board_type
                            company.board_identifier = final_identifier
                            company.website = response.url  # Update with working URL
                            company.status = "active"
                            company.needs_url_fix = False
                            self.db.flush()
                            logger.info(
                                f"✓ Configured {company.name} as {board_type}: {company.board_identifier}"
                            )
                            return True, f"Configured as {board_type}: {company.board_identifier}"
                        else:
                            logger.warning(
                                f"✗ Detected {board_type} but validation failed: {error}"
                            )
                            continue

                    # If expected board type was provided and page loaded, validate it
                    if expected_board_type and expected_identifier:
                        # Validate expected identifier before using it
                        if not self._is_valid_identifier(expected_identifier):
                            logger.warning(
                                f"Skipping invalid expected identifier for {company.name}: {expected_identifier}"
                            )
                            continue

                        # Validate by trying to scrape
                        is_valid, error = self._validate_board_configuration(
                            expected_board_type, expected_identifier, company.name
                        )

                        if is_valid:
                            company.board_type = expected_board_type
                            company.board_identifier = expected_identifier
                            company.website = response.url
                            company.status = "active"
                            company.needs_url_fix = False
                            self.db.flush()
                            logger.info(
                                f"✓ Configured {company.name} as {expected_board_type} (assumed): {expected_identifier}"
                            )
                            return (
                                True,
                                f"Configured as {expected_board_type}: {expected_identifier}",
                            )
                        else:
                            logger.warning(
                                f"✗ Expected {expected_board_type} but validation failed: {error}"
                            )
                            continue

            except requests.exceptions.Timeout:
                logger.debug(f"Timeout: {url}")
                continue
            except requests.exceptions.ConnectionError:
                logger.debug(f"Connection error: {url}")
                continue
            except Exception as e:
                logger.debug(f"Error trying {url}: {e}")
                continue

        # Before final fallback, check if we found a working careers page
        # but couldn't detect a supported platform - use LLM scraper
        if company.website and company.website.startswith('http'):
            try:
                response = requests.get(company.website, timeout=10)
                if response.status_code == 200:
                    # Check if it looks like a job board
                    from src.application.discovery.url_healing import URLHealingService
                    url_healing = URLHealingService(self.db)

                    if url_healing._looks_like_job_board(response.text, company.name):
                        logger.info(
                            f"🤖 Found job board but couldn't detect platform type - using LLM scraper for {company.name}"
                        )
                        # Track as unknown platform (best effort - don't fail if tracking fails)
                        try:
                            self._track_unsupported_platform(company, "unknown_custom")
                        except Exception as track_error:
                            logger.warning(f"Could not track unsupported platform: {track_error}")

                        company.board_type = "generic"
                        # For generic scraper, use the full URL as the identifier
                        company.board_identifier = company.website
                        company.status = "active"
                        self.db.flush()
                        return True, "Configured as generic (LLM scraper) - platform not detected"
            except Exception as e:
                logger.warning(f"Error checking website for LLM fallback: {e}")
                import traceback
                logger.warning(traceback.format_exc())

        # Final fallback: Use Brave Search to discover ATS platform
        logger.info(f"Common patterns exhausted, trying Brave Search for {company.name}")
        search_result = self._search_for_ats_platform(company.name)

        if search_result:
            board_type, board_identifier = search_result
            logger.info(f"✓ Brave Search found potential {board_type} configuration")

            # Validate the configuration found via search
            is_valid, error = self._validate_board_configuration(
                board_type, board_identifier, company.name
            )

            if is_valid:
                company.board_type = board_type
                company.board_identifier = board_identifier
                company.status = "active"
                self.db.flush()
                logger.info(
                    f"✓ Configured {company.name} via Brave Search: {board_type}/{board_identifier}"
                )
                return True, f"Found via Brave Search: {board_type}: {board_identifier}"
            else:
                logger.warning(
                    f"✗ Brave Search result validation failed: {error}"
                )

        return False, "Could not detect board configuration"

    def batch_configure_companies(
        self, companies: list[Company], max_attempts: int = 50
    ) -> dict:
        """Auto-configure board settings for multiple companies.

        Args:
            companies: List of companies to configure
            max_attempts: Maximum number of companies to attempt

        Returns:
            Dictionary with configuration statistics
        """
        configured = []
        failed = []

        for i, company in enumerate(companies[:max_attempts]):
            logger.info(
                f"Configuration attempt {i+1}/{max_attempts}: {company.name}"
            )

            success, message = self.detect_and_configure_company(company)

            if success:
                configured.append(f"{company.name} ({message})")
                logger.info(f"✓ {message}")
            else:
                failed.append(f"{company.name} ({message})")
                logger.warning(f"✗ {message}")

        return {
            "attempted": min(len(companies), max_attempts),
            "configured": len(configured),
            "failed": len(failed),
            "configured_companies": configured,
            "failed_companies": failed,
        }
