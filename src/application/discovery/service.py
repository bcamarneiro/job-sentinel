"""Company discovery service using Brave Search API."""

import logging
import re
from typing import Optional
from urllib.parse import urlparse

from src.infrastructure.database.models import Company, UserProfile
from src.core.interfaces.base_service import BaseService

logger = logging.getLogger(__name__)


class CompanyDiscoveryService(BaseService):
    """Discover tech companies hiring for remote positions using search APIs."""

    # Known job board URL patterns
    BOARD_PATTERNS = {
        "greenhouse": [
            r"([^.]+)\.greenhouse\.io",  # subdomain.greenhouse.io
            r"boards\.greenhouse\.io/([^/]+)",  # boards.greenhouse.io/company
            r"greenhouse\.io/([^/]+)",  # greenhouse.io/company
        ],
        "lever": [
            r"jobs\.lever\.co/([^/]+)",  # jobs.lever.co/company
        ],
        "workable": [
            r"apply\.workable\.com/([^/]+)",  # apply.workable.com/company
        ],
        "bamboohr": [
            r"([^.]+)\.bamboohr\.com",  # company.bamboohr.com
        ],
        "ashbyhq": [
            r"jobs\.ashbyhq\.com/([^/]+)",  # jobs.ashbyhq.com/company
            r"([^.]+)\.ashbyhq\.com",  # company.ashbyhq.com
        ],
    }

    def discover_tech_companies_hiring(
        self,
        keywords: list[str],
        locations: list[str] = ["Remote"],
        limit: int = 50,
        use_brave: bool = True,
    ) -> list[dict]:
        """Discover companies hiring using search APIs.

        Args:
            keywords: Tech skills/keywords to search for (e.g., ["React", "TypeScript"])
            locations: Location preferences (default: ["Remote"])
            limit: Maximum number of results per search
            use_brave: Whether to use Brave Search API (default: True)

        Returns:
            List of discovered company dictionaries with name, board_type, identifier, url
        """
        discovered = []

        # Build search queries for different job boards
        queries = self._build_search_queries(keywords, locations)

        logger.info(f"Running {len(queries)} search queries to discover companies")

        for query in queries:
            logger.info(f"Searching: {query}")

            if use_brave:
                results = self._search_brave(query, limit=min(limit, 20))
            else:
                logger.warning("Brave Search disabled, skipping")
                continue

            # Extract companies from search results
            companies = self._extract_companies_from_results(results)
            discovered.extend(companies)

        # Deduplicate by company identifier
        unique_companies = {}
        for company in discovered:
            key = f"{company['board_type']}:{company['identifier']}"
            if key not in unique_companies:
                unique_companies[key] = company

        logger.info(f"Discovered {len(unique_companies)} unique companies")
        return list(unique_companies.values())

    def discover_companies_for_profile(
        self, user_profile: UserProfile, limit: int = 50
    ) -> list[Company]:
        """Discover companies matching user profile.

        Args:
            user_profile: User profile with skills and preferences
            limit: Maximum number of companies to discover

        Returns:
            List of Company database objects (not yet committed)
        """
        # Extract skills from profile
        skills_data = user_profile.skills or {}
        technical_skills = skills_data.get("technical", [])
        preferred_tech = skills_data.get("preferred", [])
        all_skills = list(set(technical_skills + preferred_tech))

        # Extract location preferences
        prefs = user_profile.preferences or {}
        locations = prefs.get("locations", ["Remote"])

        # Discover companies
        discovered = self.discover_tech_companies_hiring(
            keywords=all_skills, locations=locations, limit=limit
        )

        # Convert to Company objects
        companies = []
        for comp_data in discovered:
            # Check if company already exists
            existing = (
                self.db.query(Company)
                .filter(
                    Company.board_type == comp_data["board_type"],
                    Company.board_identifier == comp_data["identifier"],
                )
                .first()
            )

            if existing:
                logger.debug(
                    f"Company already exists: {comp_data['name']} ({comp_data['board_type']})"
                )
                continue

            # Create new company
            company = Company(
                name=comp_data["name"],
                careers_url=comp_data.get("url"),
                board_type=comp_data["board_type"],
                board_identifier=comp_data["identifier"],
                status="active",
            )
            companies.append(company)

        return companies

    def _build_search_queries(
        self, keywords: list[str], locations: list[str]
    ) -> list[str]:
        """Build search queries for finding companies.

        Args:
            keywords: Tech skills/keywords
            locations: Location preferences

        Returns:
            List of search query strings
        """
        queries = []

        # Join keywords for queries (use top 3 most important)
        top_keywords = keywords[:3] if len(keywords) > 3 else keywords
        keywords_str = " ".join(top_keywords)

        # Location string
        location_str = "remote" if "Remote" in locations else locations[0].lower()

        # Query templates targeting different job boards
        query_templates = [
            f"{keywords_str} {location_str} software engineer jobs site:greenhouse.io",
            f"{keywords_str} {location_str} developer jobs site:lever.co",
            f"{keywords_str} {location_str} engineer site:workable.com",
            f"{keywords_str} {location_str} jobs site:bamboohr.com/jobs",
            f"senior {keywords_str} engineer {location_str} site:jobs.ashbyhq.com",
        ]

        # Also search for jobs without site restriction (finds aggregators)
        query_templates.append(
            f'{keywords_str} {location_str} "software engineer" jobs 2024'
        )

        return query_templates

    def _search_brave(self, query: str, limit: int = 20) -> list[dict]:
        """Search using Brave Search API.

        Args:
            query: Search query string
            limit: Maximum number of results

        Returns:
            List of search result dictionaries
        """
        try:
            # Use the MCP Brave Search tool
            from anthropic import tool_use_block

            # This would be called via MCP in actual execution
            # For now, return placeholder structure
            logger.warning(
                "Brave Search API call requires MCP integration - returning empty results"
            )
            return []

        except Exception as e:
            logger.error(f"Brave Search error: {e}")
            return []

    def _extract_companies_from_results(self, results: list[dict]) -> list[dict]:
        """Extract company information from search results.

        Args:
            results: List of search result dictionaries with 'url', 'title', 'description'

        Returns:
            List of company dictionaries
        """
        companies = []

        for result in results:
            url = result.get("url", "")
            title = result.get("title", "")

            # Try to extract company info from URL
            company_info = self.extract_company_from_url(url)

            if company_info:
                # Enhance with title if available
                if not company_info.get("name") and title:
                    # Try to extract company name from title
                    # Common patterns: "Company Name - Job Title" or "Job Title at Company Name"
                    if " - " in title:
                        company_info["name"] = title.split(" - ")[0].strip()
                    elif " at " in title:
                        company_info["name"] = title.split(" at ")[-1].strip()

                if company_info.get("name"):
                    companies.append(company_info)

        return companies

    def extract_company_from_url(self, url: str) -> Optional[dict]:
        """Extract company name and board type from job board URL.

        Args:
            url: Job board URL

        Returns:
            Dictionary with name, board_type, identifier, url or None
        """
        if not url:
            return None

        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        path = parsed.path.lower()

        # Try each board pattern
        for board_type, patterns in self.BOARD_PATTERNS.items():
            for pattern in patterns:
                # Try matching domain
                match = re.search(pattern, domain)
                if match:
                    identifier = match.group(1) if match.lastindex else match.group(0)
                    return {
                        "name": self._format_company_name(identifier),
                        "board_type": board_type,
                        "identifier": identifier,
                        "url": url,
                    }

                # Try matching path
                match = re.search(pattern, path)
                if match:
                    identifier = match.group(1) if match.lastindex else match.group(0)
                    return {
                        "name": self._format_company_name(identifier),
                        "board_type": board_type,
                        "identifier": identifier,
                        "url": url,
                    }

        return None

    def _format_company_name(self, identifier: str) -> str:
        """Format company identifier into readable name.

        Args:
            identifier: Company identifier (slug)

        Returns:
            Formatted company name
        """
        # Remove common suffixes
        name = identifier.replace("-inc", "").replace("-llc", "")

        # Replace hyphens/underscores with spaces
        name = name.replace("-", " ").replace("_", " ")

        # Title case
        name = name.title()

        return name

    def add_discovered_companies(self, companies: list[Company]) -> int:
        """Add discovered companies to database.

        Args:
            companies: List of Company objects to add

        Returns:
            Number of companies added
        """
        if not companies:
            return 0

        added = 0
        for company in companies:
            try:
                self.db.add(company)
                self.db.flush()
                added += 1
                logger.info(
                    f"Added company: {company.name} ({company.board_type}/{company.board_identifier})"
                )
            except Exception as e:
                logger.error(f"Error adding company {company.name}: {e}")
                self.db.rollback()

        return added

    def detect_board_type(self, url: str) -> tuple[Optional[str], Optional[str]]:
        """Detect board type and identifier from URL.

        Args:
            url: Company careers URL

        Returns:
            Tuple of (board_type, identifier) or (None, None)
        """
        company_info = self.extract_company_from_url(url)
        if company_info:
            return company_info["board_type"], company_info["identifier"]
        return None, None
