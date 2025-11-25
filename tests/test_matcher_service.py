"""Tests for MatcherService (Phase 1/2 routing)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.database.models import Company, JobPosting
from src.matchers.matcher_service import MatcherService
from src.matchers.simple_matcher import MatchResult, SimpleMatcher


class TestMatcherService:
    """Test MatcherService functionality."""

    def test_service_initialization_phase1(self):
        """Test that service initializes with Phase 1 by default."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": False},
            }

            service = MatcherService()

            assert service.use_llm_matching is False
            assert hasattr(service, "phase1_matcher")

    def test_service_initialization_phase2(self):
        """Test that service initializes with Phase 2 when enabled."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            # Mock Phase 2 imports (they're imported inside _init_phase2_matcher)
            with patch("src.agents.matcher.MatcherAgent") as MockMatcher, patch(
                "src.agents.parser.ParserAgent"
            ) as MockParser:
                service = MatcherService()

                assert service.use_llm_matching is True
                assert hasattr(service, "phase2_parser")
                assert hasattr(service, "phase2_matcher")

    def test_get_feature_flag_from_profile(self):
        """Test feature flag loading from profile.yaml."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            service = MatcherService()
            flag = service._get_feature_flag("use_llm_matching")

            assert flag is True

    def test_get_feature_flag_from_settings(self):
        """Test feature flag fallback to settings."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {"skills": ["React"]}  # No features

            with patch("src.matchers.matcher_service.settings") as mock_settings:
                mock_settings.use_llm_matching = True

                service = MatcherService()
                flag = service._get_feature_flag("use_llm_matching")

                assert flag is True

    def test_match_job_phase1(self):
        """Test synchronous job matching with Phase 1."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": False},
            }

            service = MatcherService()

            # Mock job
            company = Company(id=1, name="Test Co", domain="test.com")
            job = JobPosting(
                id=1,
                company=company,
                title="Frontend Developer",
                description="React developer needed",
                url="https://test.com/job/1",
            )

            # Mock Phase 1 matcher
            mock_result = MatchResult(
                score=85.0,
                reasoning="Good match",
                skills_match=90.0,
                role_match=80.0,
                location_match=85.0,
                details={},
            )
            service.phase1_matcher.match_job = MagicMock(return_value=mock_result)

            result = service.match_job(job)

            assert result.score == 85.0
            assert result.reasoning == "Good match"
            service.phase1_matcher.match_job.assert_called_once_with(job)

    def test_match_job_phase2_raises_error(self):
        """Test that synchronous match_job() raises error for Phase 2."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            with patch("src.agents.matcher.MatcherAgent"), patch(
                "src.agents.parser.ParserAgent"
            ):
                service = MatcherService()

                company = Company(id=1, name="Test Co", domain="test.com")
                job = JobPosting(
                    id=1,
                    company=company,
                    title="Frontend Developer",
                    url="https://test.com/job/1",
                )

                with pytest.raises(RuntimeError, match="Phase 2 matching requires async"):
                    service.match_job(job)

    @pytest.mark.asyncio
    async def test_match_job_async_phase1(self):
        """Test async job matching with Phase 1."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": False},
            }

            service = MatcherService()

            company = Company(id=1, name="Test Co", domain="test.com")
            job = JobPosting(
                id=1,
                company=company,
                title="Frontend Developer",
                description="React developer needed",
                url="https://test.com/job/1",
            )

            mock_result = MatchResult(
                score=85.0,
                reasoning="Good match",
                skills_match=90.0,
                role_match=80.0,
                location_match=85.0,
                details={},
            )
            service.phase1_matcher.match_job = MagicMock(return_value=mock_result)

            result = await service.match_job_async(job)

            assert result.score == 85.0

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_match_job_async_phase2(self):
        """Test async job matching with Phase 2."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            with patch("src.agents.parser.ParserAgent") as MockParser, patch(
                "src.agents.matcher.MatcherAgent"
            ) as MockMatcher:
                # Mock Phase 2 agents
                mock_parser = MockParser.return_value
                mock_matcher = MockMatcher.return_value

                # Mock parser output
                mock_parser.run = AsyncMock(
                    return_value={
                        "parsed_job_data": {"tech_stack": ["react"]},
                        "parse_error": None,
                    }
                )

                # Mock matcher output
                mock_matcher.run = AsyncMock(
                    return_value={
                        "match_result": {
                            "overall_score": 85.0,
                            "skills_score": 90.0,
                            "role_score": 80.0,
                            "location_score": 85.0,
                            "salary_score": 70.0,
                            "reasoning": "Great LLM match",
                            "matched_skills": ["react"],
                            "missing_skills": [],
                            "transferable_skills": [],
                            "is_dealbreaker": False,
                            "is_strong_match": True,
                            "recommendation": "apply",
                        },
                        "match_error": None,
                    }
                )

                service = MatcherService()

                company = Company(id=1, name="Test Co", domain="test.com")
                job = JobPosting(
                    id=1,
                    company=company,
                    title="Frontend Developer",
                    description="React developer needed",
                    url="https://test.com/job/1",
                )

                result = await service.match_job_async(job)

                assert result.score == 85.0
                assert result.reasoning == "Great LLM match"
                assert result.details["phase"] == "2"
                assert result.details["recommendation"] == "apply"

    def test_convert_phase2_to_phase1_result(self):
        """Test conversion of Phase 2 result to Phase 1 format."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": False},
            }

            service = MatcherService()

            phase2_result = {
                "overall_score": 85.0,
                "skills_score": 90.0,
                "role_score": 80.0,
                "location_score": 85.0,
                "salary_score": 70.0,
                "reasoning": "LLM reasoning",
                "matched_skills": ["react", "typescript"],
                "missing_skills": ["graphql"],
                "transferable_skills": ["vue"],
                "is_dealbreaker": False,
                "is_strong_match": True,
                "recommendation": "apply",
            }

            result = service._convert_phase2_to_phase1_result(phase2_result)

            assert result.score == 85.0
            assert result.reasoning == "LLM reasoning"
            assert result.skills_match == 90.0
            assert result.role_match == 80.0
            assert result.location_match == 85.0
            assert result.details["phase"] == "2"
            assert result.details["matched_skills"] == ["react", "typescript"]
            assert result.details["recommendation"] == "apply"

    def test_get_matcher_info_phase1(self):
        """Test matcher info for Phase 1."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": False},
            }

            service = MatcherService()
            info = service.get_matcher_info()

            assert info["phase"] == "1"
            assert info["use_llm_matching"] is False
            assert info["parser_model"] is None
            assert info["matcher_model"] is None

    def test_get_matcher_info_phase2(self):
        """Test matcher info for Phase 2."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            with patch("src.agents.parser.ParserAgent"), patch(
                "src.agents.matcher.MatcherAgent"
            ), patch("src.matchers.matcher_service.settings") as mock_settings:
                mock_settings.ollama_model_parser = "llama3.2:3b"
                mock_settings.ollama_model_coordinator = "qwen2.5:7b"

                service = MatcherService()
                info = service.get_matcher_info()

                assert info["phase"] == "2"
                assert info["use_llm_matching"] is True
                assert info["parser_model"] == "llama3.2:3b"
                assert info["matcher_model"] == "qwen2.5:7b"

    @pytest.mark.asyncio
    async def test_phase2_fallback_on_parser_error(self):
        """Test that service falls back to Phase 1 on parser error."""
        with patch("src.matchers.matcher_service.yaml.safe_load") as mock_yaml:
            mock_yaml.return_value = {
                "skills": ["React"],
                "features": {"use_llm_matching": True},
            }

            with patch("src.agents.parser.ParserAgent") as MockParser, patch(
                "src.agents.matcher.MatcherAgent"
            ):
                mock_parser = MockParser.return_value
                mock_parser.run = AsyncMock(
                    return_value={
                        "parsed_job_data": None,
                        "parse_error": "Parser failed",
                    }
                )

                service = MatcherService()

                # Service should have both phase2 agents AND phase1 fallback
                # (fallback is created during _init_phase2_matcher on error)
                # For this test, manually add phase1_matcher since mocking prevents fallback creation
                service.phase1_matcher = SimpleMatcher()

                company = Company(id=1, name="Test Co", domain="test.com")
                job = JobPosting(
                    id=1,
                    company=company,
                    title="Frontend Developer",
                    description="React developer needed",
                    url="https://test.com/job/1",
                )

                # Mock Phase 1 fallback
                mock_result = MatchResult(
                    score=70.0,
                    reasoning="Phase 1 fallback",
                    skills_match=80.0,
                    role_match=60.0,
                    location_match=70.0,
                    details={},
                )
                service.phase1_matcher.match_job = MagicMock(return_value=mock_result)

                result = await service.match_job_async(job)

                assert result.score == 70.0
                assert result.reasoning == "Phase 1 fallback"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
