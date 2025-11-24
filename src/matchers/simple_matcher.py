"""Simple keyword-based job matcher for MVP phase."""

import logging
from dataclasses import dataclass
from typing import Optional

import yaml

from src.config import settings
from src.database.models import JobPosting
from src.parsers.simple_parser import SimpleParser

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


class SimpleMatcher:
    """Simple keyword-based matcher using profile configuration."""

    def __init__(self, profile_path: str = "config/profile.yaml"):
        """Initialize matcher with user profile.

        Args:
            profile_path: Path to profile YAML file
        """
        self.profile_path = settings.project_root / profile_path
        self.profile = self._load_profile()
        self.parser = SimpleParser()

    def _load_profile(self) -> dict:
        """Load user profile from YAML file."""
        try:
            with open(self.profile_path, "r") as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading profile: {e}")
            return self._default_profile()

    def _default_profile(self) -> dict:
        """Return default profile if loading fails."""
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

    def match_job(self, job: JobPosting) -> MatchResult:
        """Match a job against user profile.

        Scoring breakdown:
        - Skills match: 40%
        - Role/title relevance: 30%
        - Location/remote: 20%
        - Salary fit: 10%

        Args:
            job: JobPosting to evaluate

        Returns:
            MatchResult with score and reasoning
        """
        # Calculate component scores
        skills_score = self._calculate_skills_match(job)
        role_score = self._calculate_role_match(job)
        location_score = self._calculate_location_match(job)
        salary_score = self._calculate_salary_match(job)

        # Dealbreaker checks
        if self._has_dealbreakers(job):
            return MatchResult(
                score=0.0,
                reasoning="Job contains dealbreaker keywords",
                skills_match=skills_score,
                role_match=role_score,
                location_match=location_score,
                details={"dealbreaker": True},
            )

        # Calculate weighted total
        total_score = (
            skills_score * 0.4 + role_score * 0.3 + location_score * 0.2 + salary_score * 0.1
        )

        # Generate reasoning
        reasoning = self._generate_reasoning(
            skills_score, role_score, location_score, salary_score, job
        )

        return MatchResult(
            score=round(total_score, 2),
            reasoning=reasoning,
            skills_match=skills_score,
            role_match=role_score,
            location_match=location_score,
            details={
                "salary_score": salary_score,
                "matched_skills": self._get_matched_skills(job),
            },
        )

    def _calculate_skills_match(self, job: JobPosting) -> float:
        """Calculate skills match score (0-100).

        Args:
            job: JobPosting to evaluate

        Returns:
            Skills match score
        """
        user_skills = [s.lower() for s in self.profile.get("skills", [])]

        # Extract tech stack from job
        full_text = f"{job.title} {job.description or ''} {job.requirements or ''}"
        job_tech = self.parser.extract_tech_stack(full_text)
        job_tech_lower = [t.lower() for t in job_tech]

        if not user_skills or not job_tech_lower:
            return 50.0  # Neutral score if no data

        # Count matches
        matches = sum(1 for skill in user_skills if skill in job_tech_lower)
        match_percentage = (matches / len(user_skills)) * 100

        # Bonus for must-have keywords
        must_have = self.profile.get("preferences", {}).get("must_have_keywords", [])
        must_have_lower = [k.lower() for k in must_have]
        has_must_have = any(keyword in full_text.lower() for keyword in must_have_lower)

        if has_must_have:
            match_percentage = min(match_percentage + 20, 100)

        return round(match_percentage, 2)

    def _calculate_role_match(self, job: JobPosting) -> float:
        """Calculate role/title match score (0-100).

        Args:
            job: JobPosting to evaluate

        Returns:
            Role match score
        """
        desired_roles = self.profile.get("desired_roles", [])
        job_title_lower = job.title.lower()

        # Check for exact or partial matches
        max_score = 0.0

        for role in desired_roles:
            role_lower = role.lower()
            role_words = set(role_lower.split())
            title_words = set(job_title_lower.split())

            # Exact match
            if role_lower in job_title_lower:
                max_score = max(max_score, 100.0)
            # Partial match (shared words)
            else:
                overlap = len(role_words & title_words)
                if overlap > 0:
                    score = (overlap / len(role_words)) * 100
                    max_score = max(max_score, score)

        # Check seniority alignment
        target_exp = self.profile.get("experience_years", 5)
        job_seniority = self.parser.extract_seniority(job.title, job.description or "")

        seniority_match = self._check_seniority_match(target_exp, job_seniority)
        if seniority_match:
            max_score = min(max_score + 10, 100)

        return round(max_score, 2)

    def _calculate_location_match(self, job: JobPosting) -> float:
        """Calculate location/remote match score (0-100).

        Args:
            job: JobPosting to evaluate

        Returns:
            Location match score
        """
        remote_req = self.profile.get("preferences", {}).get("remote_requirement", "flexible")
        location_prefs = self.profile.get("preferences", {}).get("location_preferences", [])

        # Check remote policy
        if remote_req == "required":
            if job.remote_policy in ["remote", "hybrid"]:
                return 100.0
            else:
                return 0.0  # Dealbreaker

        # Check location preferences
        if job.location:
            job_location_lower = job.location.lower()
            for pref in location_prefs:
                if pref.lower() in job_location_lower:
                    return 100.0

        # If job is remote, always good
        if job.remote_policy == "remote":
            return 100.0

        # Default neutral score
        return 50.0

    def _calculate_salary_match(self, job: JobPosting) -> float:
        """Calculate salary match score (0-100).

        Args:
            job: JobPosting to evaluate

        Returns:
            Salary match score
        """
        min_salary = self.profile.get("preferences", {}).get("salary_minimum", 0)

        if not job.salary_min and not job.salary_max:
            return 50.0  # Neutral if no salary data

        job_min = job.salary_min or 0
        job_max = job.salary_max or 0

        # Check if salary meets minimum
        if job_max > 0 and job_max < min_salary:
            return 20.0  # Below minimum
        elif job_min >= min_salary:
            return 100.0  # Meets or exceeds
        else:
            return 70.0  # Unclear

    def _has_dealbreakers(self, job: JobPosting) -> bool:
        """Check if job has any dealbreaker keywords.

        Args:
            job: JobPosting to evaluate

        Returns:
            True if dealbreakers found
        """
        avoid_keywords = self.profile.get("preferences", {}).get("avoid_keywords", [])
        if not avoid_keywords:
            return False

        full_text = f"{job.title} {job.description or ''} {job.requirements or ''}".lower()

        return any(keyword.lower() in full_text for keyword in avoid_keywords)

    def _check_seniority_match(self, experience_years: int, job_seniority: Optional[str]) -> bool:
        """Check if seniority level matches experience.

        Args:
            experience_years: User's years of experience
            job_seniority: Job's seniority level

        Returns:
            True if match
        """
        if not job_seniority:
            return True  # Unknown, so neutral

        if experience_years >= 10 and job_seniority in ["senior", "principal", "lead"]:
            return True
        elif experience_years >= 5 and job_seniority in ["senior", "mid"]:
            return True
        elif experience_years < 5 and job_seniority in ["junior", "mid"]:
            return True

        return False

    def _get_matched_skills(self, job: JobPosting) -> list[str]:
        """Get list of user skills that match the job.

        Args:
            job: JobPosting to evaluate

        Returns:
            List of matched skills
        """
        user_skills = [s.lower() for s in self.profile.get("skills", [])]
        full_text = f"{job.title} {job.description or ''} {job.requirements or ''}".lower()

        return [skill for skill in user_skills if skill in full_text]

    def _generate_reasoning(
        self,
        skills_score: float,
        role_score: float,
        location_score: float,
        salary_score: float,
        job: JobPosting,
    ) -> str:
        """Generate human-readable reasoning for the match.

        Args:
            skills_score: Skills match score
            role_score: Role match score
            location_score: Location match score
            salary_score: Salary match score
            job: JobPosting being evaluated

        Returns:
            Reasoning string
        """
        reasons = []

        # Skills
        if skills_score >= 80:
            matched = self._get_matched_skills(job)
            reasons.append(f"Strong skills match ({len(matched)} skills: {', '.join(matched[:5])})")
        elif skills_score >= 60:
            reasons.append("Good skills alignment")
        else:
            reasons.append("Limited skills overlap")

        # Role
        if role_score >= 80:
            reasons.append("Title matches desired roles well")
        elif role_score >= 60:
            reasons.append("Title partially matches desired roles")

        # Location
        if location_score >= 80:
            if job.remote_policy == "remote":
                reasons.append("Fully remote")
            else:
                reasons.append(f"Good location match ({job.location})")

        # Salary
        if salary_score >= 80 and (job.salary_min or job.salary_max):
            reasons.append("Salary meets expectations")

        return " | ".join(reasons) if reasons else "Basic match"
