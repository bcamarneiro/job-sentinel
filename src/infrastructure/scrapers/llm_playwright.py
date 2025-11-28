"""LLM-powered Playwright scraper for extracting job postings.

Uses a local LLM (via Ollama) to intelligently extract job postings from career pages
by analyzing the page HTML structure.
"""

import json
import logging
from typing import Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from src.config import settings

from .base import BaseScraper, JobData
from .browser_pool import get_browser_pool

logger = logging.getLogger(__name__)


class LLMPlaywrightScraper(BaseScraper):
    """Scraper that uses local LLM to intelligently extract job postings from career pages."""

    def __init__(self, model: str = "llama3.2:3b", page_timeout: float = 15.0):
        """Initialize the LLM Playwright scraper.

        Args:
            model: Ollama model to use (default: llama3.2:3b - fast and accurate)
            page_timeout: Page load timeout in seconds (default: 15.0)
        """
        super().__init__(timeout=page_timeout)
        self._browser_pool = get_browser_pool()
        self._context_manager = None
        self.model = model
        self.page_timeout = int(page_timeout * 1000)  # Convert to milliseconds

        # Initialize Ollama client
        self.ollama_client = httpx.Client(
            base_url=settings.ollama_base_url, timeout=settings.matching_timeout_seconds
        )

    def __enter__(self):
        """Get browser context from pool."""
        self._context_manager = self._browser_pool.get_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        )
        self.context = self._context_manager.__enter__()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Return browser context to pool."""
        if self._context_manager:
            self._context_manager.__exit__(exc_type, exc_val, exc_tb)
        if self.ollama_client:
            self.ollama_client.close()
        super().__exit__(exc_type, exc_val, exc_tb)

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Not implemented for LLM scraper."""
        logger.warning("LLMPlaywrightScraper doesn't support job search")
        return []

    def scrape_company(self, company_name: str, careers_url: str) -> list[JobData]:
        """Scrape job postings from a company's career page using LLM.

        Args:
            company_name: Name of the company
            careers_url: URL to the company's careers page

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            logger.info(f"Opening {careers_url} with Playwright")

            page = self.context.new_page()

            # Navigate to careers page with configurable timeout
            page.goto(careers_url, wait_until="networkidle", timeout=self.page_timeout)

            # Try to wait for job listings to appear (for JavaScript-heavy pages)
            self._wait_for_job_content(page)

            # Get the page content
            html_content = page.content()

            page.close()

            # Clean HTML for LLM processing
            cleaned_html = self._clean_html_for_llm(html_content)

            logger.info(
                f"Sending HTML to Ollama ({self.model}) for extraction (length: {len(cleaned_html)} chars)"
            )

            # Use Claude to extract jobs
            extracted_jobs = self._extract_jobs_with_llm(cleaned_html, company_name)

            # Convert to JobData objects
            for job_dict in extracted_jobs:
                try:
                    # Make URL absolute
                    job_url = job_dict.get("url", "")

                    # Skip jobs with obviously fake URLs
                    if job_url and self._is_fake_url(job_url):
                        logger.warning(
                            f"Skipping job with fake URL: {job_dict.get('title')} - {job_url}"
                        )
                        continue

                    # Make URL absolute if it exists
                    if job_url:
                        job_url = urljoin(careers_url, job_url)
                    else:
                        # If no URL, use the careers page as fallback
                        job_url = careers_url
                        logger.debug(
                            f"No specific URL for {job_dict.get('title')}, using careers page"
                        )

                    job = JobData(
                        title=job_dict.get("title", "Unknown"),
                        url=job_url,
                        company_name=company_name,
                        source="llm_playwright",
                        description=job_dict.get("description"),
                        location=job_dict.get("location"),
                        remote_policy=job_dict.get("remote_policy", "unknown"),
                        tech_stack=job_dict.get("tech_stack", []),
                    )
                    jobs.append(job)
                    logger.debug(f"Extracted: {job.title}")
                except Exception as e:
                    logger.error(f"Error creating JobData: {e}")
                    continue

            logger.info(f"Found {len(jobs)} jobs for {company_name}")

        except Exception as e:
            logger.error(f"Error scraping {company_name}: {e}")

        return jobs

    def _is_fake_url(self, url: str) -> bool:
        """Detect if a URL is fake/hallucinated by the LLM.

        Args:
            url: URL to check

        Returns:
            True if the URL appears to be fake
        """
        import re

        # Patterns that indicate fake/hallucinated URLs
        fake_patterns = [
            r"/jobs?/\d{1,5}$",  # /job/123, /jobs/456
            r"/positions?/\d{1,5}$",  # /position/123
            r"/careers?/\d{1,5}$",  # /career/123
            r"/openings?/\d{1,5}$",  # /opening/123
            r"/apply/\d{1,5}$",  # /apply/123
            r"[a-z]+\.com/jobs?/[a-z-]+\d{1,5}$",  # domain.com/jobs/title123
        ]

        url_lower = url.lower()

        # Check for sequential fake IDs (123, 456, 789, 1011, etc.)
        sequential_fakes = ["123", "456", "789", "1011", "1213", "1415", "1617", "1819", "2021"]
        if any(fake_id in url_lower for fake_id in sequential_fakes):
            return True

        # Check patterns
        for pattern in fake_patterns:
            if re.search(pattern, url_lower):
                return True

        return False

    def _wait_for_job_content(self, page) -> None:
        """Wait for job content to load on the page.

        Tries multiple strategies to detect when job listings are loaded:
        1. Wait for common job listing selectors
        2. Wait for text content that indicates jobs
        3. Fall back to simple timeout

        Args:
            page: Playwright page object
        """
        try:
            # Try common job listing selectors (with short timeout)
            job_selectors = [
                '[class*="job" i][role="listitem"]',
                '[class*="position" i][role="listitem"]',
                '[class*="opening" i]',
                'article[class*="job" i]',
                'li[class*="job" i]',
                ".job-listing",
                ".job-item",
                ".position-item",
            ]

            for selector in job_selectors:
                try:
                    page.wait_for_selector(selector, timeout=3000, state="visible")
                    logger.debug(f"Found job content with selector: {selector}")
                    page.wait_for_timeout(1000)  # Give a bit more time for everything to load
                    return
                except Exception:
                    continue

            # If no selector worked, just wait a bit for JavaScript to run
            logger.debug("No job selectors found, waiting for JavaScript to run")
            page.wait_for_timeout(3000)

        except Exception as e:
            logger.debug(f"Error waiting for job content: {e}")
            # Fall back to basic wait
            page.wait_for_timeout(2000)

    def _clean_html_for_llm(self, html: str) -> str:
        """Clean HTML to make it more suitable for LLM processing.

        Args:
            html: Raw HTML content
            base_url: Base URL for the page

        Returns:
            Cleaned HTML string
        """
        soup = BeautifulSoup(html, "html.parser")

        # Remove unnecessary tags
        for tag in soup(["script", "style", "noscript", "meta", "link", "svg", "path"]):
            tag.decompose()

        # Remove comments
        for comment in soup.find_all(
            text=lambda text: isinstance(text, str) and text.strip().startswith("<!--")
        ):
            comment.extract()

        # Get main content area (try to find jobs container)
        main_content = None

        # Try to find a container that likely has jobs
        job_containers = [
            soup.find(
                id=lambda x: x
                and any(k in x.lower() for k in ["job", "career", "position", "opening"])
            ),
            soup.find(
                class_=lambda x: x
                and any(k in x.lower() for k in ["job", "career", "position", "opening"])
            ),
            soup.find("main"),
            soup.find(role="main"),
        ]

        for container in job_containers:
            if container:
                main_content = container
                break

        if not main_content:
            main_content = soup.body or soup

        # Convert to string and clean up whitespace
        cleaned = str(main_content)

        # Limit size to avoid token limits (roughly 100k chars = ~25k tokens)
        max_chars = 100000
        if len(cleaned) > max_chars:
            logger.warning(f"HTML too large ({len(cleaned)} chars), truncating to {max_chars}")
            cleaned = cleaned[:max_chars]

        return cleaned

    def _extract_jobs_with_llm(self, html: str, company_name: str) -> list[dict]:
        """Use Claude to extract job postings from HTML.

        Args:
            html: Cleaned HTML content
            company_name: Company name

        Returns:
            List of job dictionaries
        """
        prompt = f"""You are a job posting extraction system. Analyze the HTML from {company_name}'s careers page and extract ALL job postings.

