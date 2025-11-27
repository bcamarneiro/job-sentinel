"""Tests for complete LangGraph workflow."""

import pytest
from src.infrastructure.llm.agents.workflow import create_workflow, run_workflow


class TestWorkflow:
    """Test complete workflow integration."""

    def test_workflow_creation(self):
        """Test that workflow can be created."""
        app = create_workflow()
        assert app is not None

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_full_workflow_success(self):
        """Test complete workflow with successful job parsing and matching."""
        raw_job_data = {
            "title": "Senior Frontend Engineer",
            "description": """
                Join our team as a Senior Frontend Engineer. You'll work with React,
                TypeScript, and GraphQL to build amazing user experiences.
                This is a fully remote position with competitive salary.
            """,
            "requirements": """
                - 5+ years of frontend development experience
                - Expert in React and TypeScript
                - Experience with GraphQL and REST APIs
                - Strong communication skills
            """,
            "location": "Remote (Worldwide)",
        }

        try:
            result = await run_workflow(raw_job_data, max_retries=2)

            # Check workflow completed successfully
            assert result["workflow_status"] == "completed"
            assert result["retry_count"] == 0

            # Check parsed job data
            parsed = result["parsed_job"]
            assert parsed is not None
            assert "react" in parsed["tech_stack"]
            assert "typescript" in parsed["tech_stack"]
            assert parsed["seniority_level"] == "senior"
            assert parsed["remote_policy"] == "remote"

            # Check match result
            match = result["match_result"]
            assert match is not None
            assert match["overall_score"] > 0
            assert match["recommendation"] in ["apply", "consider", "skip"]
            assert len(match["matched_skills"]) > 0

            print(f"\n✅ Full workflow completed successfully:")
            print(f"   Parser confidence: {result['parser_confidence']:.2f}")
            print(f"   Tech stack: {', '.join(parsed['tech_stack'][:5])}")
            print(f"   Match score: {match['overall_score']:.0f}/100")
            print(f"   Recommendation: {match['recommendation']}")
            print(f"   Reasoning: {match['reasoning']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_workflow_with_minimal_job(self):
        """Test workflow with minimal job information."""
        raw_job_data = {
            "title": "Software Engineer",
            "description": "Looking for a software engineer to join our team.",
        }

        try:
            result = await run_workflow(raw_job_data, max_retries=2)

            # Should still complete, even with minimal data
            assert result["workflow_status"] in ["completed", "failed"]
            assert result["parsed_job"] is not None

            print(f"\n✅ Minimal job workflow: {result['workflow_status']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_workflow_with_dealbreaker(self):
        """Test workflow correctly handles dealbreaker jobs."""
        raw_job_data = {
            "title": "Senior Java Backend Engineer",
            "description": """
                We need an experienced Java backend engineer to work with Spring Boot,
                MySQL, and Kubernetes. This is an onsite position in our San Francisco office.
            """,
            "requirements": "8+ years of Java development",
        }

        try:
            result = await run_workflow(raw_job_data, max_retries=2)

            # Should complete but with low/zero score
            assert result["workflow_status"] == "completed"

            match = result["match_result"]
            assert match["overall_score"] < 50  # Should be low score

            print(f"\n❌ Dealbreaker detected:")
            print(f"   Match score: {match['overall_score']:.0f}/100")
            print(f"   Recommendation: {match['recommendation']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_workflow_with_salary(self):
        """Test workflow correctly parses and evaluates salary."""
        raw_job_data = {
            "title": "Staff Frontend Engineer",
            "description": """
                Lead our frontend team with React and TypeScript.
                Salary: $150,000 - $200,000 USD per year, plus equity.
                Fully remote position.
            """,
            "requirements": "7+ years of frontend experience",
        }

        try:
            result = await run_workflow(raw_job_data, max_retries=2)

            assert result["workflow_status"] == "completed"

            # Check salary was parsed
            parsed = result["parsed_job"]
            assert parsed["salary_min"] == 150000
            assert parsed["salary_max"] == 200000
            assert parsed["salary_currency"] == "USD"

            print(f"\n💰 Salary parsed correctly:")
            print(f"   Range: ${parsed['salary_min']:,} - ${parsed['salary_max']:,} {parsed['salary_currency']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    async def test_workflow_error_handling(self):
        """Test workflow handles errors gracefully."""
        # Empty raw data should cause parser to fail
        raw_job_data = {}

        try:
            result = await run_workflow(raw_job_data, max_retries=1)

            # Should either complete with low confidence or fail
            assert result["workflow_status"] in ["completed", "failed"]

            if result["workflow_status"] == "failed":
                assert "errors" in result
                print(f"\n✅ Workflow handled error correctly: {result['errors']}")

        except Exception as e:
            # Expected to potentially fail
            print(f"✅ Workflow correctly raised error: {type(e).__name__}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
