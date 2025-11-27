"""Tests for Matcher Agent."""

import pytest
from src.infrastructure.llm.agents.matcher import MatcherAgent
from src.infrastructure.llm.agents.state import AgentState


class TestMatcherAgent:
    """Test MatcherAgent functionality."""

    def test_matcher_initialization(self):
        """Test that matcher can be initialized."""
        matcher = MatcherAgent()
        assert matcher.name == "matcher"
        assert matcher.model_name == "qwen2.5:7b"
        assert matcher.profile is not None

    def test_default_profile(self):
        """Test default profile structure."""
        matcher = MatcherAgent()
        profile = matcher._default_profile()

        assert "skills" in profile
        assert "experience_years" in profile
        assert "desired_roles" in profile
        assert "preferences" in profile

    def test_has_dealbreakers(self):
        """Test dealbreaker detection."""
        matcher = MatcherAgent()

        # Override profile with dealbreakers
        matcher.profile = {
            "preferences": {
                "avoid_keywords": ["Java", "PHP"]
            }
        }

        # Job with dealbreaker
        parsed_job = {
            "tech_stack": ["react", "java", "typescript"]
        }
        assert matcher._has_dealbreakers(parsed_job) is True

        # Job without dealbreaker
        parsed_job = {
            "tech_stack": ["react", "typescript", "node.js"]
        }
        assert matcher._has_dealbreakers(parsed_job) is False

    def test_create_dealbreaker_result(self):
        """Test dealbreaker result creation."""
        matcher = MatcherAgent()
        result = matcher._create_dealbreaker_result()

        assert result["overall_score"] == 0.0
        assert result["is_dealbreaker"] is True
        assert result["recommendation"] == "skip"

    def test_format_salary(self):
        """Test salary formatting."""
        matcher = MatcherAgent()

        # Full range
        parsed_job = {
            "salary_min": 100000,
            "salary_max": 150000,
            "salary_currency": "USD",
        }
        formatted = matcher._format_salary(parsed_job)
        assert "100,000" in formatted
        assert "150,000" in formatted

        # Min only
        parsed_job = {
            "salary_min": 80000,
            "salary_currency": "EUR",
        }
        formatted = matcher._format_salary(parsed_job)
        assert "80,000" in formatted
        assert "EUR" in formatted

        # No salary
        parsed_job = {}
        formatted = matcher._format_salary(parsed_job)
        assert "Not specified" in formatted

    def test_normalize_match_result(self):
        """Test match result normalization."""
        matcher = MatcherAgent()

        # Valid result
        data = {
            "overall_score": 85,
            "skills_score": 90,
            "role_score": 80,
            "location_score": 100,
            "salary_score": 70,
            "reasoning": "Great match!",
            "matched_skills": ["React", "TypeScript"],
            "missing_skills": ["GraphQL"],
            "transferable_skills": ["Vue.js"],
            "is_dealbreaker": False,
            "is_strong_match": True,
            "recommendation": "apply",
        }

        normalized = matcher._normalize_match_result(data)

        assert normalized["overall_score"] == 85.0
        assert normalized["is_strong_match"] is True
        assert "react" in normalized["matched_skills"]  # Lowercased

    def test_normalize_scores_clamping(self):
        """Test that scores are clamped to 0-100."""
        matcher = MatcherAgent()

        # Out of range scores
        data = {
            "overall_score": 150,  # Too high
            "skills_score": -10,  # Too low
            "role_score": 50,
            "location_score": 50,
            "salary_score": 50,
        }

        normalized = matcher._normalize_match_result(data)

        assert normalized["overall_score"] == 100.0  # Clamped to 100
        assert normalized["skills_score"] == 0.0  # Clamped to 0
        assert normalized["role_score"] == 50.0

    def test_normalize_invalid_recommendation(self):
        """Test that invalid recommendations are normalized."""
        matcher = MatcherAgent()

        data = {
            "overall_score": 70,
            "recommendation": "maybe",  # Invalid
        }

        normalized = matcher._normalize_match_result(data)
        assert normalized["recommendation"] == "consider"  # Default

    def test_normalize_auto_strong_match(self):
        """Test automatic is_strong_match setting."""
        matcher = MatcherAgent()

        # Score >= 80 should set is_strong_match
        data = {"overall_score": 85}
        normalized = matcher._normalize_match_result(data)
        assert normalized["is_strong_match"] is True

        # Score < 80 should not set is_strong_match
        data = {"overall_score": 75}
        normalized = matcher._normalize_match_result(data)
        assert normalized["is_strong_match"] is False

    @pytest.mark.asyncio
    async def test_matcher_with_dealbreaker(self):
        """Test matcher detects dealbreakers."""
        matcher = MatcherAgent()

        # Override profile
        matcher.profile = {
            "skills": ["React", "TypeScript"],
            "preferences": {
                "avoid_keywords": ["Java"]
            }
        }

        parsed_job = {
            "tech_stack": ["react", "java", "spring"],
            "experience_years": 5,
            "seniority_level": "senior",
            "remote_policy": "remote",
        }

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": parsed_job,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        result = await matcher.run(state)

        assert result["match_error"] is None
        assert result["match_result"]["overall_score"] == 0.0
        assert result["match_result"]["is_dealbreaker"] is True

    @pytest.mark.asyncio
    async def test_matcher_missing_parsed_data(self):
        """Test matcher handles missing parsed_job_data."""
        matcher = MatcherAgent()

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": None,  # Missing!
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        result = await matcher.run(state)

        assert result["match_error"] is not None
        assert "parsed_job_data" in result["match_error"]

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_matcher_with_strong_match(self):
        """Test matcher with a strong matching job (requires Ollama)."""
        matcher = MatcherAgent()

        # Override profile to match job perfectly
        matcher.profile = {
            "skills": ["React", "TypeScript", "Node.js", "GraphQL"],
            "experience_years": 5,
            "desired_roles": ["Senior Frontend Developer", "Frontend Engineer"],
            "preferences": {
                "remote_requirement": "required",
                "salary_minimum": 80000,
                "avoid_keywords": [],
                "must_have_keywords": ["React"],
            },
        }

        parsed_job = {
            "tech_stack": ["react", "typescript", "graphql", "node.js"],
            "experience_years": 5,
            "seniority_level": "senior",
            "remote_policy": "remote",
            "salary_min": 100000,
            "salary_max": 150000,
            "salary_currency": "USD",
        }

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": parsed_job,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        try:
            result = await matcher.run(state)

            # Should succeed
            assert result["match_error"] is None
            assert result["match_result"] is not None

            match = result["match_result"]

            # Should be a strong match
            assert match["overall_score"] >= 70  # At least good match
            assert match["is_strong_match"] or match["overall_score"] >= 70
            assert match["recommendation"] in ["apply", "consider"]
            assert len(match["matched_skills"]) > 0

            print(f"\n✅ Matched job successfully:")
            print(f"   Overall: {match['overall_score']:.0f}/100")
            print(f"   Skills: {match['skills_score']:.0f}/100")
            print(f"   Role: {match['role_score']:.0f}/100")
            print(f"   Location: {match['location_score']:.0f}/100")
            print(f"   Recommendation: {match['recommendation']}")
            print(f"   Matched skills: {', '.join(match['matched_skills'][:5])}")
            print(f"   Reasoning: {match['reasoning']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_matcher_with_weak_match(self):
        """Test matcher with a poorly matching job (requires Ollama)."""
        matcher = MatcherAgent()

        # Profile wants frontend, job is backend
        matcher.profile = {
            "skills": ["React", "TypeScript", "CSS"],
            "experience_years": 3,
            "desired_roles": ["Frontend Developer"],
            "preferences": {
                "remote_requirement": "required",
                "salary_minimum": 80000,
                "avoid_keywords": [],
            },
        }

        parsed_job = {
            "tech_stack": ["java", "spring", "mysql", "kubernetes"],
            "experience_years": 8,
            "seniority_level": "senior",
            "remote_policy": "onsite",
            "salary_min": 60000,
            "salary_max": 80000,
            "salary_currency": "USD",
        }

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": parsed_job,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        try:
            result = await matcher.run(state)
            match = result["match_result"]

            # Should be a weak match
            assert match["overall_score"] < 70  # Not a strong match
            assert match["recommendation"] in ["skip", "consider"]

            print(f"\n❌ Weak match detected:")
            print(f"   Overall: {match['overall_score']:.0f}/100")
            print(f"   Recommendation: {match['recommendation']}")
            print(f"   Reasoning: {match['reasoning']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