TASK: Extract each job posting into a JSON object with these fields:
- title: The job title (string, required)
- url: The URL/link to the job details page (string, ONLY if you find an actual link in the HTML - look for <a href> tags. If no link exists, use empty string "")
- location: Job location or "Remote" (string or null)
- description: Brief summary of the role (string or null, max 2 sentences)
- remote_policy: "remote" if remote/WFH, "hybrid" if partial remote, "onsite" if office-based, "unknown" if unclear (string)
- tech_stack: List of technologies/skills mentioned (array of strings, can be empty)

CRITICAL RULES FOR URLs:
- ONLY use URLs/hrefs that actually exist in the HTML <a> tags
- Look for links like <a href="/careers/123"> or <a href="https://company.com/jobs/xyz">
- If you cannot find a real link in the HTML, use empty string "" for the url field
- DO NOT invent or make up URLs - empty string is better than a fake URL
- DO NOT use sequential fake IDs like /jobs/123, /jobs/456 - these are NOT real links

OTHER RULES:
1. ONLY extract actual job listings - ignore navigation, footers, headers
2. Return ONLY a JSON array - NO markdown, NO explanations, NO extra text
3. If no jobs found, return: []

EXAMPLE OUTPUT:
[{{"title":"Software Engineer","url":"/careers/position/xyz789","location":"Remote","description":"Build scalable systems","remote_policy":"remote","tech_stack":["Python","AWS"]}}]

