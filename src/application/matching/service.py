"""Matching service for LLM-powered job matching logic."""

import asyncio
import logging
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.config import settings
from src.infrastructure.database.models import JobPosting, MatchScore, UserProfile
from src.infrastructure.llm.matchers import MatcherService
from src.core.interfaces.base_service import BaseService

logger = logging.getLogger(__name__)


class MatchingService(BaseService):
    """Service for LLM-powered job matching operations."""

    def __init__(self, db: Session):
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

        # Use LLM matching (sync version)
        match_result = self.matcher_service.match_job(job)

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
        progress_callback: Optional[callable] = None,
        batch_size: int = 5,
    ) -> int:
        """Match all unmatched active jobs using LLM with parallel batch processing.

        Args:
            limit: Maximum number of jobs to match
            user_profile: User profile (uses default if None)
            progress_callback: Optional callback(current, total, job_title, matched, score) for progress updates
            batch_size: Number of jobs to match in parallel (default: 5)

        Returns:
            Number of jobs matched above threshold
        """
        logger.info(f"🎯 Starting match_unmatched_jobs with limit={limit}, batch_size={batch_size}")

        # Get unmatched jobs
        unmatched_jobs = (
            self.db.query(JobPosting)
            .outerjoin(MatchScore)
            .filter(JobPosting.status == "active")
            .filter(MatchScore.id == None)
            .limit(limit)
            .all()
        )

        total_jobs = len(unmatched_jobs)
        logger.info(f"📊 Found {total_jobs} unmatched jobs to process")
        matched_count = 0

        # Get user profile if not provided
        if user_profile is None:
            user_profile = self.db.query(UserProfile).first()
            if not user_profile:
                logger.warning("No user profile found, cannot match jobs")
                return 0

        # Process jobs in batches for parallel LLM calls
        for batch_start in range(0, total_jobs, batch_size):
            batch_end = min(batch_start + batch_size, total_jobs)
            batch_jobs = unmatched_jobs[batch_start:batch_end]

            logger.info(f"🔄 Processing batch {batch_start}-{batch_end} ({len(batch_jobs)} jobs)")

            # Match batch in parallel
            try:
                batch_results = asyncio.run(self._match_batch_async(batch_jobs))
                logger.info(f"✅ Batch complete, got {len(batch_results)} results")
            except Exception as e:
                logger.error(f"❌ Error in batch processing: {e}", exc_info=True)
                raise

            # Process results and update progress
            for idx, (job, match_result) in enumerate(zip(batch_jobs, batch_results)):
                overall_idx = batch_start + idx

                # Handle errors from async batch
                if isinstance(match_result, Exception):
                    logger.error(f"Error matching job {job.id}: {match_result}")
                    if progress_callback:
                        progress_callback(
                            current=overall_idx + 1,
                            total=total_jobs,
                            job_title=job.title,
                            matched=False,
                            score=0
                        )
                    continue

                # Use profile's min_match_score, fallback to settings
                min_score = user_profile.preferences.get("min_match_score", settings.min_match_score)

                if match_result.score < min_score:
                    is_matched = False
                    match_score = None
                else:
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
                        match_score = existing
                    else:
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

                    is_matched = True
                    matched_count += 1

                # Call progress callback if provided
                if progress_callback:
                    try:
                        progress_callback(
                            current=overall_idx + 1,
                            total=total_jobs,
                            job_title=job.title,
                            matched=is_matched,
                            score=match_score.score if match_score else 0
                        )
                    except Exception as e:
                        logger.error(f"❌ Error in progress_callback: {e}", exc_info=True)

        logger.info(f"🎉 Matching complete! Matched {matched_count}/{total_jobs} jobs")
        return matched_count

    async def _match_batch_async(self, jobs: list[JobPosting]):
        """Match a batch of jobs in parallel using async LLM calls.

        Args:
            jobs: List of jobs to match

        Returns:
            List of match results (or exceptions) in same order as jobs
        """
        tasks = [self.matcher_service.match_job_async(job) for job in jobs]
        # return_exceptions=True prevents one failure from breaking the batch
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return results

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
