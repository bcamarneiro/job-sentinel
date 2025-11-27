"""Tests for Coordinator Agent."""

import pytest
from src.infrastructure.llm.agents.coordinator import CoordinatorAgent
from src.infrastructure.llm.agents.state import AgentState


class TestCoordinatorAgent:
    """Test CoordinatorAgent functionality."""

    def test_coordinator_initialization(self):
        """Test that coordinator can be initialized."""
        coordinator = CoordinatorAgent(max_retries=3)
        assert coordinator.name == "coordinator"
        assert coordinator.max_retries == 3

    def test_is_complete(self):
        """Test completion detection."""
        coordinator = CoordinatorAgent()

        # Complete state
        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": {"tech_stack": ["react"]},
            "parse_error": None,
            "parser_confidence": 0.9,
            "match_result": {"overall_score": 85},
            "match_error": None,
            "current_agent": "matcher",
            "retry_count": 0,
            "workflow_status": "matching",
            "final_output": None,
        }
        assert coordinator._is_complete(state) is True

        # Incomplete (no match)
        state["match_result"] = None
        assert coordinator._is_complete(state) is False

        # Incomplete (has error)
        state["match_result"] = {"overall_score": 85}
        state["match_error"] = "Some error"
        assert coordinator._is_complete(state) is False

    def test_should_retry(self):
        """Test retry decision logic."""
        coordinator = CoordinatorAgent(max_retries=3)

        # Should retry (has error, under max)
        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": "Some error",
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 1,
            "workflow_status": "parsing",
            "final_output": None,
        }
        assert coordinator._should_retry(state) is True

        # Should not retry (at max)
        state["retry_count"] = 3
        assert coordinator._should_retry(state) is False

        # Should not retry (no error)
        state["retry_count"] = 0
        state["parse_error"] = None
        assert coordinator._should_retry(state) is False

    def test_has_failed(self):
        """Test failure detection."""
        coordinator = CoordinatorAgent(max_retries=3)

        # Failed (exceeded retries)
        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": "Persistent error",
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 3,
            "workflow_status": "parsing",
            "final_output": None,
        }
        assert coordinator._has_failed(state) is True

        # Not failed (under max)
        state["retry_count"] = 2
        assert coordinator._has_failed(state) is False

    @pytest.mark.asyncio
    async def test_finalize_workflow(self):
        """Test workflow finalization."""
        coordinator = CoordinatorAgent()

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": {"tech_stack": ["react"]},
            "parse_error": None,
            "parser_confidence": 0.9,
            "match_result": {"overall_score": 85},
            "match_error": None,
            "current_agent": "matcher",
            "retry_count": 0,
            "workflow_status": "matching",
            "final_output": None,
        }

        result = coordinator._finalize_workflow(state)

        assert result["workflow_status"] == "completed"
        assert result["final_output"] is not None
        assert result["final_output"]["match_result"]["overall_score"] == 85

    @pytest.mark.asyncio
    async def test_prepare_retry(self):
        """Test retry preparation."""
        coordinator = CoordinatorAgent()

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": "Some error",
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 1,
            "workflow_status": "parsing",
            "final_output": None,
        }

        result = coordinator._prepare_retry(state)

        assert result["retry_count"] == 2
        assert result["workflow_status"] == "retrying"
        assert result["parse_error"] is None

    @pytest.mark.asyncio
    async def test_fail_workflow(self):
        """Test workflow failure."""
        coordinator = CoordinatorAgent()

        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
            "scrape_error": None,
            "parsed_job_data": None,
            "parse_error": "Persistent error",
            "parser_confidence": None,
            "match_result": None,
            "match_error": None,
            "current_agent": "parser",
            "retry_count": 3,
            "workflow_status": "parsing",
            "final_output": None,
        }

        result = coordinator._fail_workflow(state)

        assert result["workflow_status"] == "failed"
        assert result["final_output"]["status"] == "failed"
        assert len(result["final_output"]["errors"]) > 0

    def test_should_continue_routing(self):
        """Test routing decision function."""
        coordinator = CoordinatorAgent()

        # Route to parser (no parsed data)
        state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": {"title": "Test"},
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
        assert coordinator.should_continue(state) == "parser"

        # Route to matcher (has parsed, no match)
        state["parsed_job_data"] = {"tech_stack": ["react"]}
        assert coordinator.should_continue(state) == "matcher"

        # Route to end (complete)
        state["match_result"] = {"overall_score": 85}
        state["workflow_status"] = "completed"
        assert coordinator.should_continue(state) == "end"

        # Route to end (failed)
        state["workflow_status"] = "failed"
        assert coordinator.should_continue(state) == "end"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
