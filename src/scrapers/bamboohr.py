"""BambooHR job board scraper.

BambooHR is an HR platform with a careers page feature.
Their public jobs endpoint: https://{company}.bamboohr.com/careers/list
"""

import logging
from typing import Optional
from datetime import datetime

from bs4 import BeautifulSoup

from .base import BaseScraper, JobData

logger = logging.getLogger(__name__)


class BambooHRScraper(BaseScraper):
    """Scraper for BambooHR job boards."""

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs from a company's BambooHR careers page.

        Args:
            company_name: Name of the company
            company_domain: BambooHR subdomain or full careers URL

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # Extract company identifier from domain
            if "bamboohr.com" in company_domain:
                # Extract subdomain from full URL
                board_id = company_domain.split("//")[-1].split(".")[0]
            else:
                board_id = company_domain.split(".")[0]

            board_id = board_id.replace(" ", "-").lower()

            # Try the jobs list endpoint first
            url = f"https://{board_id}.bamboohr.com/careers/list"
            logger.info(f"Fetching BambooHR jobs for {company_name} at {url}")

            response = self.client.get(url)
            response.raise_for_status()

            # BambooHR returns HTML, need to parse it
            soup = BeautifulSoup(response.text, "html.parser")

            # Find job listings (this varies by BambooHR version)
            # Common selectors for job listings
            job_elements = soup.select(".BambooHR-ATS-board__list-item") or \
                          soup.select(".BambooHR-ATS-Jobs-Item") or \
                          soup.select("li.opening")

            logger.info(f"Found {len(job_elements)} jobs for {company_name}")

            for job_elem in job_elements:
                job_data = self._parse_bamboohr_job(job_elem, company_name, board_id)
                if job_data:
                    jobs.append(job_data)

                self._rate_limit()

        except Exception as e:
            logger.error(f"Error scraping BambooHR for {company_name}: {e}")

        return jobs

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """BambooHR doesn't have a global search API.

        This method would need to iterate through known companies.
        For MVP, we'll implement company-specific scraping.
        """
        logger.warning("BambooHR search_jobs not implemented for MVP")
        return []

    def _parse_bamboohr_job(
        self, job_elem, company_name: str, board_id: str
    ) -> Optional[JobData]:
        """Parse a BambooHR job element into JobData.

        Args:
            job_elem: BeautifulSoup job element
            company_name: Name of the company
            board_id: BambooHR board identifier

        Returns:
            JobData object or None if parsing fails
        """
        try:
            # Try different selectors based on BambooHR version
            title_elem = job_elem.select_one(".BambooHR-ATS-Jobs-Item__title") or \
                        job_elem.select_one("a.BambooHR-ATS-board__list-item-title") or \
                        job_elem.select_one("h2 a") or \
                        job_elem.select_one("a")

            if not title_elem:
                logger.warning("Could not find title in BambooHR job element")
                return None

            title = title_elem.get_text(strip=True)
            job_url = title_elem.get("href", "")

            # Make URL absolute if relative
            if job_url.startswith("/"):
                job_url = f"https://{board_id}.bamboohr.com{job_url}"
            elif not job_url.startswith("http"):
                logger.warning(f"Invalid job URL: {job_url}")
                return None

            # Try to extract location
            location_elem = job_elem.select_one(".BambooHR-ATS-Jobs-Item__location") or \
                           job_elem.select_one(".location") or \
                           job_elem.select_one("span.location")

            location = location_elem.get_text(strip=True) if location_elem else None

            # Try to extract department
            department_elem = job_elem.select_one(".BambooHR-ATS-Jobs-Item__department") or \
                             job_elem.select_one(".department")

            department = department_elem.get_text(strip=True) if department_elem else None

            # Fetch job details page for full description
            description, requirements, employment_type = self._fetch_job_details(job_url)

            # Detect remote policy
            remote_policy = self._detect_remote_policy(title, location, description)

            return JobData(
                title=title,
                url=job_url,
                company_name=company_name,
                source="bamboohr",
                description=description,
                requirements=requirements,
                location=location,
                employment_type=employment_type,
                remote_policy=remote_policy,
                tech_stack=[],  # Will be extracted by parser agent in Phase 2
            )

        except Exception as e:
            logger.error(f"Error parsing BambooHR job: {e}")
            return None

    def _fetch_job_details(self, job_url: str) -> tuple[str, str, Optional[str]]:
        """Fetch full job details from the job posting page.

        Args:
            job_url: URL to the job posting

        Returns:
            Tuple of (description, requirements, employment_type)
        """
        try:
            response = self.client.get(job_url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # Find the main job description container
            description_container = soup.select_one(".BambooHR-ATS-Description") or \
                                   soup.select_one(".description") or \
                                   soup.select_one("#jobDescription")

            if not description_container:
                return "", "", None

            # Get full text
            full_text = description_container.get_text(separator="\n", strip=True)

            # Try to split into sections
            description, requirements = self._split_job_sections(full_text)

            # Try to find employment type
            employment_type_elem = soup.select_one(".BambooHR-ATS-Jobs-Item__type") or \
                                   soup.select_one(".employment-type")

            employment_type = None
            if employment_type_elem:
                type_text = employment_type_elem.get_text(strip=True).lower()
                employment_type = self._map_employment_type(type_text)

            return description, requirements, employment_type

        except Exception as e:
            logger.error(f"Error fetching BambooHR job details from {job_url}: {e}")
            return "", "", None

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

            if any(kw in line_lower for kw in ["requirement", "qualification", "what you'll need", "what you need"]):
                current_section = "requirements"
                continue
            elif any(kw in line_lower for kw in ["about", "description", "role", "position", "job summary"]):
                current_section = "description"
                continue

            if line.strip():
                if current_section == "description":
                    description_lines.append(line)
                else:
                    requirements_lines.append(line)

        return "\n".join(description_lines), "\n".join(requirements_lines)

    def _map_employment_type(self, employment_type: str) -> Optional[str]:
        """Map BambooHR employment type to standard format.

        Args:
            employment_type: BambooHR employment type value

        Returns:
            Standardized employment type
        """
        if not employment_type:
            return None

        type_lower = employment_type.lower()

        if "full" in type_lower or "full-time" in type_lower:
            return "full_time"
        elif "part" in type_lower or "part-time" in type_lower:
            return "part_time"
        elif "contract" in type_lower or "freelance" in type_lower:
            return "contract"
        elif "intern" in type_lower:
            return "internship"
        elif "temporary" in type_lower or "temp" in type_lower:
            return "temporary"

        return None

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
