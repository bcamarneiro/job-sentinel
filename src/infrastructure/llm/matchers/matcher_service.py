"""LLM-powered matcher service using multi-agent system for job matching."""

import logging
from dataclasses import dataclass
from typing import Any

from src.config import settings
from src.infrastructure.database.models import JobPosting

logger = logging.getLogger(__name__)


@dataclass
class MatchResult:
    """Result of matching a job against user profile."""

    score: float  # 0-100
    reasoning: str
    skills_match: float
    role_match: float
    location_match: float
    details: dict
    reasons: dict  # Structured reasons for database
    missing_skills: dict  # Skills user doesn't have


class MatcherService:
    """LLM-powered service for job matching."""

    def __init__(self):
        """Initialize matcher service with LLM components."""
        logger.info("✨ Initializing LLM-powered matcher")
        self._init_llm_matcher()

    def _init_llm_matcher(self) -> None:
        """Initialize LLM-powered matcher components."""
        try:
            from src.infrastructure.llm.agents.matcher import MatcherAgent
            from src.infrastructure.llm.agents.parser import ParserAgent

            self.parser = ParserAgent(model_name=settings.ollama_model_parser)
            self.matcher = MatcherAgent(model_name=settings.ollama_model_coordinator)
            logger.info("✅ LLM agents initialized successfully")
        except ImportError as e:
            logger.error(f"Failed to import LLM components: {e}")
            raise RuntimeError(
                "LLM components are required. Please ensure all dependencies are installed."
            ) from e
        except Exception as e:
            logger.error(f"Failed to initialize LLM agents: {e}")
            raise RuntimeError(f"Failed to initialize LLM agents: {e}") from e

    async def match_job_async(self, job: JobPosting) -> MatchResult:
        """Match a job asynchronously using LLM.

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning
        """
        return await self._match_with_llm(job)

    def match_job(self, job: JobPosting) -> MatchResult:
        """Match a job synchronously - raises error as LLM requires async.

        Use match_job_async() instead for LLM matching.

        Args:
            job: JobPosting to evaluate

        Raises:
            RuntimeError: Always raises as LLM matching requires async
        """
        raise RuntimeError(
            "LLM matching requires async. Use match_job_async() instead."
        )

    async def _match_with_llm(self, job: JobPosting) -> MatchResult:
        """Match job using LLM-powered workflow.

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning
        """
        from src.infrastructure.llm.agents.state import AgentState

        try:
            # Prepare raw job data for parser
            raw_job_data = {
                "title": job.title,
                "description": job.description or "",
                "requirements": job.requirements or "",
                "location": job.location or "",
                "company_name": job.company.name if job.company else "Unknown",
            }

            # Create initial state
            state: AgentState = {
                "job_url": job.url,
                "company_name": job.company.name if job.company else None,
                "job_id": job.id,
                "raw_job_data": raw_job_data,
                "scrape_error": None,
                "parsed_job_data": None,
                "parse_error": None,
                "parser_confidence": None,
                "match_result": None,
                "match_error": None,
                "current_agent": "parser",
                "retry_count": 0,
                "workflow_status": "pending",
                "final_output": None,
            }

            # Run parser
            logger.info(f"🔍 Parsing job: {job.title}")
            parsed_state = await self.parser.run(state)

            if parsed_state.get("parse_error"):
                error_msg = parsed_state["parse_error"]
                logger.error(f"Parser error: {error_msg}")
                raise RuntimeError(f"Parser failed: {error_msg}")

            # Run matcher
            logger.info(f"🎯 Matching job: {job.title}")
            matched_state = await self.matcher.run(parsed_state)

            if matched_state.get("match_error"):
                error_msg = matched_state["match_error"]
                logger.error(f"Matcher error: {error_msg}")
                raise RuntimeError(f"Matcher failed: {error_msg}")

            # Convert result to MatchResult format
            match_result = matched_state.get("match_result", {})
            return self._convert_to_match_result(match_result)

        except Exception as e:
            logger.error(f"LLM matching failed: {e}")
            raise RuntimeError(f"LLM matching failed: {e}") from e

    def _convert_to_match_result(self, result: dict[str, Any]) -> MatchResult:
        """Convert match result to MatchResult format.

        Args:
            result: Match result from matcher

        Returns:
            MatchResult in standardized format
        """
        return MatchResult(
            score=float(result.get("overall_score", 0)),
            reasoning=result.get("reasoning", "LLM-powered match"),
            skills_match=float(result.get("skills_score", 0)),
            role_match=float(result.get("role_score", 0)),
            location_match=float(result.get("location_score", 0)),
            details={
                "salary_score": result.get("salary_score", 0),
                "matched_skills": result.get("matched_skills", []),
                "missing_skills": result.get("missing_skills", []),
                "transferable_skills": result.get("transferable_skills", []),
                "is_dealbreaker": result.get("is_dealbreaker", False),
                "is_strong_match": result.get("is_strong_match", False),
                "recommendation": result.get("recommendation", "consider"),
            },
            reasons={
                "skills_score": result.get("skills_score", 0),
                "role_score": result.get("role_score", 0),
                "location_score": result.get("location_score", 0),
                "salary_score": result.get("salary_score", 0),
            },
            missing_skills={
                "required": result.get("missing_skills", []),
                "matched": result.get("matched_skills", []),
            },
        )

    def get_matcher_info(self) -> dict[str, Any]:
        """Get information about the current matcher configuration.

        Returns:
            Dictionary with matcher configuration info
        """
        return {
            "parser_model": settings.ollama_model_parser,
            "matcher_model": settings.ollama_model_coordinator,
            "description": "LLM-powered multi-agent matcher",
        }
