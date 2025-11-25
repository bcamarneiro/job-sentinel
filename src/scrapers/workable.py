"""Workable job board scraper.

Workable is a popular ATS used by many companies.
Their public jobs page is available at: https://{company}.workable.com/api/v3/accounts/{account}/jobs
"""

import logging
from typing import Optional
from datetime import datetime

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class WorkableScraper(BaseScraper):
    """Scraper for Workable job boards."""

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's Workable board.

        Args:
            company_name: Name of the company
            company_domain: Workable subdomain or full careers URL

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Extract company identifier from domain
            if "workable.com" in company_domain:
                # Extract subdomain from full URL
                board_id = company_domain.split("//")[-1].split(".")[0]
            else:
                board_id = company_domain.split(".")[0]

            board_id = board_id.replace(" ", "-").lower()

            # Workable uses a public jobs endpoint
            url = f"https://{board_id}.workable.com/api/v3/accounts/{board_id}/jobs"
            logger.info(f"Fetching Workable jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            data = response.json()
            job_list = data.get("jobs", [])

            logger.info(f"Found {len(job_list)} jobs for {company_name}")

            for job in job_list:
                job_data = self._parse_workable_job(job, company_name, board_id)
                if job_data:
                    jobs.append(job_data)

                self._rate_limit()

        except Exception as e:
            logger.error(f"Error scraping Workable for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Workable doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("Workable search_jobs not implemented for MVP")
        return []

    def _parse_workable_job(
        self, job_json: dict, company_name: str, board_id: str
    ) -> Optional[JobData]:
        """Parse a Workable job JSON into JobData.

        Args:
            job_json: Raw job JSON from Workable API
            company_name: Name of the company
            board_id: Workable board identifier

        Returns:
            JobData object or None if parsing fails
        """
        try:
            shortcode = job_json.get("shortcode")
            title = job_json.get("title")

            if not all([shortcode, title]):
                logger.warning(f"Missing required fields in Workable job: {job_json}")
                return None

            # Construct job URL
            url = f"https://{board_id}.workable.com/j/{shortcode}"

            # Extract location
            location_data = job_json.get("location", {})
            location_parts = []
            if location_data.get("city"):
                location_parts.append(location_data["city"])
            if location_data.get("country"):
                location_parts.append(location_data["country"])
            location = ", ".join(location_parts) if location_parts else None

            # Extract employment type
            employment_type_raw = job_json.get("employment_type")
            employment_type = self._map_employment_type(employment_type_raw)

            # Extract description
            description = job_json.get("description", "")
            requirements_html = job_json.get("requirements", "")
            benefits_html = job_json.get("benefits", "")

            # Parse HTML content
            description_text = self._html_to_text(description)
            requirements_text = self._html_to_text(requirements_html)
            benefits_text = self._html_to_text(benefits_html)

            # Detect remote policy
            remote = job_json.get("remote", False)
            telecommuting = job_json.get("telecommuting", False)

            if remote or telecommuting:
                remote_policy = "remote"
            else:
                remote_policy = self._detect_remote_policy(title, location, description_text)

            # Parse created date
            created_at_str = job_json.get("created_at")
            created_at = None
            if created_at_str:
                try:
                    created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                except Exception:
                    pass

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="workable",
                description=description_text,
                requirements=requirements_text,
                nice_to_have=benefits_text,  # Benefits as nice-to-have
                location=location,
                employment_type=employment_type,
                remote_policy=remote_policy,
                tech_stack=[],  # Will be extracted by parser agent in Phase 2
            )

        except Exception as e:
            logger.error(f"Error parsing Workable job: {e}")
            return None

    def _html_to_text(self, html_content: str) -> str:
        """Convert HTML to plain text.

        Args:
            html_content: HTML content

        Returns:
            Plain text
        """
        if not html_content:
            return ""

        soup = BeautifulSoup(html_content, "html.parser")
        return soup.get_text(separator="\n", strip=True)

    def _map_employment_type(self, employment_type: Optional[str]) -> Optional[str]:
        """Map Workable employment type to standard format.

        Args:
            employment_type: Workable employment type value

        Returns:
            Standardized employment type
        """
        if not employment_type:
            return None

        type_lower = employment_type.lower()

        if "full" in type_lower:
            return "full_time"
        elif "part" in type_lower:
            return "part_time"
        elif "contract" in type_lower or "freelance" in type_lower:
            return "contract"
        elif "intern" in type_lower:
            return "internship"
        elif "temporary" in type_lower or "temp" in type_lower:
            return "temporary"

        return employment_type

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

        if any(keyword in text for keyword in ["fully remote", "100% remote", "remote-first"]):
            return "remote"
        elif any(keyword in text for keyword in ["hybrid", "flexible"]):
            return "hybrid"
        elif any(keyword in text for keyword in ["remote", "work from home", "wfh"]):
            return "remote"
        elif any(keyword in text for keyword in ["on-site", "onsite", "in-office"]):
            return "onsite"

        return "unknown"
