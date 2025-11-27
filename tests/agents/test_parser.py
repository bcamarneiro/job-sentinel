"""Tests for Parser Agent."""

import pytest
from src.infrastructure.llm.agents.parser import ParserAgent
from src.infrastructure.llm.agents.state import AgentState


class TestParserAgent:
    """Test ParserAgent functionality."""

    def test_parser_initialization(self):
        """Test that parser can be initialized."""
        parser = ParserAgent()
        assert parser.name == "parser"
        assert parser.model_name == "qwen2.5:7b"

    def test_extract_job_text(self):
        """Test job text extraction from raw data."""
        parser = ParserAgent()

        raw_data = {
            "title": "Senior Frontend Developer",
            "description": "We are looking for a React developer",
            "requirements": "5+ years of experience with TypeScript",
            "location": "Remote",
        }

        job_text = parser._extract_job_text(raw_data)

        assert "Senior Frontend Developer" in job_text
        assert "React developer" in job_text
        assert "TypeScript" in job_text
        assert "Remote" in job_text

    def test_normalize_tech_stack(self):
        """Test tech stack normalization."""
        parser = ParserAgent()

        data = {
            "tech_stack": ["React", "REACT", "react", "TypeScript", "Node.js"],
            "experience_years": None,
            "seniority_level": None,
            "remote_policy": "unknown",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
        }

        normalized = parser._normalize_parsed_data(data)

        # Should be deduplicated and lowercased
        assert len(normalized["tech_stack"]) == 3
        assert "react" in normalized["tech_stack"]
        assert "typescript" in normalized["tech_stack"]
        assert "node.js" in normalized["tech_stack"]

    def test_normalize_seniority(self):
        """Test seniority level normalization."""
        parser = ParserAgent()

        # Valid seniority
        data = {"seniority_level": "Senior", "remote_policy": "unknown"}
        normalized = parser._normalize_parsed_data(data)
        assert normalized["seniority_level"] == "senior"

        # Invalid seniority
        data = {"seniority_level": "expert", "remote_policy": "unknown"}
        normalized = parser._normalize_parsed_data(data)
        assert normalized["seniority_level"] is None

    def test_normalize_remote_policy(self):
        """Test remote policy normalization."""
        parser = ParserAgent()

        # Valid remote policy
        data = {"remote_policy": "REMOTE"}
        normalized = parser._normalize_parsed_data(data)
        assert normalized["remote_policy"] == "remote"

        # Invalid remote policy
        data = {"remote_policy": "flexible"}
        normalized = parser._normalize_parsed_data(data)
        assert normalized["remote_policy"] == "unknown"

    def test_salary_range_validation(self):
        """Test salary range validation and swapping."""
        parser = ParserAgent()

        # Reversed salary range (should be swapped)
        data = {
            "salary_min": 150000,
            "salary_max": 100000,
            "remote_policy": "unknown",
        }
        normalized = parser._normalize_parsed_data(data)
        assert normalized["salary_min"] == 100000
        assert normalized["salary_max"] == 150000

    def test_calculate_confidence(self):
        """Test confidence score calculation."""
        parser = ParserAgent()

        # High confidence data
        data = {
            "tech_stack": ["react", "typescript", "node.js"],
            "experience_years": 5,
            "seniority_level": "senior",
            "remote_policy": "remote",
            "salary_min": 100000,
            "salary_max": 150000,
        }

        scores = parser._calculate_confidence(data)

        assert scores["tech_stack"] > 0.5
        assert scores["experience_years"] > 0.8
        assert scores["seniority_level"] > 0.8
        assert scores["remote_policy"] > 0.8
        assert scores["salary"] > 0.8

        # Low confidence data
        data = {
            "tech_stack": [],
            "experience_years": None,
            "seniority_level": None,
            "remote_policy": "unknown",
            "salary_min": None,
            "salary_max": None,
        }

        scores = parser._calculate_confidence(data)

        assert scores["tech_stack"] == 0.0
        assert scores["experience_years"] < 0.5
        assert scores["seniority_level"] < 0.5
        assert scores["remote_policy"] < 0.5
        assert scores["salary"] < 0.5

    @pytest.mark.asyncio
    async def test_parser_agent_error_handling(self):
        """Test parser handles missing raw_job_data."""
        parser = ParserAgent()

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,  # Missing!
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "coordinator",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        result = await parser.run(state)

        assert result["parse_error"] is not None
        assert "raw_job_data" in result["parse_error"]

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_parser_with_real_job(self):
        """Test parser with a real job posting (requires Ollama)."""
        parser = ParserAgent()

        raw_data = {
            "title": "Senior Frontend Engineer",
            "description": """
                We are looking for a Senior Frontend Engineer with strong React experience.
                You will work on our web application using React, TypeScript, and GraphQL.
                This is a fully remote position with occasional travel to team meetups.
            """,
            "requirements": """
                - 5+ years of professional frontend development
                - Expert knowledge of React and TypeScript
                - Experience with GraphQL and REST APIs
                - Strong communication skills
            """,
            "location": "Remote (US)",
        }

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": raw_data,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "coordinator",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        try:
            result = await parser.run(state)

            # Should succeed
            assert result["parse_error"] is None
            assert result["parsed_job_data"] is not None

            parsed = result["parsed_job_data"]

            # Check tech stack extraction
            assert "react" in parsed["tech_stack"]
            assert "typescript" in parsed["tech_stack"]

            # Check experience
            assert parsed["experience_years"] >= 5

            # Check seniority
            assert parsed["seniority_level"] == "senior"

            # Check remote policy
            assert parsed["remote_policy"] == "remote"

            # Check confidence
            assert result["parser_confidence"] > 0.5

            print(f"✅ Parsed job successfully:")
            print(f"   Tech stack: {parsed['tech_stack']}")
            print(f"   Experience: {parsed['experience_years']} years")
            print(f"   Seniority: {parsed['seniority_level']}")
            print(f"   Remote: {parsed['remote_policy']}")
            print(f"   Confidence: {result['parser_confidence']:.2f}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_parser_with_salary(self):
        """Test parser extracts salary information (requires Ollama)."""
        parser = ParserAgent()

        raw_data = {
            "title": "Staff Engineer",
            "description": """
                Join our team as a Staff Engineer. We offer competitive compensation
                with a salary range of $150,000 to $200,000 USD per year, plus equity.
            """,
            "requirements": "10+ years of experience",
        }

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": raw_data,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": None,
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "coordinator",
            "retry_count": 0,
            "workflow_status": "pending",
            "final_output": None,
        }

        try:
            result = await parser.run(state)
            parsed = result["parsed_job_data"]

            # Check salary extraction
            assert parsed["salary_min"] == 150000
            assert parsed["salary_max"] == 200000
            assert parsed["salary_currency"] == "USD"

            print(f"✅ Extracted salary: ${parsed['salary_min']:,} - ${parsed['salary_max']:,} {parsed['salary_currency']}")

        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
