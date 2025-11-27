"""Coordinator Agent - Orchestrates the multi-agent workflow.

This agent manages the overall workflow, routing between Parser and Matcher agents,
handling errors, managing retries, and aggregating the final output.
"""

import logging
from typing import Literal

from src.infrastructure.llm.agents.base import BaseAgent
from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


class CoordinatorAgent(BaseAgent):
    """Agent that coordinates the workflow between Parser and Matcher.

    Responsibilities:
    - Route to appropriate agent based on state
    - Handle errors and decide on retries
    - Manage workflow status
    - Aggregate final output
    """

    def __init__(self, max_retries: int = 3):
        """Initialize coordinator agent.

        Args:
            max_retries: Maximum number of retries per agent
        """
        super().__init__("coordinator")
        self.max_retries = max_retries

    async def run(self, state: AgentState) -> AgentState:
        """Coordinate the workflow.

        This method is called by LangGraph to decide what to do next.

        Args:
            state: Current workflow state

        Returns:
            Updated state with routing decision
        """
        self._log_start(state)

        # Check if workflow is complete
        if self._is_complete(state):
            return self._finalize_workflow(state)

        # Check if we should retry
        if self._should_retry(state):
            return self._prepare_retry(state)

        # Check if workflow has failed
        if self._has_failed(state):
            return self._fail_workflow(state)

        # Route to next agent
        return self._route_next(state)

    def _is_complete(self, state: AgentState) -> bool:
        """Check if workflow is complete.

        Args:
            state: Current workflow state

        Returns:
            True if workflow is complete
        """
        # Complete if we have match result and no errors
        return (
            state.get("match_result") is not None
            and state.get("match_error") is None
            and state.get("parse_error") is None
        )

    def _should_retry(self, state: AgentState) -> bool:
        """Check if we should retry a failed agent.

        Args:
            state: Current workflow state

        Returns:
            True if we should retry
        """
        retry_count = state.get("retry_count", 0)
        has_error = state.get("parse_error") is not None or state.get("match_error") is not None

        return has_error and retry_count < self.max_retries

    def _has_failed(self, state: AgentState) -> bool:
        """Check if workflow has failed (exceeded retries).

        Args:
            state: Current workflow state

        Returns:
            True if workflow has failed
        """
        retry_count = state.get("retry_count", 0)
        has_error = state.get("parse_error") is not None or state.get("match_error") is not None

        return has_error and retry_count >= self.max_retries

    def _finalize_workflow(self, state: AgentState) -> AgentState:
        """Finalize successful workflow.

        Args:
            state: Current workflow state

        Returns:
            Updated state with final output
        """
        self._log_success("Workflow completed successfully")

        # Aggregate final output
        final_output = {
            "parsed_job": state.get("parsed_job_data"),
            "match_result": state.get("match_result"),
            "parser_confidence": state.get("parser_confidence"),
        }

        return self._update_state(
            state,
            {
                "workflow_status": "completed",
                "final_output": final_output,
            },
        )

    def _prepare_retry(self, state: AgentState) -> AgentState:
        """Prepare state for retry.

        Args:
            state: Current workflow state

        Returns:
            Updated state with incremented retry count
        """
        retry_count = state.get("retry_count", 0) + 1
        self.logger.warning(f"Retrying workflow (attempt {retry_count}/{self.max_retries})")

        # Clear errors to allow retry
        updates = {
            "retry_count": retry_count,
            "workflow_status": "retrying",
        }

        # Clear specific error based on what failed
        if state.get("parse_error"):
            updates["parse_error"] = None
        if state.get("match_error"):
            updates["match_error"] = None

        return self._update_state(state, updates)

    def _fail_workflow(self, state: AgentState) -> AgentState:
        """Mark workflow as failed.

        Args:
            state: Current workflow state

        Returns:
            Updated state marked as failed
        """
        self._log_error(Exception("Workflow failed after maximum retries"))

        # Aggregate error information
        errors = []
        if state.get("parse_error"):
            errors.append(f"Parser: {state['parse_error']}")
        if state.get("match_error"):
            errors.append(f"Matcher: {state['match_error']}")

        final_output = {
            "status": "failed",
            "errors": errors,
            "retry_count": state.get("retry_count", 0),
        }

        return self._update_state(
            state,
            {
                "workflow_status": "failed",
                "final_output": final_output,
            },
        )

    def _route_next(self, state: AgentState) -> AgentState:
        """Route to next agent based on current state.

        Args:
            state: Current workflow state

        Returns:
            Updated state with routing information
        """
        # If no parsed data yet, route to parser
        if state.get("parsed_job_data") is None:
            self.logger.info("Routing to Parser Agent")
            return self._update_state(state, {"workflow_status": "parsing"})

        # If parsed but no match yet, route to matcher
        if state.get("match_result") is None:
            self.logger.info("Routing to Matcher Agent")
            return self._update_state(state, {"workflow_status": "matching"})

        # This shouldn't happen, but handle gracefully
        self.logger.warning("Unexpected state in routing")
        return self._update_state(state, {"workflow_status": "pending"})

    def should_continue(
        self, state: AgentState
    ) -> Literal["parser", "matcher", "end"]:
        """Decision function for LangGraph conditional edges.

        This is called by LangGraph to decide which agent to route to next.

        Args:
            state: Current workflow state

        Returns:
            Next node to route to: "parser", "matcher", or "end"
        """
        # Check for completion or failure
        if state.get("workflow_status") in ["completed", "failed"]:
            return "end"

        # Check if we have parse error and should retry parser
        if state.get("parse_error") and state.get("workflow_status") == "retrying":
            return "parser"

        # Check if we have match error and should retry matcher
        if state.get("match_error") and state.get("workflow_status") == "retrying":
            return "matcher"

        # Route based on what we have
        if state.get("parsed_job_data") is None:
            return "parser"
        elif state.get("match_result") is None:
            return "matcher"
        else:
            return "end"
