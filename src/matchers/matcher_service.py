"""Unified matcher service that routes between Phase 1 and Phase 2 matchers.

This service checks feature flags and routes to the appropriate matcher implementation:
- Phase 1: Simple keyword-based matcher (SimpleMatcher)
- Phase 2: LLM-powered multi-agent system (LangGraph workflow)
"""

import logging
from typing import Any, Optional

import yaml

from src.config import settings
from src.database.models import JobPosting
from src.matchers.simple_matcher import MatchResult, SimpleMatcher

logger = logging.getLogger(__name__)


class MatcherService:
    """Unified service for job matching that supports both Phase 1 and Phase 2."""

    def __init__(self, profile_path: str = "config/profile.yaml"):
        """Initialize matcher service.

        Args:
            profile_path: Path to profile YAML file
        """
        self.profile_path = settings.project_root / profile_path
        self.profile = self._load_profile()

        # Check feature flags
        self.use_llm_matching = self._get_feature_flag("use_llm_matching")
        self.use_llm_parsing = self._get_feature_flag("use_llm_parsing")

        # Initialize appropriate matcher
        if self.use_llm_matching:
            logger.info("✨ Phase 2 enabled: Using LLM-powered matcher")
            self._init_phase2_matcher()
        else:
            logger.info("📋 Phase 1 enabled: Using keyword-based matcher")
            self.phase1_matcher = SimpleMatcher(profile_path)

    def _load_profile(self) -> dict:
        """Load user profile from YAML file."""
        try:
            with open(self.profile_path, "r") as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading profile: {e}")
            return {}

    def _get_feature_flag(self, flag_name: str) -> bool:
        """Get feature flag value from profile or settings.

        Priority: profile.yaml > .env settings > default (False)

        Args:
            flag_name: Name of the feature flag

        Returns:
            Feature flag value
        """
        # Check profile.yaml first
        profile_flags = self.profile.get("features", {})
        if flag_name in profile_flags:
            return bool(profile_flags[flag_name])

        # Fall back to settings (from .env)
        return getattr(settings, flag_name, False)

    def _init_phase2_matcher(self) -> None:
        """Initialize Phase 2 LLM-powered matcher components."""
        try:
            from src.agents.matcher import MatcherAgent
            from src.agents.parser import ParserAgent

            self.phase2_parser = ParserAgent(model_name=settings.ollama_model_parser)
            self.phase2_matcher = MatcherAgent(model_name=settings.ollama_model_coordinator)
            # Always keep a Phase 1 fallback available
            self.phase1_matcher = SimpleMatcher(str(self.profile_path))
            logger.info("✅ Phase 2 agents initialized successfully")
        except ImportError as e:
            logger.error(f"Failed to import Phase 2 components: {e}")
            logger.warning("Falling back to Phase 1 matcher")
            self.use_llm_matching = False
            self.phase1_matcher = SimpleMatcher(str(self.profile_path))
        except Exception as e:
            logger.error(f"Failed to initialize Phase 2 agents: {e}")
            logger.warning("Falling back to Phase 1 matcher")
            self.use_llm_matching = False
            self.phase1_matcher = SimpleMatcher(str(self.profile_path))

    async def match_job_async(self, job: JobPosting) -> MatchResult:
        """Match a job asynchronously (supports both Phase 1 and Phase 2).

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning
        """
        if self.use_llm_matching:
            return await self._match_with_phase2(job)
        else:
            # Phase 1 is synchronous, but we wrap it for consistency
            return self.phase1_matcher.match_job(job)

    def match_job(self, job: JobPosting) -> MatchResult:
        """Match a job synchronously (Phase 1 only).

        For Phase 2 matching, use match_job_async instead.

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning

        Raises:
            RuntimeError: If Phase 2 is enabled (requires async)
        """
        if self.use_llm_matching:
            raise RuntimeError(
                "Phase 2 matching requires async. Use match_job_async() instead."
            )

        return self.phase1_matcher.match_job(job)

    async def _match_with_phase2(self, job: JobPosting) -> MatchResult:
        """Match job using Phase 2 LLM-powered workflow.

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning
        """
        from src.agents.state import AgentState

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
            parsed_state = await self.phase2_parser.run(state)

            if parsed_state.get("parse_error"):
                logger.error(f"Parser error: {parsed_state['parse_error']}")
                # Fall back to Phase 1 on parser error
                logger.warning("Falling back to Phase 1 matcher")
                return self.phase1_matcher.match_job(job)

            # Run matcher
            logger.info(f"🎯 Matching job: {job.title}")
            matched_state = await self.phase2_matcher.run(parsed_state)

            if matched_state.get("match_error"):
                logger.error(f"Matcher error: {matched_state['match_error']}")
                # Fall back to Phase 1 on matcher error
                logger.warning("Falling back to Phase 1 matcher")
                return self.phase1_matcher.match_job(job)

            # Convert Phase 2 result to Phase 1 MatchResult format
            match_result = matched_state.get("match_result", {})
            return self._convert_phase2_to_phase1_result(match_result)

        except Exception as e:
            logger.error(f"Phase 2 matching failed: {e}")
            logger.warning("Falling back to Phase 1 matcher")
            return self.phase1_matcher.match_job(job)

    def _convert_phase2_to_phase1_result(self, phase2_result: dict[str, Any]) -> MatchResult:
        """Convert Phase 2 match result to Phase 1 MatchResult format.

        Args:
            phase2_result: Match result from Phase 2 matcher

        Returns:
            MatchResult in Phase 1 format
        """
        return MatchResult(
            score=float(phase2_result.get("overall_score", 0)),
            reasoning=phase2_result.get("reasoning", "LLM-powered match"),
            skills_match=float(phase2_result.get("skills_score", 0)),
            role_match=float(phase2_result.get("role_score", 0)),
            location_match=float(phase2_result.get("location_score", 0)),
            details={
                "salary_score": phase2_result.get("salary_score", 0),
                "matched_skills": phase2_result.get("matched_skills", []),
                "missing_skills": phase2_result.get("missing_skills", []),
                "transferable_skills": phase2_result.get("transferable_skills", []),
                "is_dealbreaker": phase2_result.get("is_dealbreaker", False),
                "is_strong_match": phase2_result.get("is_strong_match", False),
                "recommendation": phase2_result.get("recommendation", "consider"),
                "phase": "2",  # Mark as Phase 2 result
            },
        )

    def get_matcher_info(self) -> dict[str, Any]:
        """Get information about the current matcher configuration.

        Returns:
            Dictionary with matcher configuration info
        """
        return {
            "phase": "2" if self.use_llm_matching else "1",
            "use_llm_matching": self.use_llm_matching,
            "use_llm_parsing": self.use_llm_parsing,
            "parser_model": settings.ollama_model_parser if self.use_llm_matching else None,
            "matcher_model": settings.ollama_model_coordinator if self.use_llm_matching else None,
        }
