"""Shared state definitions for LangGraph multi-agent system.

This module defines the state structure that flows through the agent graph.
Each agent reads from and writes to this shared state.
"""

from typing import Optional, Any
from typing_extensions import TypedDict


class AgentState(TypedDict):
    """Shared state for the multi-agent workflow.

    This state is passed between agents in the LangGraph workflow.
    Each agent can read from and update this state.

    Flow:
    1. Scraper Agent: Updates raw_job_data
    2. Parser Agent: Updates parsed_job_data
    3. Matcher Agent: Updates match_result
    4. Coordinator: Orchestrates and handles errors
    """

    # Input
    job_url: Optional[str]  # URL to scrape
    company_name: Optional[str]  # Company to scrape
    job_id: Optional[int]  # Existing job ID to re-match

    # Scraper output
    raw_job_data: Optional[dict[str, Any]]  # Raw scraped HTML/JSON
    scrape_error: Optional[str]  # Scrape errors

    # Parser output
    parsed_job_data: Optional[dict[str, Any]]  # Structured job data
    parse_error: Optional[str]  # Parse errors
    parser_confidence: Optional[float]  # 0-1 confidence score

    # Matcher output
    match_result: Optional[dict[str, Any]]  # Match score and reasoning
    match_error: Optional[str]  # Match errors

    # Coordinator state
    current_agent: str  # Currently active agent
    retry_count: int  # Number of retries
    workflow_status: str  # "pending", "in_progress", "completed", "failed"
    final_output: Optional[dict[str, Any]]  # Final result to return


class ParsedJobData(TypedDict):
    """Structured job data extracted by Parser Agent.

    This is what the Parser Agent produces from raw job data.
    """

    # Basic info
    title: str
    description: str
    requirements: Optional[str]

    # Technical details (LLM-extracted)
    tech_stack: list[str]  # Technologies mentioned
    experience_years: Optional[int]  # Required years
    seniority_level: Optional[str]  # "junior", "mid", "senior", "lead", "principal"

    # Logistics
    location: Optional[str]
    remote_policy: Optional[str]  # "remote", "hybrid", "onsite", "unknown"
    salary_min: Optional[float]
    salary_max: Optional[float]
    salary_currency: Optional[str]

    # Company
    company_name: str
    company_domain: Optional[str]

    # Metadata
    confidence_scores: dict[str, float]  # Confidence for each extracted field


class MatchResult(TypedDict):
    """Match result produced by Matcher Agent.

    This is what the Matcher Agent produces after comparing job to profile.
    """

    # Scores (0-100)
    overall_score: float
    skills_score: float
    role_score: float
    location_score: float
    salary_score: float

    # Reasoning
    reasoning: str  # Natural language explanation
    matched_skills: list[str]  # Skills that matched
    missing_skills: list[str]  # Skills user has but job doesn't need
    transferable_skills: list[str]  # Skills that could transfer

    # Flags
    is_dealbreaker: bool  # Contains avoid keywords
    is_strong_match: bool  # Score >= 80
    recommendation: str  # "apply", "consider", "skip"
