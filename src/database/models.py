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

    # Board configuration for scraping
    board_type: Mapped[Optional[str]] = mapped_column(String(50))  # greenhouse, lever, workable, etc.
    board_identifier: Mapped[Optional[str]] = mapped_column(String(255))  # company slug or identifier

    # Scraping metadata
    last_scraped_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_successful_scrape: Mapped[Optional[datetime]] = mapped_column(DateTime)  # Last successful scrape (for skip logic)
    consecutive_success_count: Mapped[int] = mapped_column(Integer, default=0)  # Track consecutive successes for adaptive frequency
    scrape_frequency_days: Mapped[int] = mapped_column(Integer, default=7)
    avg_match_score: Mapped[Optional[float]] = mapped_column(Float)
    total_jobs_posted: Mapped[int] = mapped_column(Integer, default=0)
    scrape_success_rate: Mapped[Optional[float]] = mapped_column(Float)
    scrape_fail_count: Mapped[int] = mapped_column(Integer, default=0)

    # Error tracking
    last_error: Mapped[Optional[str]] = mapped_column(Text)  # Last error message
    last_error_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # When last error occurred
    error_type: Mapped[Optional[str]] = mapped_column(String(50))  # http_404, timeout, invalid_url, not_job_board, etc.
    needs_url_fix: Mapped[bool] = mapped_column(Boolean, default=False)  # Flag for URLs that need healing

    # Status tracking
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, inactive, error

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

    # Change detection for Phase 2 (hash-based updates)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64))  # SHA-256 hash of job content
    last_content_changed: Mapped[Optional[datetime]] = mapped_column(DateTime)  # When content actually changed
    needs_rematch: Mapped[bool] = mapped_column(Boolean, default=True)  # Flag for Phase 3 matching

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
    reasons: Mapped[Optional[dict]] = mapped_column(JSON)  # Structured match reasons
    missing_skills: Mapped[Optional[dict]] = mapped_column(JSON)  # Skills user doesn't have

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


class ScrapingAttempt(Base):
    """Detailed logging of scraping attempts for observability."""

    __tablename__ = "scraping_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"), nullable=False, index=True
    )

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float)

    # ATS detection and scraper selection
    detected_ats: Mapped[Optional[str]] = mapped_column(String(50))  # greenhouse, lever, etc.
    scraper_used: Mapped[str] = mapped_column(String(50), nullable=False)  # Which scraper was selected
    detection_method: Mapped[Optional[str]] = mapped_column(String(50))  # url_pattern, llm, manual
    detection_confidence: Mapped[Optional[float]] = mapped_column(Float)  # 0-1

    # URL and search
    target_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    used_brave_search: Mapped[bool] = mapped_column(Boolean, default=False)
    brave_search_query: Mapped[Optional[str]] = mapped_column(String(500))
    brave_search_found_url: Mapped[Optional[str]] = mapped_column(String(1000))
    brave_search_successful: Mapped[Optional[bool]] = mapped_column(Boolean)

    # Results
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    jobs_found: Mapped[int] = mapped_column(Integer, default=0)
    jobs_created: Mapped[int] = mapped_column(Integer, default=0)  # New jobs added to DB
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0)  # Existing jobs updated

    # Error handling
    error_type: Mapped[Optional[str]] = mapped_column(String(50), index=True)  # http_404, unknown_ats, parsing_error, timeout
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    http_status_code: Mapped[Optional[int]] = mapped_column(Integer)

    # Unknown ATS tracking
    is_unknown_ats: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    unknown_ats_indicators: Mapped[Optional[dict]] = mapped_column(JSON)  # Clues about the ATS

    # Performance metrics
    page_load_time_seconds: Mapped[Optional[float]] = mapped_column(Float)
    parsing_time_seconds: Mapped[Optional[float]] = mapped_column(Float)

    # Additional context
    context_data: Mapped[Optional[dict]] = mapped_column(JSON)  # Additional context/metadata

    # Relationships
    company: Mapped["Company"] = relationship("Company")


