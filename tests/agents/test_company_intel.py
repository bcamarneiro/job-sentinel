"""Tests for Company Intelligence Agent."""

import pytest

from src.infrastructure.llm.agents.company_intel import CompanyIntelligenceAgent
from src.infrastructure.llm.agents.state import AgentState


@pytest.mark.asyncio
async def test_company_intel_agent_basic():
    """Test basic company intelligence gathering."""
    agent = CompanyIntelligenceAgent(model_name="qwen2.5:7b")

    state: AgentState = {
        "company_data": {
            "id": 1,
            "name": "Test Company",
            "website": "https://example.com",
        },
        "workflow_status": "in_progress",
        "retry_count": 0,
    }

    # This will make real HTTP calls and LLM calls
    # Consider mocking in actual tests
    result = await agent.run(state)

    # Check result structure
    assert "company_intelligence" in result
    assert result.get("intel_error") is None or isinstance(result.get("intel_error"), str)


@pytest.mark.asyncio
async def test_company_intel_agent_no_website():
    """Test agent handles missing website gracefully."""
    agent = CompanyIntelligenceAgent(model_name="qwen2.5:7b")

    state: AgentState = {
        "company_data": {
            "id": 1,
            "name": "Test Company",
            # No website provided
        },
        "workflow_status": "in_progress",
        "retry_count": 0,
    }

    result = await agent.run(state)

    # Should complete without error
    assert "company_intelligence" in result
    assert result.get("intel_error") is None
    assert result["company_intelligence"] == {}


@pytest.mark.asyncio
async def test_company_intel_agent_invalid_url():
    """Test agent handles invalid URL gracefully."""
    agent = CompanyIntelligenceAgent(model_name="qwen2.5:7b")

    state: AgentState = {
        "company_data": {
            "id": 1,
            "name": "Test Company",
            "website": "https://this-domain-definitely-does-not-exist-12345.com",
        },
        "workflow_status": "in_progress",
        "retry_count": 0,
    }

    result = await agent.run(state)

    # Should handle error gracefully
    assert "company_intelligence" in result or "intel_error" in result


def test_agent_initialization():
    """Test agent can be initialized."""
    agent = CompanyIntelligenceAgent()
    assert agent.name == "company_intel"
    assert agent.model_name == "qwen2.5:7b"

    agent_custom = CompanyIntelligenceAgent(model_name="llama3.2:3b")
    assert agent_custom.model_name == "llama3.2:3b"
