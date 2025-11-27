"""Matcher Agent - Evaluates job fit using LLM-powered semantic matching.

This agent uses local LLMs (via Ollama) to intelligently match jobs against
the user's profile, providing detailed reasoning and recommendations.
"""

import logging
from pathlib import Path
from typing import Any

import yaml

from src.infrastructure.llm.agents.base import LLMAgent
from src.infrastructure.llm.agents.state import AgentState, MatchResult
from src.config import settings

logger = logging.getLogger(__name__)


class MatcherAgent(LLMAgent):
    """Agent that matches jobs to user profile using LLMs.

    Provides:
    - Semantic skill matching (not just keyword)
    - Transferable skills identification
    - Natural language reasoning
    - Weighted scoring (40% skills, 30% role, 20% location, 10% salary)
    - Actionable recommendations
    """

    def __init__(self, model_name: str = "qwen2.5:7b", profile_path: str = "config/profile.yaml"):
        """Initialize matcher agent.

        Args:
            model_name: Ollama model to use for matching
            profile_path: Path to user profile YAML
        """
        super().__init__("matcher", model_name)
        self.profile_path = settings.project_root / profile_path
        self.profile = self._load_profile()
        self.prompts_dir = Path(__file__).parent / "prompts"

    def _load_profile(self) -> dict[str, Any]:
        """Load user profile from YAML file.

        Returns:
            User profile dictionary
        """
        try:
            with open(self.profile_path, "r") as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading profile: {e}")
            return self._default_profile()

    def _default_profile(self) -> dict[str, Any]:
        """Return default profile if loading fails.

        Returns:
            Default profile dictionary
        """
        return {
            "skills": ["React", "TypeScript", "JavaScript"],
            "experience_years": 5,
            "desired_roles": ["Frontend Developer", "Senior Frontend Developer"],
            "preferences": {
                "remote_requirement": "required",
                "location_preferences": ["Remote"],
                "salary_minimum": 50000,
                "avoid_keywords": [],
                "must_have_keywords": ["React"],
            },
        }

    async def run(self, state: AgentState) -> AgentState:
        """Match job against user profile.

        Args:
            state: Current workflow state with parsed_job_data

        Returns:
            Updated state with match_result
        """
        self._log_start(state)

        try:
            # Get parsed job data
            parsed_job = state.get("parsed_job_data")
            if not parsed_job:
                raise ValueError("No parsed_job_data in state")

            # Check for dealbreakers first
            if self._has_dealbreakers(parsed_job):
                match_result = self._create_dealbreaker_result()
                self._log_success("Dealbreaker detected, skipping")
                return self._update_state(
                    state,
                    {
                        "match_result": match_result,
                        "match_error": None,
                    },
                )

            # Match with LLM
            match_result = await self._match_with_llm(parsed_job)

            self._log_success(
                f"Matched job with score {match_result['overall_score']:.0f}/100 "
                f"(recommendation: {match_result['recommendation']})"
            )

            return self._update_state(
                state,
                {
                    "match_result": match_result,
                    "match_error": None,
                },
            )

        except Exception as e:
            return self._handle_error(state, e, "match_error")

    def _has_dealbreakers(self, parsed_job: dict[str, Any]) -> bool:
        """Check if job has any dealbreaker keywords.

        Args:
            parsed_job: Parsed job data

        Returns:
            True if dealbreakers found
        """
        avoid_keywords = self.profile.get("preferences", {}).get("avoid_keywords", [])
        if not avoid_keywords:
            return False

        # Check in tech stack
        job_tech = [tech.lower() for tech in parsed_job.get("tech_stack", [])]
        avoid_lower = [keyword.lower() for keyword in avoid_keywords]

        return any(keyword in job_tech for keyword in avoid_lower)

    def _create_dealbreaker_result(self) -> dict[str, Any]:
        """Create match result for dealbreaker case.

        Returns:
            Match result with 0 score
        """
        return {
            "overall_score": 0.0,
            "skills_score": 0.0,
            "role_score": 0.0,
            "location_score": 0.0,
            "salary_score": 0.0,
            "reasoning": "Job contains dealbreaker keywords from avoid list",
            "matched_skills": [],
            "missing_skills": [],
            "transferable_skills": [],
            "is_dealbreaker": True,
            "is_strong_match": False,
            "recommendation": "skip",
        }

    async def _match_with_llm(self, parsed_job: dict[str, Any]) -> dict[str, Any]:
        """Match job using LLM.

        Args:
            parsed_job: Parsed job data

        Returns:
            Match result dictionary
        """
        # Load system prompt
        system_prompt = self._load_system_prompt()

        # Create user prompt with profile and job
        user_prompt = self._create_user_prompt(parsed_job)

        # Call LLM and get JSON response
        response = await self._call_llm_json(
            prompt=user_prompt,
            system_prompt=system_prompt,
        )

        # Validate and normalize response
        return self._normalize_match_result(response)

    def _load_system_prompt(self) -> str:
        """Load system prompt from file.

        Returns:
            System prompt text
        """
        prompt_file = self.prompts_dir / "matcher_system.txt"
        if prompt_file.exists():
            return prompt_file.read_text()
        else:
            # Fallback inline prompt
            return """You are a career advisor evaluating job fit. Analyze how well a job matches a candidate's profile.
Return JSON with: overall_score, skills_score, role_score, location_score, salary_score, reasoning,
matched_skills, missing_skills, transferable_skills, is_dealbreaker, is_strong_match, recommendation."""

    def _create_user_prompt(self, parsed_job: dict[str, Any]) -> str:
        """Create user prompt with profile and job data.

        Args:
            parsed_job: Parsed job data

        Returns:
            Formatted user prompt
        """
        # Format candidate profile
        profile_text = f"""Candidate Profile:
- Skills: {', '.join(self.profile.get('skills', []))}
- Experience: {self.profile.get('experience_years', 0)} years
- Desired Roles: {', '.join(self.profile.get('desired_roles', []))}
- Remote Requirement: {self.profile.get('preferences', {}).get('remote_requirement', 'flexible')}
- Salary Minimum: {self.profile.get('preferences', {}).get('salary_minimum', 0)}
- Must Have: {', '.join(self.profile.get('preferences', {}).get('must_have_keywords', []))}
- Avoid: {', '.join(self.profile.get('preferences', {}).get('avoid_keywords', []))}"""

        # Format job posting
        job_text = f"""Job Posting:
- Tech Stack: {', '.join(parsed_job.get('tech_stack', []))}
- Experience Required: {parsed_job.get('experience_years', 'Not specified')} years
- Seniority: {parsed_job.get('seniority_level', 'Not specified')}
- Remote Policy: {parsed_job.get('remote_policy', 'unknown')}
- Salary: {self._format_salary(parsed_job)}"""

        return f"""Evaluate this job for the candidate:

{profile_text}

{job_text}

Return a JSON object with these exact fields:
- overall_score (number 0-100)
- skills_score (number 0-100)
- role_score (number 0-100)
- location_score (number 0-100)
- salary_score (number 0-100)
- reasoning (string, 2-3 sentences)
- matched_skills (array of strings)
- missing_skills (array of strings)
- transferable_skills (array of strings)
- is_dealbreaker (boolean)
- is_strong_match (boolean)
- recommendation (string: "apply", "consider", or "skip")

Return ONLY the JSON object, no additional text."""

    def _format_salary(self, parsed_job: dict[str, Any]) -> str:
        """Format salary for display.

        Args:
            parsed_job: Parsed job data

        Returns:
            Formatted salary string
        """
        min_sal = parsed_job.get("salary_min")
        max_sal = parsed_job.get("salary_max")
        currency = parsed_job.get("salary_currency", "USD")

        if min_sal and max_sal:
            return f"{currency} {min_sal:,.0f} - {max_sal:,.0f}"
        elif min_sal:
            return f"{currency} {min_sal:,.0f}+"
        elif max_sal:
            return f"Up to {currency} {max_sal:,.0f}"
        else:
            return "Not specified"

    def _normalize_match_result(self, data: dict[str, Any]) -> dict[str, Any]:
        """Normalize and validate match result.

        Args:
            data: Raw match result from LLM

        Returns:
            Normalized match result
        """
        # Ensure all required fields exist with defaults
        normalized = {
            "overall_score": float(data.get("overall_score", 0)),
            "skills_score": float(data.get("skills_score", 0)),
            "role_score": float(data.get("role_score", 0)),
            "location_score": float(data.get("location_score", 0)),
            "salary_score": float(data.get("salary_score", 0)),
            "reasoning": data.get("reasoning", "No reasoning provided"),
            "matched_skills": data.get("matched_skills", []),
            "missing_skills": data.get("missing_skills", []),
            "transferable_skills": data.get("transferable_skills", []),
            "is_dealbreaker": bool(data.get("is_dealbreaker", False)),
            "is_strong_match": bool(data.get("is_strong_match", False)),
            "recommendation": data.get("recommendation", "consider"),
        }

        # Clamp scores to 0-100
        for score_field in [
            "overall_score",
            "skills_score",
            "role_score",
            "location_score",
            "salary_score",
        ]:
            normalized[score_field] = max(0.0, min(100.0, normalized[score_field]))

        # Validate recommendation
        valid_recommendations = ["apply", "consider", "skip"]
        if normalized["recommendation"] not in valid_recommendations:
            normalized["recommendation"] = "consider"

        # Auto-set is_strong_match based on score
        normalized["is_strong_match"] = normalized["overall_score"] >= 80

        # Lowercase all skill arrays for consistency
        normalized["matched_skills"] = [s.lower() for s in normalized["matched_skills"]]
        normalized["missing_skills"] = [s.lower() for s in normalized["missing_skills"]]
        normalized["transferable_skills"] = [
            s.lower() for s in normalized["transferable_skills"]
        ]

        return normalized
