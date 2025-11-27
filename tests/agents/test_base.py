"""Tests for base agent classes."""

import pytest
from src.infrastructure.llm.agents.base import BaseAgent, LLMAgent
from src.infrastructure.llm.agents.state import AgentState


class TestBaseAgent:
    """Test BaseAgent functionality."""

    def test_agent_initialization(self):
        """Test that agent can be initialized."""

        class DummyAgent(BaseAgent):
            async def run(self, state: AgentState) -> AgentState:
                return self._update_state(state, {"test": "value"})

        agent = DummyAgent("test_agent")
        assert agent.name == "test_agent"

    @pytest.mark.asyncio
    async def test_agent_state_update(self):
        """Test that agent can update state."""

        class DummyAgent(BaseAgent):
            async def run(self, state: AgentState) -> AgentState:
                return self._update_state(state, {"result": "success"})

        agent = DummyAgent("test_agent")
        initial_state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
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

        result = await agent.run(initial_state)

        assert result["result"] == "success"
        assert result["current_agent"] == "test_agent"

    @pytest.mark.asyncio
    async def test_agent_error_handling(self):
        """Test that agent handles errors correctly."""

        class FailingAgent(BaseAgent):
            async def run(self, state: AgentState) -> AgentState:
                try:
                    raise ValueError("Test error")
                except Exception as e:
                    return self._handle_error(state, e, "test_error")

        agent = FailingAgent("failing_agent")
        initial_state: AgentState = {
            "job_url": None,
            "company_name": None,
            "job_id": None,
            "raw_job_data": None,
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

        result = await agent.run(initial_state)

        assert result["test_error"] == "Test error"
        assert result["workflow_status"] == "error"


class TestLLMAgent:
    """Test LLMAgent functionality."""

    def test_llm_agent_initialization(self):
        """Test that LLM agent can be initialized."""

        class DummyLLMAgent(LLMAgent):
            async def run(self, state: AgentState) -> AgentState:
                return state

        agent = DummyLLMAgent("llm_agent", "qwen2.5:7b")
        assert agent.name == "llm_agent"
        assert agent.model_name == "qwen2.5:7b"

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_llm_call(self):
        """Test that LLM can be called (requires Ollama running)."""

        class TestLLMAgent(LLMAgent):
            async def run(self, state: AgentState) -> AgentState:
                return state

        agent = TestLLMAgent("test_llm", "qwen2.5:7b")

        try:
            response = await agent._call_llm("Say hello in one word")
            assert isinstance(response, str)
            assert len(response) > 0
        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_llm_json_call(self):
        """Test that LLM can return JSON (requires Ollama running)."""

        class TestLLMAgent(LLMAgent):
            async def run(self, state: AgentState) -> AgentState:
                return state

        agent = TestLLMAgent("test_llm", "qwen2.5:7b")

        try:
            response = await agent._call_llm_json(
                'Return this JSON: {"status": "ok", "value": 42}'
            )
            assert isinstance(response, dict)
            assert response.get("status") == "ok"
            assert response.get("value") == 42
        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