class JobQualityMetrics(Base):
    """Track quality and completeness of scraped job data."""

    __tablename__ = "job_quality_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id"), nullable=False, unique=True, index=True
    )
    scraping_attempt_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("scraping_attempts.id"), index=True
    )

    # Overall quality score (0-100)
    overall_quality_score: Mapped[float] = mapped_column(Float, nullable=False)

    # Field completeness (0-1 for each)
    has_description: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_requirements: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_nice_to_have: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_salary: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_location: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_remote_policy: Mapped[bool] = mapped_column(Boolean, nullable=False)
    has_tech_stack: Mapped[bool] = mapped_column(Boolean, nullable=False)

    # Content quality scores (0-100)
    description_quality: Mapped[Optional[float]] = mapped_column(Float)
    requirements_quality: Mapped[Optional[float]] = mapped_column(Float)

    # Tech stack extraction
    tech_stack_count: Mapped[int] = mapped_column(Integer, default=0)
    primary_tech_stack: Mapped[Optional[dict]] = mapped_column(JSON)  # Top technologies identified
    tech_stack_confidence: Mapped[Optional[float]] = mapped_column(Float)  # 0-1

    # Requirements analysis
    requirements_count: Mapped[int] = mapped_column(Integer, default=0)
    hard_requirements: Mapped[Optional[dict]] = mapped_column(JSON)  # Truly required skills
    soft_requirements: Mapped[Optional[dict]] = mapped_column(JSON)  # Nice-to-have/flexible
    requirement_flexibility_score: Mapped[Optional[float]] = mapped_column(Float)  # 0-100

    # Remote work analysis
    remote_eligible: Mapped[Optional[bool]] = mapped_column(Boolean)
    accepts_international: Mapped[Optional[bool]] = mapped_column(Boolean)  # Inferred from text
    location_restrictions: Mapped[Optional[dict]] = mapped_column(JSON)
    remote_confidence: Mapped[Optional[float]] = mapped_column(Float)  # 0-1

    # LLM analysis metadata
    llm_parser_used: Mapped[Optional[str]] = mapped_column(String(50))
    llm_confidence_score: Mapped[Optional[float]] = mapped_column(Float)  # 0-1
    parsing_errors: Mapped[Optional[dict]] = mapped_column(JSON)

    # Timestamps
    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    job: Mapped["JobPosting"] = relationship("JobPosting")
    scraping_attempt: Mapped[Optional["ScrapingAttempt"]] = relationship("ScrapingAttempt")


class MatchingInsights(Base):
    """Detailed insights and reasoning for job matches."""

    __tablename__ = "matching_insights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_score_id: Mapped[int] = mapped_column(
        ForeignKey("match_scores.id"), nullable=False, unique=True, index=True
    )
    job_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id"), nullable=False, index=True
    )
    user_profile_version: Mapped[int] = mapped_column(Integer, nullable=False)  # Track profile changes

    # Job information completeness
    job_info_complete: Mapped[bool] = mapped_column(Boolean, nullable=False)
    missing_job_fields: Mapped[Optional[dict]] = mapped_column(JSON)  # Fields that would improve matching
    job_quality_score: Mapped[Optional[float]] = mapped_column(Float)  # Reference to overall job quality

    # Primary tech stack match
    primary_tech_stack: Mapped[Optional[dict]] = mapped_column(JSON)
    tech_stack_match_score: Mapped[float] = mapped_column(Float, nullable=False)
    matched_technologies: Mapped[Optional[dict]] = mapped_column(JSON)
    missing_technologies: Mapped[Optional[dict]] = mapped_column(JSON)

    # Skills gap analysis
    matched_skills: Mapped[dict] = mapped_column(JSON, nullable=False)  # Skills user has
    missing_skills: Mapped[dict] = mapped_column(JSON, nullable=False)  # Skills user lacks
    transferable_skills: Mapped[Optional[dict]] = mapped_column(JSON)  # Skills that could transfer
    skill_gap_severity: Mapped[Optional[float]] = mapped_column(Float)  # 0-100, lower is better

    # Requirement flexibility analysis
    hard_requirements_met: Mapped[int] = mapped_column(Integer, default=0)
    hard_requirements_total: Mapped[int] = mapped_column(Integer, default=0)
    soft_requirements_met: Mapped[int] = mapped_column(Integer, default=0)
    soft_requirements_total: Mapped[int] = mapped_column(Integer, default=0)
    flexibility_advantage: Mapped[Optional[float]] = mapped_column(Float)  # Score boost from flexibility

    # Match quality indicators
    is_strong_match: Mapped[bool] = mapped_column(Boolean, default=False)
    is_dealbreaker: Mapped[bool] = mapped_column(Boolean, default=False)
    dealbreaker_reasons: Mapped[Optional[dict]] = mapped_column(JSON)

    # Improvement suggestions
    skills_to_learn: Mapped[Optional[dict]] = mapped_column(JSON)  # Prioritized list
    profile_improvements: Mapped[Optional[dict]] = mapped_column(JSON)  # How to improve profile
    estimated_score_with_improvements: Mapped[Optional[float]] = mapped_column(Float)

    # Recommendation
    recommendation: Mapped[str] = mapped_column(String(20), nullable=False)  # apply, consider, skip
    recommendation_reasoning: Mapped[Optional[str]] = mapped_column(Text)

    # LLM metadata
    llm_matcher_used: Mapped[Optional[str]] = mapped_column(String(50))
    llm_confidence: Mapped[Optional[float]] = mapped_column(Float)  # 0-1
    matching_duration_seconds: Mapped[Optional[float]] = mapped_column(Float)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    # Relationships
    match_score: Mapped["MatchScore"] = relationship("MatchScore")
    job: Mapped["JobPosting"] = relationship("JobPosting")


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
