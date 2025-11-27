"""We Work Remotely job board scraper.

We Work Remotely is one of the largest remote work communities.
URL: https://weworkremotely.com/
"""

import logging
import re
from typing import Optional
from datetime import datetime

from bs4 import BeautifulSoup

from .base import BaseScraper, CompanyData, JobData

logger = logging.getLogger(__name__)


class WeWorkRemotelyScraper(BaseScraper):
    """Scraper for We Work Remotely job board."""

    BASE_URL = "https://weworkremotely.com"

    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Search for jobs on We Work Remotely.

        Args:
            query: Search query (job title, skills, etc.)
            location: Location filter (not used - all jobs are remote)

        Returns:
            List of JobData objects
        """
        jobs = []

        try:
            # We Work Remotely categories (RSS feeds)
            categories = [
                "remote-programming-jobs",
                "remote-devops-sysadmin-jobs",
                "remote-product-jobs",
                "remote-design-jobs",
                "remote-customer-support-jobs",
                "remote-sales-marketing-jobs",
            ]

            for category in categories:
                url = f"{self.BASE_URL}/categories/{category}"
                logger.info(f"Fetching We Work Remotely jobs from {category}")

                response = self.client.get(url)
                response.raise_for_status()

                # Parse as XML (RSS feed)
                soup = BeautifulSoup(response.text, "xml")

                # Find job listings in RSS items
                job_items = soup.find_all("item")

                for job_item in job_items:
                    job_data = self._parse_rss_item(job_item)
                    if job_data:
                        jobs.append(job_data)

                self._rate_limit()

        except Exception as e:
            logger.error(f"Error scraping We Work Remotely: {e}")

        # Filter by query
        if query:
            query_lower = query.lower()
            jobs = [
                job for job in jobs
                if query_lower in job.title.lower() or
                   (job.description and query_lower in job.description.lower())
            ]

        return jobs[:50]  # Limit to 50 results

    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """We Work Remotely doesn't support company-specific scraping."""
        logger.warning("We Work Remotely scraper doesn't support company-specific scraping")
        return []

    def extract_companies(self) -> list[CompanyData]:
        """Extract unique companies from We Work Remotely job listings.

        Returns:
            List of CompanyData objects with company information
        """
        companies_dict = {}

        try:
            logger.info("Extracting companies from We Work Remotely")

            # We Work Remotely categories (RSS feeds)
            categories = [
                "remote-programming-jobs",
                "remote-devops-sysadmin-jobs",
                "remote-product-jobs",
                "remote-design-jobs",
                "remote-customer-support-jobs",
                "remote-sales-marketing-jobs",
            ]

            for category in categories:
                url = f"{self.BASE_URL}/categories/{category}"
                logger.debug(f"Processing category: {category}")

                response = self.client.get(url)
                response.raise_for_status()

                # Parse as XML (RSS feed)
                soup = BeautifulSoup(response.text, "xml")

                # Find job listings in RSS items
                job_items = soup.find_all("item")

                for job_item in job_items:
                    try:
                        # Extract title (format: "Company: Job Title")
                        title_elem = job_item.find("title")
                        if not title_elem:
                            continue

                        title_text = title_elem.get_text(strip=True)

                        # Split company and title
                        company_name = None
                        if ": " in title_text:
                            company_name, _ = title_text.split(": ", 1)

                        if not company_name or company_name == "Unknown Company":
                            continue

                        # Extract job URL - might contain company website
                        link_elem = job_item.find("link")
                        job_url = link_elem.get_text(strip=True) if link_elem else None

                        # Track or update company
                        if company_name not in companies_dict:
                            company_data = CompanyData(
                                name=company_name,
                                source="weworkremotely",
                                job_count=1,
                            )

                            # WWR doesn't provide direct company URL in RSS
                            # Job URL goes to WWR, not company site
                            # We'll rely on company_finder agent to find the actual domain

                            companies_dict[company_name] = company_data
                        else:
                            # Increment job count for existing company
                            companies_dict[company_name].job_count += 1

                    except Exception as e:
                        logger.debug(f"Error extracting company from RSS item: {e}")
                        continue

                self._rate_limit()

        except Exception as e:
            logger.error(f"Error extracting companies from We Work Remotely: {e}")

        companies = list(companies_dict.values())
        logger.info(f"Extracted {len(companies)} unique companies from We Work Remotely")

        return companies

    def _parse_rss_item(self, item) -> Optional[JobData]:
        """Parse a job from RSS feed item.

        Args:
            item: BeautifulSoup RSS item element

        Returns:
            JobData object or None if parsing fails
        """
        try:
            # Extract title (format: "Company: Job Title")
            title_elem = item.find("title")
            if not title_elem:
                return None

            title_text = title_elem.get_text(strip=True)

            # Split company and title
            if ": " in title_text:
                company_name, title = title_text.split(": ", 1)
            else:
                company_name = "Unknown Company"
                title = title_text

            # Extract URL
            link_elem = item.find("link")
            if not link_elem:
                return None
            url = link_elem.get_text(strip=True)

            # Extract location (region)
            region_elem = item.find("region")
            location = region_elem.get_text(strip=True) if region_elem else None

            # Extract description (contains HTML)
            desc_elem = item.find("description")
            description = None
            if desc_elem:
                # Parse HTML in description
                desc_html = desc_elem.get_text()
                # Remove HTML tags
                desc_soup = BeautifulSoup(desc_html, "html.parser")
                description = desc_soup.get_text(separator="\n", strip=True)

                # Limit length
                if len(description) > 2000:
                    description = description[:2000] + "..."

            return JobData(
                title=title,
                url=url,
                company_name=company_name,
                source="weworkremotely",
                description=description,
                location=location,
                remote_policy="remote",  # All jobs on WWR are remote
                tech_stack=[],
            )

        except Exception as e:
            logger.error(f"Error parsing We Work Remotely RSS item: {e}")
            return None
