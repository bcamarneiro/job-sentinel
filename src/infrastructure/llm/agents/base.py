"""Base agent class for LangGraph multi-agent system.

This module provides the base class that all agents inherit from.
It handles common functionality like error handling, logging, and state updates.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Base class for all agents in the system.

    Each agent implements the `run` method which:
    1. Reads from AgentState
    2. Performs its specific task
    3. Updates AgentState with results
    4. Returns updated state

    Agents should be stateless - all state is in AgentState.
    """

    def __init__(self, name: str):
        """Initialize agent with a name.

        Args:
            name: Agent name for logging and identification
        """
        self.name = name
        self.logger = logging.getLogger(f"agent.{name}")

    @abstractmethod
    async def run(self, state: AgentState) -> AgentState:
        """Run the agent's main logic.

        Args:
            state: Current workflow state

        Returns:
            Updated state with agent's results
        """
        pass

    def _log_start(self, state: AgentState) -> None:
        """Log agent start."""
        self.logger.info(f"🤖 {self.name} starting (retry: {state.get('retry_count', 0)})")

    def _log_success(self, message: str) -> None:
        """Log successful completion."""
        self.logger.info(f"✅ {self.name}: {message}")

    def _log_error(self, error: Exception) -> None:
        """Log error."""
        self.logger.error(f"❌ {self.name} failed: {error}", exc_info=True)

    def _update_state(
        self,
        state: AgentState,
        updates: dict[str, Any],
    ) -> AgentState:
        """Update state with new values.

        Args:
            state: Current state
            updates: Dictionary of updates to apply

        Returns:
            Updated state
        """
        new_state = state.copy()
        new_state.update(updates)
        new_state["current_agent"] = self.name
        return new_state

    def _handle_error(
        self,
        state: AgentState,
        error: Exception,
        error_field: str,
    ) -> AgentState:
        """Handle agent error and update state.

        Args:
            state: Current state
            error: Exception that occurred
            error_field: State field to store error message

        Returns:
            Updated state with error information
        """
        self._log_error(error)

        return self._update_state(
            state,
            {
                error_field: str(error),
                "workflow_status": "error",
            },
        )


class LLMAgent(BaseAgent):
    """Base class for agents that use LLMs.

    Provides common LLM functionality like prompt formatting,
    structured output parsing, and retry logic.
    """

    def __init__(self, name: str, model_name: str = "qwen2.5:7b"):
        """Initialize LLM agent.

        Args:
            name: Agent name
            model_name: Ollama model to use
        """
        super().__init__(name)
        self.model_name = model_name

    async def _call_llm(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
    ) -> str:
        """Call Ollama LLM with prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Sampling temperature (0.0 = deterministic)

        Returns:
            LLM response text
        """
        import ollama

        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        self.logger.debug(f"Calling {self.model_name} with {len(messages)} messages")

        response = await ollama.AsyncClient().chat(
            model=self.model_name,
            messages=messages,
            options={"temperature": temperature},
        )

        return response["message"]["content"]

    async def _call_llm_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> dict[str, Any]:
        """Call LLM and parse JSON response.

        Args:
            prompt: User prompt (should ask for JSON)
            system_prompt: Optional system prompt

        Returns:
            Parsed JSON response

        Raises:
            ValueError: If response is not valid JSON
        """
        import json

        response_text = await self._call_llm(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.0,
        )

        # Try to extract JSON from response (sometimes LLMs add extra text)
        try:
            # First try direct parse
            return json.loads(response_text)
        except json.JSONDecodeError:
            # Try to find JSON in response
            import re

            json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                raise ValueError(f"No valid JSON found in response: {response_text}")
