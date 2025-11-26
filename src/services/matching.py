"""Matching service for LLM-powered job matching logic."""

import asyncio
import logging
from typing import Optional

from sqlalchemy import func

from src.config import settings
from src.database.models import JobPosting, MatchScore, UserProfile
from src.matchers import MatcherService
from src.services.base import BaseService

logger = logging.getLogger(__name__)


class MatchingService(BaseService):
    """Service for LLM-powered job matching operations."""

    def __init__(self, db):
        """Initialize matching service.

        Args:
            db: Database session
        """
        super().__init__(db)
        self.matcher_service = MatcherService()

    def match_job(
        self,
        job: JobPosting,
        user_profile: Optional[UserProfile] = None,
    ) -> Optional[MatchScore]:
        """Match a single job against user profile using LLM.

        Args:
            job: Job to match
            user_profile: User profile (uses default if None)

        Returns:
            MatchScore instance or None if score below threshold
        """
        # Get user profile if not provided
        if user_profile is None:
            user_profile = self.db.query(UserProfile).first()
            if not user_profile:
                logger.warning("No user profile found, cannot match jobs")
                return None

        # Use async LLM matching
        match_result = asyncio.run(self.matcher_service.match_job_async(job))

        # Use profile's min_match_score from preferences dict, fallback to settings
        min_score = user_profile.preferences.get("min_match_score", settings.min_match_score)
        if match_result.score < min_score:
            return None

        # Check if match already exists
        existing = (
            self.db.query(MatchScore)
            .filter(MatchScore.job_id == job.id)
            .first()
        )

        if existing:
            # Update if score changed
            if existing.score != match_result.score:
                existing.score = match_result.score
                existing.reasons = match_result.reasons
                existing.missing_skills = match_result.missing_skills
                self.db.flush()
            return existing

        # Create new match score
        match_score = MatchScore(
            job_id=job.id,
            score=match_result.score,
            reasons=match_result.reasons,
            missing_skills=match_result.missing_skills,
        )
        self.db.add(match_score)
        self.db.flush()
        self.db.refresh(match_score)

        return match_score

    def match_batch(
        self,
        jobs: list[JobPosting],
        user_profile: Optional[UserProfile] = None,
        min_score: Optional[float] = None,
    ) -> list[MatchScore]:
        """Match multiple jobs against user profile.

        Args:
            jobs: List of jobs to match
            user_profile: User profile (uses default if None)
            min_score: Minimum score threshold (uses config default if None)

        Returns:
            List of MatchScore instances for jobs above threshold
        """
        if min_score is None:
            min_score = settings.min_match_score

        matched_scores = []

        for job in jobs:
            match_score = self.match_job(job, user_profile)
            if match_score and match_score.score >= min_score:
                matched_scores.append(match_score)

        return matched_scores

    def match_unmatched_jobs(
        self,
        limit: int = 100,
        user_profile: Optional[UserProfile] = None,
    ) -> int:
        """Match all unmatched active jobs using LLM.

        Args:
            limit: Maximum number of jobs to match
            user_profile: User profile (uses default if None)

        Returns:
            Number of jobs matched above threshold
        """
        # Get unmatched jobs
        unmatched_jobs = (
            self.db.query(JobPosting)
            .outerjoin(MatchScore)
            .filter(JobPosting.status == "active")
            .filter(MatchScore.id == None)
            .limit(limit)
            .all()
        )

        matched_scores = self.match_batch(unmatched_jobs, user_profile)
        return len(matched_scores)

    def get_match_stats(self) -> dict:
        """Get statistics about matches.

        Returns:
            Dictionary with match statistics
        """
        total_matches = self.db.query(func.count(MatchScore.id)).scalar()

        high_matches = (
            self.db.query(func.count(MatchScore.id))
            .filter(MatchScore.score >= settings.high_priority_threshold)
            .scalar()
        )

        avg_score = self.db.query(func.avg(MatchScore.score)).scalar()

        return {
            "total_matches": total_matches or 0,
            "high_priority_matches": high_matches or 0,
            "average_score": round(avg_score, 2) if avg_score else 0,
        }
