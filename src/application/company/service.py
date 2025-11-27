"""Company service for business logic."""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.infrastructure.database.models import Company, JobPosting
from src.core.interfaces.base_service import BaseService

logger = logging.getLogger(__name__)


class CompanyService(BaseService):
    """Service for company-related operations."""

    def add_company(
        self,
        name: str,
        domain: Optional[str] = None,
        website: Optional[str] = None,
        scrape_frequency_days: int = 7,
    ) -> Company:
        """Add a new company to the database.

        Args:
            name: Company name
            domain: Company domain
            website: Company careers website
            scrape_frequency_days: How often to scrape (default: 7)

        Returns:
            Created Company instance
        """
        company = Company(
            name=name,
            domain=domain,
            website=website,
            scrape_frequency_days=scrape_frequency_days,
        )
        self.db.add(company)
        self.db.flush()
        self.db.refresh(company)
        return company

    def find_company(self, name: str) -> Optional[Company]:
        """Find a company by name.

        Args:
            name: Company name

        Returns:
            Company instance or None
        """
        return self.db.query(Company).filter(Company.name == name).first()

    def update_company(
        self,
        company: Company,
        website: Optional[str] = None,
    ) -> Company:
        """Update company information.

        Args:
            company: Company instance to update
            website: New website URL

        Returns:
            Updated Company instance
        """
        if website is not None:
            company.website = website

        company.updated_at = datetime.utcnow()
        self.db.flush()
        self.db.refresh(company)
        return company

    def add_or_update_company(
        self,
        name: str,
        domain: Optional[str] = None,
        website: Optional[str] = None,
    ) -> tuple[Company, bool]:
        """Add a new company or update existing one.

        Args:
            name: Company name
            domain: Company domain
            website: Company careers website

        Returns:
            Tuple of (Company instance, was_created boolean)
        """
        existing = self.find_company(name)

        if existing:
            # Update if we have new information
            updated = False
            if website and not existing.website:
                existing.website = website
                updated = True

            if updated:
                existing.updated_at = datetime.utcnow()
                self.db.flush()
                self.db.refresh(existing)

            return existing, False
        else:
            company = self.add_company(
                name=name,
                domain=domain,
                website=website,
            )
            return company, True

    def list_companies(
        self,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[Company]:
        """List companies.

        Args:
            limit: Maximum number of companies to return
            offset: Number of companies to skip

        Returns:
            List of Company instances
        """
        query = self.db.query(Company).order_by(Company.name)

        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)

        return query.all()

    def get_company_stats(self) -> dict:
        """Get statistics about companies.

        Returns:
            Dictionary with company statistics
        """
        total_companies = self.db.query(func.count(Company.id)).scalar()

        total_jobs = self.db.query(func.count(JobPosting.id)).scalar()

        active_jobs = (
            self.db.query(func.count(JobPosting.id))
            .filter(JobPosting.status == "active")
            .scalar()
        )

        companies_with_jobs = (
            self.db.query(func.count(func.distinct(JobPosting.company_id)))
            .filter(JobPosting.status == "active")
            .scalar()
        )

        companies_with_board_info = (
            self.db.query(func.count(Company.id))
            .filter(Company.board_type.isnot(None))
            .filter(Company.board_identifier.isnot(None))
            .scalar()
        )

        return {
            "total_companies": total_companies or 0,
            "total_jobs": total_jobs or 0,
            "active_jobs": active_jobs or 0,
            "companies_with_jobs": companies_with_jobs or 0,
            "companies_with_board_info": companies_with_board_info or 0,
        }

    def get_company_by_id(self, company_id: int) -> Optional[Company]:
        """Get company by ID.

        Args:
            company_id: Company ID

        Returns:
            Company instance or None
        """
        return self.db.query(Company).filter(Company.id == company_id).first()

    def get_scrapable_companies(self, limit: Optional[int] = None) -> list[Company]:
        """Get companies that have board configuration.

        Args:
            limit: Maximum number of companies to return

        Returns:
            List of Company instances with board configuration
        """
        query = (
            self.db.query(Company)
            .filter(Company.board_type.isnot(None))
            .filter(Company.board_identifier.isnot(None))
            .order_by(Company.name)
        )

        if limit:
            query = query.limit(limit)

        return query.all()

    def get_recently_scraped_companies(self, limit: int = 10) -> list[Company]:
        """Get recently scraped companies.

        Args:
            limit: Maximum number of companies to return

        Returns:
            List of recently scraped Company instances
        """
        return (
            self.db.query(Company)
            .filter(Company.last_scraped_at.isnot(None))
            .order_by(Company.last_scraped_at.desc())
            .limit(limit)
            .all()
        )

    def get_board_type_stats(self) -> dict:
        """Get statistics by board type.

        Returns:
            Dictionary mapping board type to count
        """
        results = (
            self.db.query(Company.board_type, func.count(Company.id))
            .filter(Company.board_type.isnot(None))
            .group_by(Company.board_type)
            .all()
        )

        return {board_type: count for board_type, count in results}
