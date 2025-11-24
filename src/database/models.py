"""SQLAlchemy database models for Job Intelligence System."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all database models."""

    pass


class Company(Base):
    """Company information and tracking metadata."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    domain: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    website: Mapped[Optional[str]] = mapped_column(String(500))

    # Company details
    industry: Mapped[Optional[str]] = mapped_column(String(100))
    size: Mapped[Optional[str]] = mapped_column(String(50))
    funding_stage: Mapped[Optional[str]] = mapped_column(String(50))
    headquarters_location: Mapped[Optional[str]] = mapped_column(String(200))

    # Scraping metadata
    last_scraped_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    scrape_frequency_days: Mapped[int] = mapped_column(Integer, default=7)
    avg_match_score: Mapped[Optional[float]] = mapped_column(Float)
    total_jobs_posted: Mapped[int] = mapped_column(Integer, default=0)
    scrape_success_rate: Mapped[Optional[float]] = mapped_column(Float)
    scrape_fail_count: Mapped[int] = mapped_column(Integer, default=0)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    job_postings: Mapped[list["JobPosting"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    scrape_history: Mapped[list["ScrapeHistory"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    intelligence: Mapped[Optional["CompanyIntelligence"]] = relationship(
        back_populates="company", uselist=False, cascade="all, delete-orphan"
    )


class JobPosting(Base):
    """Job posting information."""

    __tablename__ = "job_postings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"), nullable=False, index=True
    )

    # Basic info
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(1000), nullable=False, unique=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)

    # Job details
    description: Mapped[Optional[str]] = mapped_column(Text)
    requirements: Mapped[Optional[str]] = mapped_column(Text)
    nice_to_have: Mapped[Optional[str]] = mapped_column(Text)

    seniority_level: Mapped[Optional[str]] = mapped_column(String(50))
    employment_type: Mapped[Optional[str]] = mapped_column(String(50))

    # Compensation
    salary_min: Mapped[Optional[float]] = mapped_column(Float)
    salary_max: Mapped[Optional[float]] = mapped_column(Float)
    currency: Mapped[Optional[str]] = mapped_column(String(10))

    # Location
    location: Mapped[Optional[str]] = mapped_column(String(200))
    remote_policy: Mapped[Optional[str]] = mapped_column(String(50))

    # Tech stack (stored as JSON array)
    tech_stack: Mapped[Optional[dict]] = mapped_column(JSON)

    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", index=True
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    apply_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    company: Mapped["Company"] = relationship(back_populates="job_postings")
    match_scores: Mapped[list["MatchScore"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    interactions: Mapped[list["UserInteraction"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class MatchScore(Base):
    """Match score and reasoning for a job posting."""

    __tablename__ = "match_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id"), nullable=False, index=True
    )

    # Overall score and reasoning
    score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    reasoning: Mapped[Optional[str]] = mapped_column(Text)

    # Component scores
    skills_match: Mapped[Optional[float]] = mapped_column(Float)
    role_match: Mapped[Optional[float]] = mapped_column(Float)
    location_match: Mapped[Optional[float]] = mapped_column(Float)
    culture_match: Mapped[Optional[float]] = mapped_column(Float)
    growth_match: Mapped[Optional[float]] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    job: Mapped["JobPosting"] = relationship(back_populates="match_scores")


class ScrapeHistory(Base):
    """History of scraping attempts."""

    __tablename__ = "scrape_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    company_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("companies.id"), index=True
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )
    jobs_found: Mapped[int] = mapped_column(Integer, default=0)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float)

    # Relationships
    company: Mapped[Optional["Company"]] = relationship(back_populates="scrape_history")


class UserInteraction(Base):
    """Track user interactions with job postings."""

    __tablename__ = "user_interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id"), nullable=False, index=True
    )

    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )

    # Relationships
    job: Mapped["JobPosting"] = relationship(back_populates="interactions")


class CompanyIntelligence(Base):
    """Additional intelligence about a company."""

    __tablename__ = "company_intelligence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"), nullable=False, unique=True, index=True
    )

    # Tech and culture
    tech_stack: Mapped[Optional[dict]] = mapped_column(JSON)
    engineering_culture_notes: Mapped[Optional[str]] = mapped_column(Text)

    # Reviews and ratings
    glassdoor_rating: Mapped[Optional[float]] = mapped_column(Float)
    glassdoor_url: Mapped[Optional[str]] = mapped_column(String(500))

    # Size and funding
    linkedin_employee_count: Mapped[Optional[int]] = mapped_column(Integer)
    funding_amount: Mapped[Optional[float]] = mapped_column(Float)
    last_funding_date: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # Content
    engineering_blog_url: Mapped[Optional[str]] = mapped_column(String(500))
    blog_last_updated: Mapped[Optional[datetime]] = mapped_column(DateTime)

    last_updated: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    company: Mapped["Company"] = relationship(back_populates="intelligence")


class UserProfile(Base):
    """User profile and preferences."""

    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Skills and experience
    skills: Mapped[dict] = mapped_column(JSON, nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False)
    desired_roles: Mapped[dict] = mapped_column(JSON, nullable=False)

    # Preferences
    preferences: Mapped[dict] = mapped_column(JSON, nullable=False)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