HTML:
{html}

JSON OUTPUT:"""

        try:
            # Call Ollama API
            response = self.ollama_client.post(
                "/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Low temperature for consistent extraction
                        "num_predict": 8192,  # Max tokens (enough for ~100+ jobs)
                    },
                },
            )
            response.raise_for_status()

            # Extract the response text
            response_data = response.json()
            response_text = response_data.get("response", "").strip()

            if not response_text:
                logger.error("Empty response from Ollama")
                return []

            logger.debug(f"Raw LLM response (first 500 chars): {response_text[:500]}")

            # Remove markdown code blocks if present
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                # Find the JSON content between code blocks
                json_start = 1
                json_end = len(lines) - 1
                for i, line in enumerate(lines):
                    if line.strip().startswith("["):
                        json_start = i
                        break
                for i in range(len(lines) - 1, -1, -1):
                    if lines[i].strip().endswith("]"):
                        json_end = i + 1
                        break
                response_text = "\n".join(lines[json_start:json_end])

            # Parse JSON
            jobs = json.loads(response_text)

            if not isinstance(jobs, list):
                logger.error(f"LLM response is not a list: {type(jobs)}")
                return []

            logger.info(f"LLM extracted {len(jobs)} jobs from HTML")
            return jobs

        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse full LLM response as JSON: {e}")
            logger.debug(f"Response text: {response_text[:500]}")

            # Try to extract partial valid JSON objects
            logger.info("Attempting to extract partial job objects from truncated response...")
            try:
                # Find all complete JSON objects in the response
                import re

                # Look for complete job objects: {...}
                object_pattern = r'\{[^{}]*"title"[^{}]*"url"[^{}]*\}'
                matches = re.findall(object_pattern, response_text)

                if matches:
                    partial_jobs = []
                    for match in matches:
                        try:
                            job_obj = json.loads(match)
                            # Validate required fields
                            if job_obj.get("title") and job_obj.get("url"):
                                partial_jobs.append(job_obj)
                        except json.JSONDecodeError:
                            continue

                    if partial_jobs:
                        logger.info(
                            f"Extracted {len(partial_jobs)} partial jobs from truncated response"
                        )
                        return partial_jobs

                logger.warning("Could not extract any valid job objects from partial response")
                return []
            except Exception as extract_err:
                logger.error(f"Error extracting partial jobs: {extract_err}")
                return []
        except Exception as e:
            logger.error(f"Error calling Ollama API: {e}")
            return []
