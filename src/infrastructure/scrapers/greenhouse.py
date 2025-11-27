"""Greenhouse job board scraper.

Greenhouse is a popular ATS used by many tech companies.
Their public API is available at: https://boards-api.greenhouse.io/
"""

import logging
from typing import Optional

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class GreenhouseScraper(BaseScraper):
    """Scraper for Greenhouse job boards."""

    BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's Greenhouse board.

        Args:
            company_name: Name of the company
            company_domain: Greenhouse board identifier (e.g., 'embed' subdomain)

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Get the board identifier (usually company name in lowercase with hyphens)
            board_id = company_domain.split(".")[0] if "." in company_domain else company_domain
            board_id = board_id.replace(" ", "-").lower()

            # Fetch all jobs from the board (list endpoint - basic info only)
            url = f"{self.BASE_URL}/{board_id}/jobs"
            logger.info(f"Fetching Greenhouse jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            data = response.json()
            job_list = data.get("jobs", [])

            logger.info(f"Found {len(job_list)} jobs for {company_name}, fetching details...")

            for job in job_list:
                # Fetch full job details including content
                job_id = job.get("id")
                if job_id:
                    detail_url = f"{self.BASE_URL}/{board_id}/jobs/{job_id}"
                    try:
                        detail_response = self.client.get(detail_url)
                        detail_response.raise_for_status()
                        job_detail = detail_response.json()

                        job_data = self._parse_greenhouse_job(job_detail, company_name)
                        if job_data:
                            jobs.append(job_data)
                    except Exception as e:
                        logger.warning(f"Error fetching details for job {job_id}: {e}")
                        # Fall back to basic job info without content
                        job_data = self._parse_greenhouse_job(job, company_name)
                        if job_data:
                            jobs.append(job_data)

        except Exception as e:
            logger.error(f"Error scraping Greenhouse for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Greenhouse doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("Greenhouse search_jobs not implemented for MVP")
        return []

    def _parse_greenhouse_job(self, job_json: dict, company_name: str) -> Optional[JobData]:
        """Parse a Greenhouse job JSON into JobData.

        Args:
            job_json: Raw job JSON from Greenhouse API
            company_name: Name of the company

        Returns:
            JobData object or None if parsing fails
        """
        try:
            job_id = job_json.get("id")
            title = job_json.get("title")
            absolute_url = job_json.get("absolute_url")

            if not all([job_id, title, absolute_url]):
                logger.warning(f"Missing required fields in Greenhouse job: {job_json}")
                return None

            # Extract location
            location_obj = job_json.get("location", {})
            location = location_obj.get("name") if location_obj else None

            # Parse description (HTML content)
            content = job_json.get("content", "")
            description, requirements, nice_to_have = self._parse_job_content(content)

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, content)

            return JobData(
                title=title,
                url=absolute_url,
                company_name=company_name,
                source="greenhouse",
                description=description,
                requirements=requirements,
                nice_to_have=nice_to_have,
                location=location,
                remote_policy=remote_policy,
                tech_stack=[],  # Extracted by parser agent if LLM parsing is enabled
            )

        except Exception as e:
            logger.error(f"Error parsing Greenhouse job: {e}")
            return None

    def _parse_job_content(self, html_content: str) -> tuple[str, str, str]:
        """Parse HTML content into structured sections.

        Args:
            html_content: HTML job description

        Returns:
            Tuple of (description, requirements, nice_to_have)
        """
        if not html_content:
            return "", "", ""

        soup = BeautifulSoup(html_content, "html.parser")

        # Extract text
        full_text = soup.get_text(separator="\n", strip=True)

        # Try to identify sections
        description = ""
        requirements = ""
        nice_to_have = ""

        # Simple heuristic: split by common headers
        sections = full_text.split("\n")
        current_section = "description"

        for line in sections:
            line_lower = line.lower().strip()

            if any(
                keyword in line_lower
                for keyword in ["requirements", "qualifications", "what you'll need"]
            ):
                current_section = "requirements"
                continue
            elif any(
                keyword in line_lower
                for keyword in ["nice to have", "bonus", "preferred", "plus"]
            ):
                current_section = "nice_to_have"
                continue
            elif any(keyword in line_lower for keyword in ["about", "description", "role"]):
                current_section = "description"
                continue

            if line.strip():
                if current_section == "description":
                    description += line + "\n"
                elif current_section == "requirements":
                    requirements += line + "\n"
                elif current_section == "nice_to_have":
                    nice_to_have += line + "\n"

        return description.strip(), requirements.strip(), nice_to_have.strip()
