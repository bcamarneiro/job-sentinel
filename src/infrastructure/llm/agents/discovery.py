"""Company Discovery Agent - Extracts company names from unstructured text.

This agent uses an LLM to:
1. Read unstructured text (LinkedIn posts, articles, etc.)
2. Extract company names mentioned in the text
3. Clean and normalize company names
4. Return a list of companies to investigate
"""

import logging
from typing import Any

from src.infrastructure.llm.agents.base import LLMAgent
from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


class CompanyDiscoveryAgent(LLMAgent):
    """Agent that extracts company names from unstructured text."""

    def __init__(self, model_name: str = "qwen2.5:7b"):
        """Initialize company discovery agent.

        Args:
            model_name: Ollama model to use for extraction
        """
        super().__init__(name="company_discovery", model_name=model_name)

    async def run(self, state: AgentState) -> AgentState:
        """Extract company names from input text.

        Expected state inputs:
            - input_text: Unstructured text containing company mentions

        State outputs:
            - discovered_companies: List of extracted company names
            - discovery_error: Error message if extraction fails

        Args:
            state: Current workflow state

        Returns:
            Updated state with discovered companies
        """
        self._log_start(state)

        try:
            input_text = state.get("input_text", "")
            if not input_text:
                raise ValueError("No input_text provided")

            # Extract companies using LLM
            companies = await self._extract_companies(input_text)

            self._log_success(f"Extracted {len(companies)} companies")

            return self._update_state(
                state,
                {
                    "discovered_companies": companies,
                    "discovery_error": None,
                },
            )

        except Exception as e:
            return self._handle_error(state, e, "discovery_error")

    async def _extract_companies(self, text: str) -> list[dict[str, Any]]:
        """Extract company names from text using LLM.

        Args:
            text: Input text to analyze

        Returns:
            List of company dictionaries with name and context
        """
        system_prompt = """You are an expert at extracting company names from text.
Your job is to identify all company names mentioned in the input text.

Rules:
1. Extract only real company names, not generic terms like "startup" or "company"
2. Use the official company name (e.g., "Stripe" not "stripe.com")
3. Include context about why the company was mentioned if available
4. Ignore personal names, locations, or non-company entities
5. Return a JSON array of companies

Output format:
{
    "companies": [
        {
            "name": "Company Name",
            "context": "brief context from text",
            "confidence": "high/medium/low"
        }
    ]
}"""

        prompt = f"""Extract all company names from this text:

{text}

Return a JSON object with the companies array."""

        try:
            response = await self._call_llm_json(
                prompt=prompt,
                system_prompt=system_prompt,
            )

            companies = response.get("companies", [])

            # Validate and clean
            cleaned_companies = []
            for company in companies:
                if isinstance(company, dict) and "name" in company:
                    cleaned_companies.append({
                        "name": company["name"].strip(),
                        "context": company.get("context", "").strip(),
                        "confidence": company.get("confidence", "medium"),
                    })

            self.logger.info(f"Extracted {len(cleaned_companies)} companies")
            return cleaned_companies

        except Exception as e:
            self.logger.error(f"Failed to extract companies: {e}")
            raise ValueError(f"Company extraction failed: {e}")
