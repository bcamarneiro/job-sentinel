"""Generic job board scraper using Playwright for custom/unknown job boards.

This scraper uses Playwright to render JavaScript and extract job listings
from any careers page using common patterns and heuristics.
"""

import logging
import re
from typing import Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class GenericPlaywrightScraper(BaseScraper):
    """Generic scraper using Playwright to extract jobs from any careers page."""

    def __init__(self):
        super().__init__()
        self.playwright = None
        self.browser = None
        self.context = None

    def __enter__(self):
        """Initialize Playwright browser."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True)
        self.context = self.browser.new_context(
            user_agent=self.client.headers.get("User-Agent", "Mozilla/5.0")
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Clean up Playwright resources."""
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
        super().__exit__(exc_type, exc_val, exc_tb)

    def scrape_company(self, company_name: str, careers_url: str) -> list[JobData]:
        """Scrape jobs from a company's careers page using Playwright.

        Args:
            company_name: Name of the company
            careers_url: URL to the careers page

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            logger.info(f"Fetching jobs for {company_name} at {careers_url}")

            # Create new page
            page = self.context.new_page()

            # Navigate to careers page
            page.goto(careers_url, wait_until="networkidle", timeout=30000)

            # Wait a bit for dynamic content to load
            page.wait_for_timeout(2000)

            # Handle pagination - try to load all jobs
            html_content = self._handle_pagination(page)

            page.close()

            # Parse with BeautifulSoup
            soup = BeautifulSoup(html_content, "html.parser")

            # Try to find job listings using common patterns
            job_elements = self._find_job_elements(soup)

            logger.info(f"Found {len(job_elements)} potential job listings for {company_name}")

            for job_elem in job_elements:
                job_data = self._parse_job_element(job_elem, company_name, careers_url)
                if job_data:
                    jobs.append(job_data)

            self._rate_limit()

        except PlaywrightTimeout:
            logger.error(f"Timeout loading careers page for {company_name}: {careers_url}")
        except Exception as e:
            logger.error(f"Error scraping {company_name} with Playwright: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Generic scraper doesn't support global search."""
        logger.warning("Generic Playwright scraper doesn't support search_jobs")
        return []

    def _find_job_elements(self, soup: BeautifulSoup) -> list:
        """Find job listing elements using common patterns.

        Args:
            soup: BeautifulSoup object of the page

        Returns:
            List of job elements
        """
        job_elements = []

        # Try common job listing selectors
        selectors = [
            # Common class names
            "li.job", "div.job", "article.job",
            "li.job-listing", "div.job-listing", "article.job-listing",
            "li.position", "div.position", "article.position",
            "li.opening", "div.opening", "article.opening",
            "[class*='job-card']", "[class*='job-item']",
            "[class*='position-card']", "[class*='position-item']",
            "[class*='opening-card']", "[class*='opening-item']",
            # ID patterns
            "[id*='job-']", "[id*='position-']", "[id*='opening-']",
            # Data attributes
            "[data-job]", "[data-position]", "[data-opening]",
            # Table rows in job tables
            "table.jobs tbody tr", "table.positions tbody tr",
            # List items in job lists
            "ul.jobs li", "ul.positions li", "ul.openings li",
        ]

        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                # Filter out very small elements (likely not job listings)
                elements = [el for el in elements if len(el.get_text(strip=True)) > 50]
                if elements:
                    logger.debug(f"Found {len(elements)} elements with selector: {selector}")
                    job_elements.extend(elements)
                    break  # Use first successful selector

        # If no elements found, try finding links with "job" keywords
        if not job_elements:
            job_links = soup.find_all("a", href=re.compile(r"(job|position|career|opening)", re.I))
            if job_links:
                logger.debug(f"Found {len(job_links)} job links")
                job_elements = job_links[:50]  # Limit to first 50

        return job_elements

    def _parse_job_element(
        self, elem, company_name: str, base_url: str
    ) -> Optional[JobData]:
        """Parse a job element into JobData.

        Args:
            elem: BeautifulSoup element containing job info
            company_name: Name of the company
            base_url: Base URL for resolving relative links

        Returns:
            JobData object or None if parsing fails
        """
        try:
            # Try to find job title
            title = None
            title_elem = elem.find(["h1", "h2", "h3", "h4", "a"])
            if title_elem:
                title = title_elem.get_text(strip=True)

            if not title or len(title) < 3 or len(title) > 200:
                return None

            # Try to find job URL
            link_elem = elem.find("a", href=True)
            url = None
            if link_elem:
                href = link_elem.get("href")
                # Make absolute URL
                url = urljoin(base_url, href)

            if not url:
                # Skip jobs without valid URLs to avoid duplicates
                return None

            # Validate URL is likely a job posting, not navigation
            if not self._is_valid_job_url(url, base_url):
                return None

            # Try to extract location
            location = self._extract_location(elem)

            # Try to extract description
            description = elem.get_text(separator="\n", strip=True)
            # Limit description length
            if len(description) > 1000:
                description = description[:1000] + "..."

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, description)

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="generic",
                description=description,
                location=location,
                remote_policy=remote_policy,
                tech_stack=[],  # Will be extracted by parser agent in Phase 2
            )

        except Exception as e:
            logger.error(f"Error parsing job element: {e}")
            return None

    def _extract_location(self, elem) -> Optional[str]:
        """Extract location from job element.

        Args:
            elem: BeautifulSoup element

        Returns:
            Location string or None
        """
        # Try common location patterns
        location_patterns = [
            re.compile(r"location", re.I),
            re.compile(r"office", re.I),
            re.compile(r"city", re.I),
        ]

        # Try finding by class/id
        for pattern in location_patterns:
            location_elem = elem.find(class_=pattern) or elem.find(id=pattern)
            if location_elem:
                return location_elem.get_text(strip=True)

        # Try finding by common location keywords in text
        text = elem.get_text()
        location_match = re.search(
            r"(?:Location|Office|City):\s*([^\n]+)",
            text,
            re.I
        )
        if location_match:
            return location_match.group(1).strip()

        return None

    def _is_valid_job_url(self, url: str, base_url: str) -> bool:
        """Validate if URL is likely a job posting and not navigation/other content.

        Args:
            url: URL to validate
            base_url: Base careers page URL

        Returns:
            True if likely a job URL, False otherwise
        """
        url_lower = url.lower()

        # Skip URLs that are clearly not job postings
        excluded_patterns = [
            # Navigation/common pages
            "/blog", "/resources", "/about", "/contact", "/login", "/signup",
            "/create", "/settings", "/profile", "/account", "/help", "/support",
            # Social/external
            "facebook.com", "twitter.com", "linkedin.com", "instagram.com",
            "youtube.com", "github.com", "bluesky",
            # Tools/products
            "/features", "/pricing", "/products", "/tools", "/integrations",
            # General navigation
            "/channels", "/analytics", "/dashboard", "/teams",
        ]

        for pattern in excluded_patterns:
            if pattern in url_lower:
                return False

        # URL should be related to careers/jobs
        job_indicators = [
            "/job", "/position", "/career", "/opening", "/vacancy",
            "/application", "/apply", "/role", "/opportunity",
            # Common ATS patterns
            "/greenhouse", "/lever", "/workable", "/bamboohr",
        ]

        # Check if URL has job indicators or is deeper than base URL
        parsed_url = urlparse(url)
        parsed_base = urlparse(base_url)

        # If it has job keywords, it's valid
        if any(indicator in url_lower for indicator in job_indicators):
            return True

        # If it's significantly deeper than the base URL and on same domain, might be valid
        if parsed_url.netloc == parsed_base.netloc:
            url_parts = parsed_url.path.strip("/").split("/")
            base_parts = parsed_base.path.strip("/").split("/")
            if len(url_parts) > len(base_parts) + 1:  # At least 2 levels deeper
                return True

        return False

    def _detect_remote_policy(
        self, title: str, location: Optional[str], content: str
    ) -> str:
        """Detect remote work policy from job data.

        Args:
            title: Job title
            location: Job location
            content: Job description

        Returns:
            Remote policy string: 'remote', 'hybrid', 'onsite', or 'unknown'
        """
        text = f"{title} {location or ''} {content}".lower()

        if any(keyword in text for keyword in ["fully remote", "100% remote", "remote-first", "remote only"]):
            return "remote"
        elif any(keyword in text for keyword in ["hybrid", "flexible"]):
            return "hybrid"
        elif any(keyword in text for keyword in ["remote", "work from home", "wfh", "work from anywhere"]):
            return "remote"
        elif any(keyword in text for keyword in ["on-site", "onsite", "in-office", "in office"]):
            return "onsite"

        return "unknown"

    def _handle_pagination(self, page) -> str:
        """Handle pagination on the page to load all job listings.

        Tries both button-based pagination and infinite scroll.

        Args:
            page: Playwright page object

        Returns:
            HTML content after loading all pages
        """
        max_pages = 5  # Limit to 5 pages to avoid excessive scraping
        current_page = 0

        try:
            # First, try button-based pagination
            while current_page < max_pages:
                # Look for common "Load More" / "Show More" / "Next" buttons
                load_more_selectors = [
                    "button:has-text('Load More')",
                    "button:has-text('Show More')",
                    "button:has-text('View More')",
                    "a:has-text('Next')",
                    "button:has-text('Next')",
                    "[class*='load-more']",
                    "[class*='show-more']",
                    "[class*='next']",
                    "button[aria-label*='next']",
                    "button[aria-label*='more']",
                ]

                button_found = False
                for selector in load_more_selectors:
                    try:
                        button = page.locator(selector).first
                        if button.is_visible(timeout=1000):
                            logger.debug(f"Found pagination button: {selector}")
                            button.click()
                            page.wait_for_timeout(2000)  # Wait for content to load
                            button_found = True
                            current_page += 1
                            break
                    except Exception:
                        continue

                if not button_found:
                    break

            # If no button pagination, try infinite scroll
            if current_page == 0:
                logger.debug("Trying infinite scroll pagination")
                previous_height = page.evaluate("document.body.scrollHeight")

                for _ in range(max_pages):
                    # Scroll to bottom
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(2000)  # Wait for content to load

                    # Check if new content loaded
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == previous_height:
                        break
                    previous_height = new_height

        except Exception as e:
            logger.warning(f"Pagination handling failed: {e}")

        # Return final page content
        return page.content()
