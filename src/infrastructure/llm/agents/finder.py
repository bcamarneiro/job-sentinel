"""Company Finder Agent - Finds careers page URLs for companies.

This agent:
1. Takes company names
2. Searches for their official website
3. Finds their careers/jobs page URL
4. Detects job board platform (Greenhouse, Lever, etc.)
5. Returns structured company information
"""

import logging
import re
from typing import Any, Optional

from src.infrastructure.llm.agents.base import LLMAgent
from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


class CompanyFinderAgent(LLMAgent):
    """Agent that finds careers page URLs for companies."""

    def __init__(self, model_name: str = "qwen2.5:7b"):
        """Initialize company finder agent.

        Args:
            model_name: Ollama model to use
        """
        super().__init__(name="company_finder", model_name=model_name)

    async def run(self, state: AgentState) -> AgentState:
        """Find careers page URLs for discovered companies.

        Expected state inputs:
            - discovered_companies: List of company dicts with names

        State outputs:
            - enriched_companies: Companies with URLs and metadata
            - finder_error: Error message if search fails

        Args:
            state: Current workflow state

        Returns:
            Updated state with enriched company data
        """
        self._log_start(state)

        try:
            companies = state.get("discovered_companies", [])
            if not companies:
                raise ValueError("No discovered_companies provided")

            # Enrich each company with URL and metadata
            enriched = []
            for company in companies:
                company_name = company.get("name")
                if not company_name:
                    continue

                try:
                    enriched_company = await self._find_company_info(company_name)
                    # Merge with original context
                    enriched_company["original_context"] = company.get("context", "")
                    enriched_company["discovery_confidence"] = company.get("confidence", "medium")
                    enriched.append(enriched_company)
                except Exception as e:
                    self.logger.warning(f"Failed to find info for {company_name}: {e}")
                    # Add company with minimal info
                    enriched.append({
                        "name": company_name,
                        "domain": None,
                        "careers_url": None,
                        "job_board_type": None,
                        "finder_error": str(e),
                        "original_context": company.get("context", ""),
                        "discovery_confidence": company.get("confidence", "medium"),
                    })

            self._log_success(f"Enriched {len(enriched)} companies")

            return self._update_state(
                state,
                {
                    "enriched_companies": enriched,
                    "finder_error": None,
                },
            )

        except Exception as e:
            return self._handle_error(state, e, "finder_error")

    async def _find_company_info(self, company_name: str) -> dict[str, Any]:
        """Find careers page URL and metadata for a company.

        Args:
            company_name: Name of company to search for

        Returns:
            Dictionary with company info
        """
        # Try to use Brave Search MCP if available
        try:
            import json
            from src.config import settings

            # Use Brave Search to find company website
            search_query = f"{company_name} careers jobs"

            # Call Brave Search through MCP
            # Note: This will use the brave-search MCP server if configured
            search_result = await self._search_company(search_query)

            if search_result:
                return search_result

        except Exception as e:
            self.logger.warning(f"Brave Search failed for {company_name}: {e}")

        # Fallback: Use LLM to generate best guess
        return await self._llm_guess_company_info(company_name)

    async def _search_company(self, query: str) -> Optional[dict[str, Any]]:
        """Search for company using Brave Search API.

        Args:
            query: Search query

        Returns:
            Company info dict or None
        """
        # This would integrate with Brave Search MCP
        # For now, return None to fall back to LLM
        return None

    async def _llm_guess_company_info(self, company_name: str) -> dict[str, Any]:
        """Use LLM to make educated guess about company info.

        Args:
            company_name: Company name

        Returns:
            Best guess company info
        """
        system_prompt = """You are an expert at finding company career pages.
Given a company name, provide your best guess for:
1. Company domain (e.g., stripe.com)
2. Careers page URL
3. Job board type (greenhouse, lever, workday, bamboohr, custom, or unknown)

Be conservative - if you're not confident, say unknown.

Output format:
{
    "name": "Official Company Name",
    "domain": "company.com",
    "careers_url": "https://company.com/careers",
    "job_board_type": "greenhouse",
    "confidence": "high/medium/low",
    "notes": "any relevant notes"
}"""

        prompt = f"""What is the careers page information for: {company_name}

Return a JSON object with the company information."""

        try:
            response = await self._call_llm_json(
                prompt=prompt,
                system_prompt=system_prompt,
            )

            # Validate response
            result = {
                "name": response.get("name", company_name),
                "domain": response.get("domain"),
                "careers_url": response.get("careers_url"),
                "job_board_type": response.get("job_board_type", "unknown"),
                "finder_confidence": response.get("confidence", "low"),
                "finder_notes": response.get("notes", "LLM-generated guess"),
            }

            # Detect job board type from URL if provided
            if result["careers_url"]:
                result["job_board_type"] = self._detect_job_board_type(result["careers_url"])

            return result

        except Exception as e:
            self.logger.error(f"LLM guess failed for {company_name}: {e}")
            # Return minimal info
            return {
                "name": company_name,
                "domain": None,
                "careers_url": None,
                "job_board_type": "unknown",
                "finder_confidence": "none",
                "finder_notes": f"All methods failed: {e}",
            }

    def _detect_job_board_type(self, url: str) -> str:
        """Detect job board platform from URL.

        Args:
            url: Careers page URL

        Returns:
            Job board type identifier
        """
        url_lower = url.lower()

        if "greenhouse.io" in url_lower or "boards.greenhouse.io" in url_lower:
            return "greenhouse"
        elif "lever.co" in url_lower or "jobs.lever.co" in url_lower:
            return "lever"
        elif "workday.com" in url_lower or "myworkdayjobs.com" in url_lower:
            return "workday"
        elif "bamboohr.com" in url_lower:
            return "bamboohr"
        elif "ashbyhq.com" in url_lower:
            return "ashby"
        elif "jobvite.com" in url_lower:
            return "jobvite"
        elif "smartrecruiters.com" in url_lower:
            return "smartrecruiters"
        elif "breezy.hr" in url_lower:
            return "breezy"
        elif "/careers" in url_lower or "/jobs" in url_lower:
            return "custom"
        else:
            return "unknown"
