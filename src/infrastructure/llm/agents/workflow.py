"""LangGraph workflow definition for multi-agent job matching system.

This module defines the graph structure that connects Parser, Matcher, and
Coordinator agents into a cohesive workflow.
"""

import logging
from typing import Any

from langgraph.graph import StateGraph, END

from src.infrastructure.llm.agents.coordinator import CoordinatorAgent
from src.infrastructure.llm.agents.matcher import MatcherAgent
from src.infrastructure.llm.agents.parser import ParserAgent
from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


def create_workflow(
    parser_model: str = "qwen2.5:7b",
    matcher_model: str = "qwen2.5:7b",
    max_retries: int = 3,
) -> StateGraph:
    """Create the LangGraph workflow.

    The workflow structure:
    1. Start → Coordinator
    2. Coordinator decides → Parser or Matcher or END
    3. Parser → Coordinator
    4. Matcher → Coordinator
    5. Coordinator → END (when complete/failed)

    Args:
        parser_model: Ollama model for parser
        matcher_model: Ollama model for matcher
        max_retries: Maximum retries per agent

    Returns:
        Compiled LangGraph workflow
    """
    # Initialize agents
    coordinator = CoordinatorAgent(max_retries=max_retries)
    parser = ParserAgent(model_name=parser_model)
    matcher = MatcherAgent(model_name=matcher_model)

    # Create graph
    workflow = StateGraph(AgentState)

    # Add nodes (agents)
    workflow.add_node("coordinator", coordinator.run)
    workflow.add_node("parser", parser.run)
    workflow.add_node("matcher", matcher.run)

    # Set entry point
    workflow.set_entry_point("coordinator")

    # Add conditional edges from coordinator
    workflow.add_conditional_edges(
        "coordinator",
        coordinator.should_continue,
        {
            "parser": "parser",
            "matcher": "matcher",
            "end": END,
        },
    )

    # After parser, go back to coordinator
    workflow.add_edge("parser", "coordinator")

    # After matcher, go back to coordinator
    workflow.add_edge("matcher", "coordinator")

    # Compile graph
    app = workflow.compile()

    logger.info("✅ LangGraph workflow created successfully")
    return app


async def run_workflow(
    raw_job_data: dict[str, Any],
    parser_model: str = "qwen2.5:7b",
    matcher_model: str = "qwen2.5:7b",
    max_retries: int = 3,
) -> dict[str, Any]:
    """Run the complete workflow on a job posting.

    This is a convenience function that creates the workflow and runs it.

    Args:
        raw_job_data: Raw job data from scraper
        parser_model: Ollama model for parser
        matcher_model: Ollama model for matcher
        max_retries: Maximum retries per agent

    Returns:
        Final workflow output with parsed job and match result

    Example:
        >>> raw_job = {
        ...     "title": "Senior Frontend Developer",
        ...     "description": "We need a React expert...",
        ... }
        >>> result = await run_workflow(raw_job)
        >>> print(result["match_result"]["overall_score"])
        85.0
    """
    # Create workflow
    app = create_workflow(
        parser_model=parser_model,
        matcher_model=matcher_model,
        max_retries=max_retries,
    )

    # Create initial state
    initial_state: AgentState = {
        "job_url": None,
        "company_name": None,
        "job_id": None,
        "raw_job_data": raw_job_data,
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

    # Run workflow
    logger.info("🚀 Starting workflow")
    result = await app.ainvoke(initial_state)

    # Extract final output
    final_output = result.get("final_output", {})

    # Add workflow metadata
    final_output["workflow_status"] = result.get("workflow_status")
    final_output["retry_count"] = result.get("retry_count", 0)

    logger.info(f"✅ Workflow completed with status: {result.get('workflow_status')}")

    return final_output


def visualize_workflow(output_path: str = "workflow.png") -> None:
    """Generate a visualization of the workflow graph.

    Args:
        output_path: Path to save the visualization image

    Note:
        Requires graphviz to be installed:
        brew install graphviz  # macOS
        sudo apt install graphviz  # Linux
    """
    try:
        from IPython.display import Image, display

        app = create_workflow()
        display(Image(app.get_graph().draw_mermaid_png()))

        logger.info(f"Workflow visualization saved to {output_path}")
    except Exception as e:
        logger.warning(f"Could not generate visualization: {e}")
        logger.info("To generate visualization, install: pip install graphviz")
