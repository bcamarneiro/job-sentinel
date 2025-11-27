"""Database models and session management."""

from .models import (
    Base,
    Company,
    CompanyIntelligence,
    JobPosting,
    JobQualityMetrics,
    MatchingInsights,
    MatchScore,
    ScrapeHistory,
    ScrapingAttempt,
    UserInteraction,
    UserProfile,
)
from .session import get_db, get_session

__all__ = [
    # Models
    "Base",
    "Company",
    "CompanyIntelligence",
    "JobPosting",
    "JobQualityMetrics",
    "MatchingInsights",
    "MatchScore",
    "ScrapeHistory",
    "ScrapingAttempt",
    "UserInteraction",
    "UserProfile",
    # Session management
    "get_db",
    "get_session",
]
