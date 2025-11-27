"""Worker for parallel job matching using LLM."""

import asyncio
import logging
from typing import Optional

from sqlalchemy.orm import Session

from src.infrastructure.database import get_session
from src.infrastructure.database.models import JobPosting, MatchScore, UserProfile
from src.infrastructure.llm.matchers import MatcherService
from src.infrastructure.observability.service import ObservabilityService
from src.infrastructure.workers.queue import WorkerQueue, WorkerTask

logger = logging.getLogger(__name__)


class MatchingWorker:
    """Worker for matching jobs using LLM with parallel processing."""

    def __init__(self, num_workers: int = 3, max_retries: int = 2):
        """Initialize matching worker.

        Args:
            num_workers: Number of parallel workers
            max_retries: Maximum retries for failed tasks
        """
        self.num_workers = num_workers
        self.max_retries = max_retries
        self.matcher_service = MatcherService()

    async def _match_job_task(self, task: WorkerTask) -> Optional[dict]:
        """Process a single job matching task.

        Args:
            task: Task containing job_id and user_profile_id

        Returns:
            Match result dict or None
        """
        job_id = task.data["job_id"]
        user_profile_id = task.data.get("user_profile_id")

        # Create new database session for this worker
        with get_session() as db:
            # Get job
            job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
            if not job:
                logger.warning(f"Job {job_id} not found")
                return None

            # Get user profile
            if user_profile_id:
                user_profile = (
                    db.query(UserProfile).filter(UserProfile.id == user_profile_id).first()
                )
            else:
                user_profile = db.query(UserProfile).first()

            if not user_profile:
                logger.warning("No user profile found")
                return None

            # Match job using LLM
            if self.matcher_service.use_llm_matching:
                match_result = await self.matcher_service.match_job_async(job)
            else:
                match_result = self.matcher_service.match_job(job)

            # Check minimum score
            min_score = user_profile.preferences.get("min_match_score", 70)
            if match_result.score < min_score:
                return None

            # Initialize observability service
            obs_service = ObservabilityService(db)

            # Generate job quality metrics first
            try:
                obs_service.generate_job_quality_metrics(job)
            except Exception as e:
                logger.warning(f"Could not generate quality metrics for job {job.id}: {e}")

            # Check if match already exists
            existing = (
                db.query(MatchScore)
                .filter(MatchScore.job_id == job.id)
                .first()
            )

            if existing:
                # Update existing match
                existing.score = match_result.score
                existing.reasons = match_result.reasoning
                existing.missing_skills = getattr(match_result, "missing_skills", [])

                # Generate insights for updated match
                try:
                    obs_service.generate_matching_insights(existing, job)
                except Exception as e:
                    logger.warning(f"Could not generate insights for match {existing.id}: {e}")

                db.commit()
                return {
                    "job_id": job.id,
                    "score": match_result.score,
                    "updated": True,
                }

            # Create new match score
            match_score = MatchScore(
                job_id=job.id,
                score=match_result.score,
                reasons=match_result.reasoning,
                missing_skills=getattr(match_result, "missing_skills", []),
            )
            db.add(match_score)
            db.flush()  # Get the match_score ID

            # Generate matching insights
            try:
                obs_service.generate_matching_insights(match_score, job)
            except Exception as e:
                logger.warning(f"Could not generate insights for new match: {e}")

            db.commit()

            return {
                "job_id": job.id,
                "score": match_result.score,
                "updated": False,
            }

    async def match_unmatched_jobs(
        self,
        limit: Optional[int] = None,
        user_profile_id: Optional[int] = None,
    ) -> dict:
        """Match all unmatched jobs using worker queue.

        Args:
            limit: Maximum number of jobs to match
            user_profile_id: Specific user profile ID

        Returns:
            Statistics dictionary
        """
        # Get unmatched jobs
        with get_session() as db:
            query = (
                db.query(JobPosting)
                .outerjoin(MatchScore)
                .filter(JobPosting.status == "active")
                .filter(MatchScore.id == None)
            )

            if limit:
                query = query.limit(limit)

            unmatched_jobs = query.all()
            job_ids = [job.id for job in unmatched_jobs]

        if not job_ids:
            logger.info("No unmatched jobs found")
            return {
                "total_tasks": 0,
                "completed": 0,
                "failed": 0,
                "success_rate": 100.0,
            }

        logger.info(f"Found {len(job_ids)} unmatched jobs to process")

        # Create tasks for worker queue
        tasks = [
            WorkerTask(
                id=f"match_{job_id}",
                task_type="match_job",
                data={"job_id": job_id, "user_profile_id": user_profile_id},
            )
            for job_id in job_ids
        ]

        # Create worker queue
        queue = WorkerQueue(
            num_workers=self.num_workers,
            worker_fn=self._match_job_task,
            max_retries=self.max_retries,
            name="MatchingWorker",
        )

        # Add tasks and run
        await queue.add_tasks(tasks)
        stats = await queue.run_until_complete()

        # Count successful matches (not None results)
        successful_matches = sum(
            1 for task in queue.get_completed_tasks() if task.result is not None
        )

        stats["successful_matches"] = successful_matches
        stats["below_threshold"] = stats["completed"] - successful_matches

        logger.info(
            f"Matching complete: {successful_matches} matches created, "
            f"{stats['below_threshold']} below threshold, "
            f"{stats['failed']} failed"
        )

        return stats

    async def match_all_jobs(
        self,
        user_profile_id: Optional[int] = None,
        force_rematch: bool = False,
    ) -> dict:
        """Match all jobs (including already matched ones if force_rematch=True).

        Args:
            user_profile_id: Specific user profile ID
            force_rematch: If True, rematch all jobs including already matched ones

        Returns:
            Statistics dictionary
        """
        # Get jobs to match
        with get_session() as db:
            if force_rematch:
                # Get all active jobs
                jobs = db.query(JobPosting).filter(JobPosting.status == "active").all()
            else:
                # Get only unmatched jobs
                jobs = (
                    db.query(JobPosting)
                    .outerjoin(MatchScore)
                    .filter(JobPosting.status == "active")
                    .filter(MatchScore.id == None)
                    .all()
                )

            job_ids = [job.id for job in jobs]

        if not job_ids:
            logger.info("No jobs to match")
            return {
                "total_tasks": 0,
                "completed": 0,
                "failed": 0,
                "success_rate": 100.0,
            }

        logger.info(f"Found {len(job_ids)} jobs to process")

        # Create tasks
        tasks = [
            WorkerTask(
                id=f"match_{job_id}",
                task_type="match_job",
                data={"job_id": job_id, "user_profile_id": user_profile_id},
            )
            for job_id in job_ids
        ]

        # Create worker queue
        queue = WorkerQueue(
            num_workers=self.num_workers,
            worker_fn=self._match_job_task,
            max_retries=self.max_retries,
            name="MatchingWorker",
        )

        # Add tasks and run
        await queue.add_tasks(tasks)
        stats = await queue.run_until_complete()

        # Count successful matches
        successful_matches = sum(
            1 for task in queue.get_completed_tasks() if task.result is not None
        )

        stats["successful_matches"] = successful_matches
        stats["below_threshold"] = stats["completed"] - successful_matches

        logger.info(
            f"Matching complete: {successful_matches} matches created, "
            f"{stats['below_threshold']} below threshold, "
            f"{stats['failed']} failed"
        )

        return stats


# Convenience function for running from sync context
def match_unmatched_jobs_parallel(
    num_workers: int = 3,
    limit: Optional[int] = None,
    user_profile_id: Optional[int] = None,
) -> dict:
    """Match unmatched jobs using parallel workers (sync wrapper).

    Args:
        num_workers: Number of parallel workers
        limit: Maximum number of jobs to match
        user_profile_id: Specific user profile ID

    Returns:
        Statistics dictionary
    """
    worker = MatchingWorker(num_workers=num_workers)
    return asyncio.run(worker.match_unmatched_jobs(limit, user_profile_id))
