"""Parser Agent - Extracts structured data from job postings using LLMs.

This agent uses local LLMs (via Ollama) to intelligently parse job postings
and extract structured information like tech stack, experience, salary, etc.
"""

import logging
from pathlib import Path
from typing import Any

from src.infrastructure.llm.agents.base import LLMAgent
from src.infrastructure.llm.agents.state import AgentState, ParsedJobData

logger = logging.getLogger(__name__)


class ParserAgent(LLMAgent):
    """Agent that parses job postings using LLMs.

    Extracts:
    - Tech stack (technologies mentioned)
    - Experience years required
    - Seniority level (junior, mid, senior, lead, principal)
    - Remote policy (remote, hybrid, onsite, unknown)
    - Salary range and currency
    """

    def __init__(self, model_name: str = "qwen2.5:7b"):
        """Initialize parser agent.

        Args:
            model_name: Ollama model to use for parsing
        """
        super().__init__("parser", model_name)
        self.prompts_dir = Path(__file__).parent / "prompts"

    async def run(self, state: AgentState) -> AgentState:
        """Parse job posting and extract structured data.

        Args:
            state: Current workflow state with raw_job_data

        Returns:
            Updated state with parsed_job_data
        """
        self._log_start(state)

        try:
            # Get raw job data
            raw_data = state.get("raw_job_data")
            if not raw_data:
                raise ValueError("No raw_job_data in state")

            # Extract job text
            job_text = self._extract_job_text(raw_data)

            # Parse with LLM
            parsed_data = await self._parse_with_llm(job_text)

            # Calculate confidence scores
            confidence_scores = self._calculate_confidence(parsed_data)

            # Add confidence to parsed data
            parsed_data["confidence_scores"] = confidence_scores

            # Calculate overall confidence
            avg_confidence = sum(confidence_scores.values()) / len(confidence_scores)

            self._log_success(
                f"Parsed job with {len(parsed_data.get('tech_stack', []))} technologies "
                f"(confidence: {avg_confidence:.2f})"
            )

            return self._update_state(
                state,
                {
                    "parsed_job_data": parsed_data,
                    "parser_confidence": avg_confidence,
                    "parse_error": None,
                },
            )

        except Exception as e:
            return self._handle_error(state, e, "parse_error")

    def _extract_job_text(self, raw_data: dict[str, Any]) -> str:
        """Extract job text from raw data.

        Args:
            raw_data: Raw job data from scraper

        Returns:
            Concatenated job text for parsing
        """
        parts = []

        # Add title
        if "title" in raw_data:
            parts.append(f"Title: {raw_data['title']}")

        # Add description
        if "description" in raw_data:
            parts.append(f"Description: {raw_data['description']}")

        # Add requirements
        if "requirements" in raw_data:
            parts.append(f"Requirements: {raw_data['requirements']}")

        # Add location
        if "location" in raw_data:
            parts.append(f"Location: {raw_data['location']}")

        return "\n\n".join(parts)

    async def _parse_with_llm(self, job_text: str) -> dict[str, Any]:
        """Parse job text using LLM.

        Args:
            job_text: Job posting text to parse

        Returns:
            Parsed job data as dictionary
        """
        # Load system prompt
        system_prompt = self._load_system_prompt()

        # Create user prompt
        user_prompt = self._create_user_prompt(job_text)

        # Call LLM and get JSON response
        response = await self._call_llm_json(
            prompt=user_prompt,
            system_prompt=system_prompt,
        )

        # Validate and normalize response
        return self._normalize_parsed_data(response)

    def _load_system_prompt(self) -> str:
        """Load system prompt from file.

        Returns:
            System prompt text
        """
        prompt_file = self.prompts_dir / "parser_system.txt"
        if prompt_file.exists():
            return prompt_file.read_text()
        else:
            # Fallback inline prompt
            return """You are an expert job posting analyzer. Extract structured information from job postings in JSON format.
Extract: tech_stack (list), experience_years (int or null), seniority_level (string or null),
remote_policy (string), salary_min (number or null), salary_max (number or null), salary_currency (string or null).
Return ONLY valid JSON."""

    def _create_user_prompt(self, job_text: str) -> str:
        """Create user prompt with job text.

        Args:
            job_text: Job posting text

        Returns:
            Formatted user prompt
        """
        return f"""Analyze this job posting and extract the requested information in JSON format:

{job_text}

Return a JSON object with these fields:
- tech_stack: Array of technology names
- experience_years: Integer or null
- seniority_level: "junior", "mid", "senior", "lead", "principal", or null
- remote_policy: "remote", "hybrid", "onsite", or "unknown"
- salary_min: Number or null
- salary_max: Number or null
- salary_currency: String or null

Return ONLY the JSON object, no additional text."""

    def _normalize_parsed_data(self, data: dict[str, Any]) -> dict[str, Any]:
        """Normalize and validate parsed data.

        Args:
            data: Raw parsed data from LLM

        Returns:
            Normalized parsed data
        """
        # Ensure required fields exist
        normalized = {
            "tech_stack": data.get("tech_stack", []),
            "experience_years": data.get("experience_years"),
            "seniority_level": data.get("seniority_level"),
            "remote_policy": data.get("remote_policy", "unknown"),
            "salary_min": data.get("salary_min"),
            "salary_max": data.get("salary_max"),
            "salary_currency": data.get("salary_currency"),
        }

        # Normalize tech stack (lowercase, deduplicate)
        if normalized["tech_stack"]:
            normalized["tech_stack"] = list(
                {tech.lower() for tech in normalized["tech_stack"]}
            )

        # Normalize seniority level
        if normalized["seniority_level"]:
            normalized["seniority_level"] = normalized["seniority_level"].lower()
            valid_levels = ["junior", "mid", "senior", "lead", "principal"]
            if normalized["seniority_level"] not in valid_levels:
                normalized["seniority_level"] = None

        # Normalize remote policy
        if normalized["remote_policy"]:
            normalized["remote_policy"] = normalized["remote_policy"].lower()
            valid_policies = ["remote", "hybrid", "onsite", "unknown"]
            if normalized["remote_policy"] not in valid_policies:
                normalized["remote_policy"] = "unknown"

        # Validate salary range
        if normalized["salary_min"] and normalized["salary_max"]:
            if normalized["salary_min"] > normalized["salary_max"]:
                # Swap if reversed
                normalized["salary_min"], normalized["salary_max"] = (
                    normalized["salary_max"],
                    normalized["salary_min"],
                )

        return normalized

    def _calculate_confidence(self, parsed_data: dict[str, Any]) -> dict[str, float]:
        """Calculate confidence scores for each extracted field.

        Args:
            parsed_data: Normalized parsed data

        Returns:
            Dictionary of confidence scores (0-1) for each field
        """
        scores = {}

        # Tech stack confidence (based on number found)
        tech_count = len(parsed_data.get("tech_stack", []))
        scores["tech_stack"] = min(tech_count / 5.0, 1.0)  # Max out at 5 techs

        # Experience confidence (high if found, low if null)
        scores["experience_years"] = (
            0.9 if parsed_data.get("experience_years") is not None else 0.3
        )

        # Seniority confidence (high if found, low if null)
        scores["seniority_level"] = (
            0.9 if parsed_data.get("seniority_level") is not None else 0.4
        )

        # Remote policy confidence (high for definite answers)
        remote = parsed_data.get("remote_policy", "unknown")
        if remote == "unknown":
            scores["remote_policy"] = 0.3
        else:
            scores["remote_policy"] = 0.9

        # Salary confidence (high if both min/max found)
        has_min = parsed_data.get("salary_min") is not None
        has_max = parsed_data.get("salary_max") is not None
        if has_min and has_max:
            scores["salary"] = 0.9
        elif has_min or has_max:
            scores["salary"] = 0.6
        else:
            scores["salary"] = 0.2

        return scores
