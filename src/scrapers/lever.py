"""Lever job board scraper.

Lever is a popular ATS used by many tech companies.
Their public API is available at: https://api.lever.co/v0/postings/{company}
"""

import logging
from typing import Optional
from datetime import datetime

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class LeverScraper(BaseScraper):
    """Scraper for Lever job boards."""

    BASE_URL = "https://api.lever.co/v0/postings"

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's Lever board.

        Args:
            company_name: Name of the company
            company_domain: Lever board identifier (company subdomain)

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Extract company identifier from domain
            board_id = company_domain.split(".")[0] if "." in company_domain else company_domain
            board_id = board_id.replace(" ", "-").lower()

            # Fetch all jobs from the board
            url = f"{self.BASE_URL}/{board_id}"
            logger.info(f"Fetching Lever jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            job_list = response.json()

            logger.info(f"Found {len(job_list)} jobs for {company_name}")

            for job in job_list:
                job_data = self._parse_lever_job(job, company_name)
                if job_data:
                    jobs.append(job_data)

                self._rate_limit()

        except Exception as e:
            logger.error(f"Error scraping Lever for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Lever doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("Lever search_jobs not implemented for MVP")
        return []

    def _parse_lever_job(self, job_json: dict, company_name: str) -> Optional[JobData]:
        """Parse a Lever job JSON into JobData.

        Args:
            job_json: Raw job JSON from Lever API
            company_name: Name of the company

        Returns:
            JobData object or None if parsing fails
        """
        try:
            job_id = job_json.get("id")
            title = job_json.get("text")
            url = job_json.get("hostedUrl")

            if not all([job_id, title, url]):
                logger.warning(f"Missing required fields in Lever job: {job_json}")
                return None

            # Extract location
            categories = job_json.get("categories", {})
            location = categories.get("location")

            # Extract commitment (employment type)
            commitment = categories.get("commitment")
            employment_type = self._map_commitment(commitment)

            # Parse description (HTML content)
            description_html = job_json.get("description", "")
            lists = job_json.get("lists", [])
            additional_html = job_json.get("additional", "")

            description, requirements, nice_to_have = self._parse_job_content(
                description_html, lists, additional_html
            )

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, description)

            # Parse created date
            created_at_timestamp = job_json.get("createdAt")
            created_at = None
            if created_at_timestamp:
                try:
                    created_at = datetime.fromtimestamp(created_at_timestamp / 1000)
                except Exception:
                    pass

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="lever",
                description=description,
                requirements=requirements,
                nice_to_have=nice_to_have,
                location=location,
                employment_type=employment_type,
                remote_policy=remote_policy,
                tech_stack=[],  # Will be extracted by parser agent in Phase 2
            )

        except Exception as e:
            logger.error(f"Error parsing Lever job: {e}")
            return None

    def _parse_job_content(
        self, description_html: str, lists: list, additional_html: str
    ) -> tuple[str, str, str]:
        """Parse HTML content into structured sections.

        Args:
            description_html: HTML job description
            lists: Structured lists from Lever (requirements, etc.)
            additional_html: Additional HTML content

        Returns:
            Tuple of (description, requirements, nice_to_have)
        """
        # Parse main description
        description = ""
        if description_html:
            soup = BeautifulSoup(description_html, "html.parser")
            description = soup.get_text(separator="\n", strip=True)

        # Parse structured lists for requirements
        requirements = ""
        nice_to_have = ""

        for lst in lists:
            list_text = lst.get("text", "")
            list_content = lst.get("content", "")

            if list_content:
                soup = BeautifulSoup(list_content, "html.parser")
                content_text = soup.get_text(separator="\n", strip=True)

                list_text_lower = list_text.lower()
                if any(kw in list_text_lower for kw in ["requirement", "qualification", "must have"]):
                    requirements += f"{list_text}\n{content_text}\n\n"
                elif any(kw in list_text_lower for kw in ["nice to have", "bonus", "preferred", "plus"]):
                    nice_to_have += f"{list_text}\n{content_text}\n\n"
                else:
                    description += f"\n{list_text}\n{content_text}\n"

        # Parse additional content
        if additional_html:
            soup = BeautifulSoup(additional_html, "html.parser")
            additional_text = soup.get_text(separator="\n", strip=True)
            description += f"\n{additional_text}"

        return description.strip(), requirements.strip(), nice_to_have.strip()

    def _map_commitment(self, commitment: Optional[str]) -> Optional[str]:
        """Map Lever commitment to standard employment type.

        Args:
            commitment: Lever commitment value

        Returns:
            Standardized employment type
        """
        if not commitment:
            return None

        commitment_lower = commitment.lower()

        if "full" in commitment_lower:
            return "full_time"
        elif "part" in commitment_lower:
            return "part_time"
        elif "contract" in commitment_lower or "contractor" in commitment_lower:
            return "contract"
        elif "intern" in commitment_lower:
            return "internship"

        return commitment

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
