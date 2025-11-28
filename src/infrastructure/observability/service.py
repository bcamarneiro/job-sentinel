"""Service for generating observability metrics for jobs and matches."""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from src.config import settings
from src.infrastructure.database.models import (
    JobPosting,
    JobQualityMetrics,
    MatchingInsights,
    MatchScore,
)

logger = logging.getLogger(__name__)


class ObservabilityService:
    """Generate quality metrics and insights for jobs and matches."""

    def __init__(self, db: Session):
        """Initialize observability service.

        Args:
            db: Database session
        """
        self.db = db

    def generate_job_quality_metrics(
        self, job: JobPosting, scraping_attempt_id: Optional[int] = None
    ) -> JobQualityMetrics:
        """Generate quality metrics for a scraped job.

        Args:
            job: Job posting to analyze
            scraping_attempt_id: Optional scraping attempt ID

        Returns:
            JobQualityMetrics instance
        """
        # Check field completeness
        has_description = bool(job.description and len(job.description.strip()) > 0)
        has_requirements = bool(job.requirements and len(job.requirements.strip()) > 0)
        has_nice_to_have = bool(job.nice_to_have and len(job.nice_to_have.strip()) > 0)
        has_salary = bool(job.salary_range)
        has_location = bool(job.location and len(job.location.strip()) > 0)
        has_remote_policy = bool(job.remote_policy and len(job.remote_policy.strip()) > 0)
        has_tech_stack = bool(job.tech_stack and len(job.tech_stack) > 0)

        # Calculate overall quality score (0-100)
        completeness_fields = [
            has_description,
            has_requirements,
            has_location,
            has_remote_policy,
        ]
        completeness_score = sum(completeness_fields) / len(completeness_fields) * 100

        # Bonus points for optional fields
        bonus_score = 0
        if has_nice_to_have:
            bonus_score += 5
        if has_salary:
            bonus_score += 5
        if has_tech_stack:
            bonus_score += 10

        overall_quality_score = min(100, completeness_score + bonus_score)

        # Content quality (based on length)
        description_quality = None
        if has_description:
            desc_len = len(job.description.strip())
            if desc_len > 1000:
                description_quality = 100.0
            elif desc_len > 500:
                description_quality = 80.0
            elif desc_len > 200:
                description_quality = 60.0
            else:
                description_quality = 40.0

        requirements_quality = None
        if has_requirements:
            req_len = len(job.requirements.strip())
            if req_len > 500:
                requirements_quality = 100.0
            elif req_len > 200:
                requirements_quality = 80.0
            elif req_len > 100:
                requirements_quality = 60.0
            else:
                requirements_quality = 40.0

        # Extract primary tech stack (simple extraction from tech_stack list)
        primary_tech_stack = None
        tech_stack_count = 0
        tech_stack_confidence = None
        if job.tech_stack:
            tech_stack_count = len(job.tech_stack)
            primary_tech_stack = {"technologies": job.tech_stack[:5]}  # Top 5
            tech_stack_confidence = 0.8  # Medium confidence for now

        # Remote work analysis
        remote_eligible = None
        accepts_international = None
        remote_confidence = None
        if has_remote_policy:
            remote_policy_lower = job.remote_policy.lower()
            remote_eligible = any(
                keyword in remote_policy_lower for keyword in ["remote", "distributed", "anywhere"]
            )
            accepts_international = (
                "international" in remote_policy_lower or "worldwide" in remote_policy_lower
            )
            remote_confidence = 0.7

        # Create or update metrics
        existing = (
            self.db.query(JobQualityMetrics).filter(JobQualityMetrics.job_id == job.id).first()
        )

        if existing:
            # Update existing
            existing.scraping_attempt_id = scraping_attempt_id
            existing.overall_quality_score = overall_quality_score
            existing.has_description = has_description
            existing.has_requirements = has_requirements
            existing.has_nice_to_have = has_nice_to_have
            existing.has_salary = has_salary
            existing.has_location = has_location
            existing.has_remote_policy = has_remote_policy
            existing.has_tech_stack = has_tech_stack
            existing.description_quality = description_quality
            existing.requirements_quality = requirements_quality
            existing.tech_stack_count = tech_stack_count
            existing.primary_tech_stack = primary_tech_stack
            existing.tech_stack_confidence = tech_stack_confidence
            existing.remote_eligible = remote_eligible
            existing.accepts_international = accepts_international
            existing.remote_confidence = remote_confidence
            return existing
        else:
            # Create new
            metrics = JobQualityMetrics(
                job_id=job.id,
                scraping_attempt_id=scraping_attempt_id,
                overall_quality_score=overall_quality_score,
                has_description=has_description,
                has_requirements=has_requirements,
                has_nice_to_have=has_nice_to_have,
                has_salary=has_salary,
                has_location=has_location,
                has_remote_policy=has_remote_policy,
                has_tech_stack=has_tech_stack,
                description_quality=description_quality,
                requirements_quality=requirements_quality,
                tech_stack_count=tech_stack_count,
                primary_tech_stack=primary_tech_stack,
                tech_stack_confidence=tech_stack_confidence,
                remote_eligible=remote_eligible,
                accepts_international=accepts_international,
                remote_confidence=remote_confidence,
            )
            self.db.add(metrics)
            return metrics

    def generate_matching_insights(
        self, match_score: MatchScore, job: JobPosting
    ) -> MatchingInsights:
        """Generate detailed insights for a job match.

        Args:
            match_score: The match score record
            job: The job posting

        Returns:
            MatchingInsights instance
        """
        # Get job quality metrics if available
        job_metrics = (
            self.db.query(JobQualityMetrics).filter(JobQualityMetrics.job_id == job.id).first()
        )

        # Job completeness
        job_info_complete = True
        missing_job_fields = {}
        job_quality_score = None

        if job_metrics:
            job_quality_score = job_metrics.overall_quality_score
            if not job_metrics.has_description:
                missing_job_fields["description"] = True
                job_info_complete = False
            if not job_metrics.has_requirements:
                missing_job_fields["requirements"] = True
                job_info_complete = False
            if not job_metrics.has_remote_policy:
                missing_job_fields["remote_policy"] = True

        # Tech stack analysis
        primary_tech_stack = None
        tech_stack_match_score = 0.0
        matched_technologies = {}
        missing_technologies = {}

        if job.tech_stack and len(job.tech_stack) > 0:
            primary_tech_stack = {"technologies": job.tech_stack[:5]}
            # For now, assume 70% match (will be improved with user profile comparison)
            tech_stack_match_score = 70.0
            matched_technologies = {"matched": job.tech_stack[:3]}
            if len(job.tech_stack) > 3:
                missing_technologies = {"missing": job.tech_stack[3:]}

        # Skills analysis from match_score
        matched_skills = {}
        missing_skills = {}
        if match_score.reasons:
            # Parse reasons for skills
            matched_skills = {"skills": match_score.reasons[:3]}  # Top 3 reasons
        if match_score.missing_skills:
            missing_skills = {"skills": match_score.missing_skills}

        # Determine match quality (using configured thresholds)
        is_strong_match = match_score.score >= settings.high_priority_threshold
        is_dealbreaker = match_score.score < 50
        dealbreaker_reasons = None
        if is_dealbreaker:
            dealbreaker_reasons = {"reasons": ["Score below threshold"]}

        # Recommendation (using configured thresholds)
        if match_score.score >= settings.high_priority_threshold:
            recommendation = "apply"
            recommendation_reasoning = "Strong match with high compatibility"
        elif match_score.score >= settings.min_match_score:
            recommendation = "consider"
            recommendation_reasoning = "Good match with some gaps"
        else:
            recommendation = "skip"
            recommendation_reasoning = "Low match score or significant gaps"

        # Improvement suggestions
        skills_to_learn = None
        profile_improvements = None
        estimated_score_with_improvements = None
        if missing_skills and match_score.score < 90:
            skills_to_learn = missing_skills
            estimated_score_with_improvements = min(100.0, match_score.score + 10)
            profile_improvements = {
                "suggestions": ["Develop missing skills", "Highlight transferable experience"]
            }

        # Create or update insights
        existing = (
            self.db.query(MatchingInsights)
            .filter(MatchingInsights.match_score_id == match_score.id)
            .first()
        )

        if existing:
            # Update existing
            existing.job_info_complete = job_info_complete
            existing.missing_job_fields = missing_job_fields or None
            existing.job_quality_score = job_quality_score
            existing.primary_tech_stack = primary_tech_stack
            existing.tech_stack_match_score = tech_stack_match_score
            existing.matched_technologies = matched_technologies or None
            existing.missing_technologies = missing_technologies or None
            existing.matched_skills = matched_skills
            existing.missing_skills = missing_skills
            existing.is_strong_match = is_strong_match
            existing.is_dealbreaker = is_dealbreaker
            existing.dealbreaker_reasons = dealbreaker_reasons
            existing.recommendation = recommendation
            existing.recommendation_reasoning = recommendation_reasoning
            existing.skills_to_learn = skills_to_learn
            existing.profile_improvements = profile_improvements
            existing.estimated_score_with_improvements = estimated_score_with_improvements
            return existing
        else:
            # Create new
            insights = MatchingInsights(
                match_score_id=match_score.id,
                job_id=job.id,
                user_profile_version=1,  # TODO: Get from user profile
                job_info_complete=job_info_complete,
                missing_job_fields=missing_job_fields or None,
                job_quality_score=job_quality_score,
                primary_tech_stack=primary_tech_stack,
                tech_stack_match_score=tech_stack_match_score,
                matched_technologies=matched_technologies or None,
                missing_technologies=missing_technologies or None,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                is_strong_match=is_strong_match,
                is_dealbreaker=is_dealbreaker,
                dealbreaker_reasons=dealbreaker_reasons,
                recommendation=recommendation,
                recommendation_reasoning=recommendation_reasoning,
                skills_to_learn=skills_to_learn,
                profile_improvements=profile_improvements,
                estimated_score_with_improvements=estimated_score_with_improvements,
            )
            self.db.add(insights)
            return insights

    def batch_generate_job_metrics(self, limit: Optional[int] = None) -> int:
        """Generate quality metrics for all jobs missing them.

        Args:
            limit: Maximum number of jobs to process

        Returns:
            Number of metrics generated
        """
        # Get jobs without quality metrics
        query = (
            self.db.query(JobPosting)
            .outerjoin(JobQualityMetrics)
            .filter(JobPosting.status == "active")
            .filter(JobQualityMetrics.id.is_(None))
        )

        if limit:
            query = query.limit(limit)

        jobs = query.all()
        count = 0

        for job in jobs:
            try:
                self.generate_job_quality_metrics(job)
                count += 1
            except Exception as e:
                logger.error(f"Error generating metrics for job {job.id}: {e}")

        self.db.commit()
        logger.info(f"Generated quality metrics for {count} jobs")
        return count

    def batch_generate_match_insights(self, limit: Optional[int] = None) -> int:
        """Generate insights for all matches missing them.

        Args:
            limit: Maximum number of matches to process

        Returns:
            Number of insights generated
        """
        # Get matches without insights
        query = (
            self.db.query(MatchScore)
            .outerjoin(MatchingInsights)
            .filter(MatchingInsights.id.is_(None))
        )

        if limit:
            query = query.limit(limit)

        matches = query.all()
        count = 0

        for match in matches:
            try:
                job = self.db.query(JobPosting).filter(JobPosting.id == match.job_id).first()
                if job:
                    self.generate_matching_insights(match, job)
                    count += 1
            except Exception as e:
                logger.error(f"Error generating insights for match {match.id}: {e}")

        self.db.commit()
        logger.info(f"Generated insights for {count} matches")
        return count
