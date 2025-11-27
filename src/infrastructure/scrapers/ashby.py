"""Ashby job board scraper.

Ashby is a modern ATS popular with high-growth tech companies.
Their public API is available at: https://jobs.ashbyhq.com/{organization}
"""

import logging
from typing import Optional

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class AshbyScraper(BaseScraper):
    """Scraper for Ashby job boards."""

    BASE_URL = "https://jobs.ashbyhq.com"

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's Ashby board.

        Args:
            company_name: Name of the company
            company_domain: Ashby board identifier (organization slug)

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Get the board identifier
            board_id = company_domain.split(".")[0] if "." in company_domain else company_domain
            board_id = board_id.replace(" ", "-").lower()

            # Ashby uses a public API endpoint
            url = f"{self.BASE_URL}/{board_id}"
            logger.info(f"Fetching Ashby jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            # Ashby returns HTML, need to parse it
            soup = BeautifulSoup(response.text, "html.parser")

            # Find job listings - Ashby uses a specific class structure
            job_elements = soup.select("a[href*='/jobs/']") or soup.select(".job-posting")

            logger.info(f"Found {len(job_elements)} jobs for {company_name}")

            for job_elem in job_elements:
                job_data = self._parse_ashby_job(job_elem, company_name, board_id)
                if job_data:
                    jobs.append(job_data)

        except Exception as e:
            logger.error(f"Error scraping Ashby for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Ashby doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("Ashby search_jobs not implemented for MVP")
        return []

    def _parse_ashby_job(
        self, job_elem, company_name: str, board_id: str
    ) -> Optional[JobData]:
        """Parse an Ashby job element into JobData.

        Args:
            job_elem: BeautifulSoup job element
            company_name: Name of the company
            board_id: Ashby board identifier

        Returns:
            JobData object or None if parsing fails
        """
        try:
            # Get job URL and title
            if job_elem.name == "a":
                job_url = job_elem.get("href", "")
                title = job_elem.get_text(strip=True)
            else:
                title_elem = job_elem.select_one("a") or job_elem.select_one(".title")
                if not title_elem:
                    logger.warning("Could not find title in Ashby job element")
                    return None
                title = title_elem.get_text(strip=True)
                job_url = title_elem.get("href", "") if title_elem.name == "a" else ""

            if not title:
                return None

            # Make URL absolute if relative
            if job_url.startswith("/"):
                job_url = f"{self.BASE_URL}{job_url}"
            elif not job_url.startswith("http"):
                job_url = f"{self.BASE_URL}/{board_id}/jobs/{job_url}"

            # Try to extract location
            location_elem = job_elem.find_next(class_=lambda x: x and "location" in x.lower()) if hasattr(job_elem, 'find_next') else None
            location = location_elem.get_text(strip=True) if location_elem else None

            # Try to extract department
            department_elem = job_elem.find_next(class_=lambda x: x and "department" in x.lower()) if hasattr(job_elem, 'find_next') else None
            department = department_elem.get_text(strip=True) if department_elem else None

            # Fetch job details page for full description
            description, requirements = self._fetch_job_details(job_url)

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, description)

            return JobData(
                title=title,
                url=job_url,
                company_name=company_name,
                source="ashby",
                description=description,
                requirements=requirements,
                location=location,
                remote_policy=remote_policy,
                tech_stack=[],  # Extracted by parser agent if LLM parsing is enabled
            )

        except Exception as e:
            logger.error(f"Error parsing Ashby job: {e}")
            return None

    def _fetch_job_details(self, job_url: str) -> tuple[str, str]:
        """Fetch full job details from the job posting page.

        Args:
            job_url: URL to the job posting

        Returns:
            Tuple of (description, requirements)
        """
        try:
            response = self.client.get(job_url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # Find the main job description container
            # Ashby typically uses specific class names
            description_container = (
                soup.select_one(".job-description")
                or soup.select_one('[class*="description"]')
                or soup.select_one("main")
            )

            if not description_container:
                return "", ""

            # Get full text
            full_text = description_container.get_text(separator="\n", strip=True)

            # Try to split into sections
            description, requirements = self._split_job_sections(full_text)

            return description, requirements

        except Exception as e:
            logger.error(f"Error fetching Ashby job details from {job_url}: {e}")
            return "", ""

    def _split_job_sections(self, full_text: str) -> tuple[str, str]:
        """Split job text into description and requirements.

        Args:
            full_text: Full job posting text

        Returns:
            Tuple of (description, requirements)
        """
        lines = full_text.split("\n")
        description_lines = []
        requirements_lines = []
        current_section = "description"

        for line in lines:
            line_lower = line.lower().strip()

            if any(
                kw in line_lower
                for kw in [
                    "requirement",
                    "qualification",
                    "what you'll need",
                    "what you need",
                    "what we're looking for",
                ]
            ):
                current_section = "requirements"
                continue
            elif any(
                kw in line_lower
                for kw in ["about", "description", "role", "position", "job summary", "what you'll do"]
            ):
                current_section = "description"
                continue

            if line.strip():
                if current_section == "description":
                    description_lines.append(line)
                else:
                    requirements_lines.append(line)

        return "\n".join(description_lines), "\n".join(requirements_lines)
