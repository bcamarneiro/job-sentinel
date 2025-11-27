"""Remote OK job board scraper.

Remote OK is a popular remote job board with a JSON API.
URL: https://remoteok.com/
API: https://remoteok.com/api
"""

import logging
from typing import Optional
from datetime import datetime

from .base import BaseScraper, CompanyData, JobData

logger = logging.getLogger(__name__)


class RemoteOKScraper(BaseScraper):
    """Scraper for Remote OK job board using their public API."""

    BASE_URL = "https://remoteok.com"
    API_URL = "https://remoteok.com/api"

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Search for jobs on Remote OK.

        Args:
            query: Search query (job title, skills, etc.)
            location: Location filter (not used - all jobs are remote)

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            logger.info("Fetching jobs from Remote OK API")

            # Remote OK has a public API that returns JSON
            response = self.client.get(self.API_URL)
            response.raise_for_status()

            job_list = response.json()

            # First item is metadata, skip it
            if job_list and isinstance(job_list, list):
                job_list = job_list[1:]

            logger.info(f"Found {len(job_list)} jobs from Remote OK")

            for job_json in job_list:
                job_data = self._parse_job_json(job_json, query)
                if job_data:
                    jobs.append(job_data)

            self._rate_limit()

        except Exception as e:
            logger.error(f"Error scraping Remote OK: {e}")

        # Filter by query
        if query:
            query_lower = query.lower()
            jobs = [
                job for job in jobs
                if query_lower in job.title.lower() or
                   (job.description and query_lower in job.description.lower()) or
                   any(query_lower in tag.lower() for tag in job.tech_stack)
            ]

        return jobs[:50]  # Limit to 50 results

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Remote OK doesn't support company-specific scraping via standard API."""
        logger.warning("Remote OK scraper doesn't support company-specific scraping")
        return []

    def extract_companies(self) -> list[CompanyData]:
        """Extract unique companies from Remote OK job listings.

        Returns:
            List of CompanyData objects with company information
        """
        companies_dict = {}

        try:
            logger.info("Extracting companies from Remote OK API")

            response = self.client.get(self.API_URL)
            response.raise_for_status()

            job_list = response.json()

            # First item is metadata, skip it
            if job_list and isinstance(job_list, list):
                job_list = job_list[1:]

            logger.info(f"Processing {len(job_list)} jobs from Remote OK for company extraction")

            for job_json in job_list:
                try:
                    company_name = job_json.get("company")
                    if not company_name:
                        continue

                    # Remote OK API provides company_url
                    company_url = job_json.get("company_url")

                    # Track or update company
                    if company_name not in companies_dict:
                        company_data = CompanyData(
                            name=company_name,
                            source="remoteok",
                            job_count=1,
                        )

                        # Extract domain from company URL
                        if company_url:
                            company_data.careers_url = company_url
                            company_data.domain = company_data.extract_domain_from_url(company_url)

                        companies_dict[company_name] = company_data
                    else:
                        # Increment job count for existing company
                        companies_dict[company_name].job_count += 1

                except Exception as e:
                    logger.debug(f"Error extracting company from job: {e}")
                    continue

            self._rate_limit()

        except Exception as e:
            logger.error(f"Error extracting companies from Remote OK: {e}")

        companies = list(companies_dict.values())
        logger.info(f"Extracted {len(companies)} unique companies from Remote OK")

        return companies

    def _parse_job_json(self, job_json: dict, query: str) -> Optional[JobData]:
        """Parse a job JSON object from Remote OK API.

        Args:
            job_json: Raw job JSON from API
            query: Search query for context

        Returns:
            JobData object or None if parsing fails
        """
        try:
            # Remote OK API fields
            job_id = job_json.get("id")
            slug = job_json.get("slug")

            if not job_id or not slug:
                return None

            title = job_json.get("position", "")
            if not title:
                return None

            url = f"{self.BASE_URL}/remote-jobs/{slug}"
            company_name = job_json.get("company", "Unknown Company")

            # Description
            description = job_json.get("description", "")
            if len(description) > 2000:
                description = description[:2000] + "..."

            # Location (usually "Anywhere" or specific regions)
            location = job_json.get("location")

            # Tags/tech stack
            tags = job_json.get("tags", [])
            tech_stack = [tag for tag in tags if tag] if tags else []

            # Salary info
            salary_min = job_json.get("salary_min")
            salary_max = job_json.get("salary_max")

            # Try to extract more specific location if available
            if not location:
                location = "Anywhere"

            # Date posted
            epoch = job_json.get("epoch")
            created_at = None
            if epoch:
                try:
                    created_at = datetime.fromtimestamp(epoch)
                except Exception:
                    pass

            # Employment type (Remote OK doesn't always provide this)
            employment_type = None
            if "contract" in title.lower() or any("contract" in tag.lower() for tag in tech_stack):
                employment_type = "contract"
            elif "intern" in title.lower() or any("intern" in tag.lower() for tag in tech_stack):
                employment_type = "internship"
            elif "part" in title.lower() and "time" in title.lower():
                employment_type = "part_time"
            else:
                employment_type = "full_time"

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="remoteok",
                description=description,
                location=location,
                remote_policy="remote",  # All jobs on Remote OK are remote
                tech_stack=tech_stack,
                salary_min=salary_min,
                salary_max=salary_max,
                currency="USD" if salary_min or salary_max else None,
                employment_type=employment_type,
            )

        except Exception as e:
            logger.error(f"Error parsing Remote OK job: {e}")
            return None
