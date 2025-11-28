"""Base scraper class and data structures."""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx

from src.config import settings

from .http_pool import get_http_pool


@dataclass
class CompanyData:
    """Company data extracted from job aggregators."""

    # Required fields
    name: str
    source: str  # Which aggregator it was found on

    # Optional fields
    domain: Optional[str] = None
    careers_url: Optional[str] = None

    # Metadata
    discovered_at: datetime = field(default_factory=datetime.utcnow)
    job_count: int = 0  # Number of jobs found for this company

    def extract_domain_from_url(self, url: str) -> Optional[str]:
        """Extract domain from a URL."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path
            # Remove www. prefix
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return None


@dataclass
class JobData:
    """Raw job data from scraper."""

    # Required fields
    title: str
    url: str
    company_name: str
    source: str

    # Optional fields
    description: Optional[str] = None
    requirements: Optional[str] = None
    nice_to_have: Optional[str] = None

    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None

    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    currency: Optional[str] = None

    location: Optional[str] = None
    remote_policy: Optional[str] = None

    tech_stack: list[str] = field(default_factory=list)
    apply_deadline: Optional[datetime] = None

    # Metadata
    scraped_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        """Convert to dictionary for database storage."""
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "description": self.description,
            "requirements": self.requirements,
            "nice_to_have": self.nice_to_have,
            "seniority_level": self.seniority_level,
            "employment_type": self.employment_type,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "currency": self.currency,
            "location": self.location,
            "remote_policy": self.remote_policy,
            "tech_stack": {"stack": self.tech_stack} if self.tech_stack else None,
            "apply_deadline": self.apply_deadline,
        }


class BaseScraper(ABC):
    """Base class for all job board scrapers.

    Uses a shared HTTP client pool for connection reuse and better performance.
    """

    def __init__(self, timeout: float = 15.0, use_shared_client: bool = True):
        """Initialize base scraper.

        Args:
            timeout: Request timeout in seconds (default: 15.0)
            use_shared_client: Use shared HTTP pool (default: True for better performance)
        """
        if use_shared_client:
            # Use shared client from pool (connection reuse, better performance)
            self.client = get_http_pool().client
            self._owns_client = False
        else:
            # Create dedicated client (for special cases)
            self.client = httpx.Client(
                headers={
                    "User-Agent": settings.user_agent,
                },
                timeout=timeout,
                follow_redirects=True,
            )
            self._owns_client = True

        self.delay = settings.scrape_delay_seconds
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Only close if we own the client (not using shared pool)
        if self._owns_client:
            self.client.close()

    @abstractmethod
    def scrape_company(self, company_name: str, company_domain: str) -> list[JobData]:
        """Scrape jobs for a specific company.

        Args:
            company_name: Name of the company
            company_domain: Company domain (e.g., 'rohde-schwarz.com')

        Returns:
            List of JobData objects
        """
        pass

    @abstractmethod
    def search_jobs(self, query: str, location: Optional[str] = None) -> list[JobData]:
        """Search for jobs matching a query.

        Args:
            query: Search query (e.g., 'frontend developer')
            location: Optional location filter

        Returns:
            List of JobData objects
        """
        pass

    def _detect_remote_policy(self, title: str, location: Optional[str], content: str) -> str:
        """Detect remote work policy from job data.

        Args:
            title: Job title
            location: Job location
            content: Job description

        Returns:
            Remote policy string: 'remote', 'hybrid', 'onsite', or 'unknown'
        """
        text = f"{title} {location or ''} {content}".lower()

        if any(
            keyword in text
            for keyword in ["fully remote", "100% remote", "remote-first", "remote only"]
        ):
            return "remote"
        elif any(keyword in text for keyword in ["hybrid", "flexible"]):
            return "hybrid"
        elif any(
            keyword in text for keyword in ["remote", "work from home", "wfh", "work from anywhere"]
        ):
            return "remote"
        elif any(keyword in text for keyword in ["on-site", "onsite", "in-office", "in office"]):
            return "onsite"

        return "unknown"

    def extract_companies(self) -> list[CompanyData]:
        """Extract unique companies from job listings.

        This method is optional and only implemented by aggregator scrapers.
        It extracts company information from job board listings for discovery.

        Returns:
            List of CompanyData objects
        """
        return []

    def _rate_limit(self) -> None:
        """Apply rate limiting between requests."""
        time.sleep(self.delay)

    def close(self) -> None:
        """Close the HTTP client (only if we own it)."""
        if self._owns_client:
            self.client.close()
