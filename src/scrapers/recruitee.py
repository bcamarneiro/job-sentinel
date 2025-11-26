"""Recruitee job board scraper.

Recruitee is a collaborative hiring platform popular in Europe.
Their public API is available at: https://{company}.recruitee.com/api/offers
"""

import logging
from typing import Optional

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class RecruiteeScraper(BaseScraper):
    """Scraper for Recruitee job boards."""

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's Recruitee board.

        Args:
            company_name: Name of the company
            company_domain: Recruitee subdomain or full URL

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Extract company identifier from domain
            if "recruitee.com" in company_domain:
                # Extract subdomain from full URL
                board_id = company_domain.split("//")[-1].split(".")[0]
            else:
                board_id = company_domain.split(".")[0]

            board_id = board_id.replace(" ", "-").lower()

            # Recruitee has a public API endpoint for job offers
            url = f"https://{board_id}.recruitee.com/api/offers"
            logger.info(f"Fetching Recruitee jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            data = response.json()
            job_list = data.get("offers", [])

            logger.info(f"Found {len(job_list)} jobs for {company_name}")

            for job in job_list:
                job_data = self._parse_recruitee_job(job, company_name, board_id)
                if job_data:
                    jobs.append(job_data)

        except Exception as e:
            logger.error(f"Error scraping Recruitee for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Recruitee doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("Recruitee search_jobs not implemented for MVP")
        return []

    def _parse_recruitee_job(
        self, job_json: dict, company_name: str, board_id: str
    ) -> Optional[JobData]:
        """Parse a Recruitee job JSON into JobData.

        Args:
            job_json: Raw job JSON from Recruitee API
            company_name: Name of the company
            board_id: Recruitee board identifier

        Returns:
            JobData object or None if parsing fails
        """
        try:
            job_id = job_json.get("id")
            title = job_json.get("title")
            slug = job_json.get("slug")

            if not all([job_id, title]):
                logger.warning(f"Missing required fields in Recruitee job: {job_json}")
                return None

            # Construct job URL
            url = f"https://{board_id}.recruitee.com/o/{slug}" if slug else f"https://{board_id}.recruitee.com/o/{job_id}"

            # Extract location
            location = job_json.get("location")

            # Extract department
            department = job_json.get("department")

            # Extract description
            description = job_json.get("description", "")
            requirements = job_json.get("requirements", "")

            # Parse HTML if needed
            if description and ("<" in description or ">" in description):
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(description, "html.parser")
                description = soup.get_text(separator="\n", strip=True)

            if requirements and ("<" in requirements or ">" in requirements):
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(requirements, "html.parser")
                requirements = soup.get_text(separator="\n", strip=True)

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, description)

            # Check if job is explicitly marked as remote
            if job_json.get("remote"):
                remote_policy = "remote"

            # Extract employment type
            employment_type = job_json.get("employment_type_code")
            if employment_type:
                employment_type = self._map_employment_type(employment_type)

            # Extract tags/skills as tech stack
            tags = job_json.get("tags", [])
            tech_stack = [tag.get("name") for tag in tags if isinstance(tag, dict) and tag.get("name")]

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="recruitee",
                description=description,
                requirements=requirements,
                location=location,
                employment_type=employment_type,
                remote_policy=remote_policy,
                tech_stack=tech_stack,
            )

        except Exception as e:
            logger.error(f"Error parsing Recruitee job: {e}")
            return None

    def _map_employment_type(self, employment_type: str) -> Optional[str]:
        """Map Recruitee employment type to standard format.

        Args:
            employment_type: Recruitee employment type value

        Returns:
            Standardized employment type
        """
        if not employment_type:
            return None

        type_lower = employment_type.lower()

        if "full" in type_lower or "fulltime" in type_lower:
            return "full_time"
        elif "part" in type_lower or "parttime" in type_lower:
            return "part_time"
        elif "contract" in type_lower or "freelance" in type_lower:
            return "contract"
        elif "intern" in type_lower:
            return "internship"
        elif "temporary" in type_lower or "temp" in type_lower:
            return "temporary"

        return employment_type
