"""Company Intelligence Agent - Gathers and analyzes company information.

This agent scrapes company websites, engineering blogs, and other sources
to extract intelligence like tech stack, culture, size, and funding stage.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from src.infrastructure.llm.agents.base import LLMAgent
from src.infrastructure.llm.agents.state import AgentState

logger = logging.getLogger(__name__)


class CompanyIntelligenceAgent(LLMAgent):
    """Agent that gathers intelligence about companies.

    Extracts:
    - Tech stack (from engineering blog, job postings, website)
    - Engineering culture notes
    - Company size estimation
    - Funding stage and amount
    - Engineering blog information
    """

    def __init__(self, model_name: str = "qwen2.5:7b"):
        """Initialize company intelligence agent.

        Args:
            model_name: Ollama model to use for analysis
        """
        super().__init__("company_intel", model_name)
        self.prompts_dir = Path(__file__).parent / "prompts"
        self.timeout = 10.0

    async def run(self, state: AgentState) -> AgentState:
        """Gather intelligence about a company.

        Args:
            state: Current workflow state with company_data

        Returns:
            Updated state with company_intelligence
        """
        self._log_start(state)

        try:
            # Get company data
            company_data = state.get("company_data")
            if not company_data:
                raise ValueError("No company_data in state")

            website = company_data.get("website")
            if not website:
                self._log_success("No website provided, skipping intelligence gathering")
                return self._update_state(
                    state,
                    {
                        "company_intelligence": {},
                        "intel_error": None,
                    },
                )

            # Gather intelligence
            intelligence = await self._gather_intelligence(website, company_data)

            self._log_success(
                f"Gathered intelligence: {len(intelligence.get('tech_stack', []))} technologies, "
                f"{'blog found' if intelligence.get('engineering_blog_url') else 'no blog'}"
            )

            return self._update_state(
                state,
                {
                    "company_intelligence": intelligence,
                    "intel_error": None,
                },
            )

        except Exception as e:
            return self._handle_error(state, e, "intel_error")

    async def _gather_intelligence(
        self, website: str, company_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Gather intelligence from company website and other sources.

        Args:
            website: Company website URL
            company_data: Existing company data

        Returns:
            Dictionary with intelligence data
        """
        intelligence = {}

        # Try to scrape website
        try:
            website_content = await self._fetch_website(website)
            website_analysis = await self._analyze_website(website_content)
            intelligence.update(website_analysis)
        except Exception as e:
            self.logger.warning(f"Failed to analyze website: {e}")

        # Try to find and analyze engineering blog
        try:
            blog_url = await self._find_engineering_blog(website)
            if blog_url:
                intelligence["engineering_blog_url"] = blog_url
                blog_content = await self._fetch_website(blog_url)
                blog_analysis = await self._analyze_blog(blog_content)
                intelligence.update(blog_analysis)
        except Exception as e:
            self.logger.warning(f"Failed to analyze blog: {e}")

        # Add timestamp
        intelligence["last_updated"] = datetime.utcnow().isoformat()

        return intelligence

    async def _fetch_website(self, url: str) -> str:
        """Fetch website content.

        Args:
            url: Website URL

        Returns:
            HTML content

        Raises:
            httpx.HTTPError: If request fails
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, follow_redirects=True)
            response.raise_for_status()
            return response.text

    async def _analyze_website(self, html_content: str) -> dict[str, Any]:
        """Analyze website content using LLM.

        Args:
            html_content: HTML content of website

        Returns:
            Analysis results
        """
        # Parse HTML
        soup = BeautifulSoup(html_content, "html.parser")

        # Remove script and style elements
        for element in soup(["script", "style", "nav", "footer"]):
            element.decompose()

        # Get text content (limit to first 5000 chars for LLM)
        text_content = soup.get_text(separator="\n", strip=True)[:5000]

        # Prompt LLM to analyze
        prompt = f"""Analyze this company website content and extract:
1. Tech stack (list of technologies mentioned, e.g., Python, React, PostgreSQL)
2. Company size estimation (startup <50, small 50-200, medium 200-1000, large >1000)
3. Funding stage (seed, series A-F, public, bootstrapped, unknown)
4. Engineering culture notes (any mentions of practices, values, work style)

Website content:
{text_content}

Respond in JSON format:
{{
    "tech_stack": ["Python", "React", ...],
    "company_size_estimate": "medium",
    "funding_stage": "series B",
    "engineering_culture_notes": "Brief notes about engineering culture"
}}"""

        result = await self._call_llm_json(
            prompt=prompt,
            system_prompt="You are an expert at analyzing company websites. Extract structured data accurately.",
        )

        return result

    async def _find_engineering_blog(self, website: str) -> Optional[str]:
        """Try to find company engineering blog.

        Args:
            website: Company website URL

        Returns:
            Engineering blog URL if found, None otherwise
        """
        # Common engineering blog paths
        common_paths = [
            "/blog",
            "/engineering",
            "/tech-blog",
            "/developers",
            "/dev-blog",
            "/engineering-blog",
        ]

        base_url = website.rstrip("/")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for path in common_paths:
                try:
                    blog_url = f"{base_url}{path}"
                    response = await client.head(blog_url, follow_redirects=True)
                    if response.status_code == 200:
                        self.logger.info(f"Found potential blog at: {blog_url}")
                        return str(response.url)  # Use final URL after redirects
                except Exception:
                    continue

        return None

    async def _analyze_blog(self, html_content: str) -> dict[str, Any]:
        """Analyze engineering blog content.

        Args:
            html_content: HTML content of blog

        Returns:
            Analysis results
        """
        # Parse HTML
        soup = BeautifulSoup(html_content, "html.parser")

        # Remove script and style elements
        for element in soup(["script", "style", "nav", "footer"]):
            element.decompose()

        # Get text content (limit to first 3000 chars)
        text_content = soup.get_text(separator="\n", strip=True)[:3000]

        # Prompt LLM to analyze blog
        prompt = f"""Analyze this engineering blog content and extract:
1. Additional tech stack mentions (technologies, tools, frameworks)
2. Engineering practices mentioned (CI/CD, testing, code review, etc.)
3. Technical challenges discussed
4. Last blog update date (if visible in content)

Blog content:
{text_content}

Respond in JSON format:
{{
    "tech_stack": ["Additional", "technologies"],
    "engineering_practices": ["CI/CD", "code review", ...],
    "blog_last_updated": "2024-01-15" or null
}}"""

        result = await self._call_llm_json(
            prompt=prompt,
            system_prompt="You are an expert at analyzing engineering blogs. Extract technical details.",
        )

        # Merge tech stack with engineering culture notes
        tech_stack = result.get("tech_stack", [])
        practices = result.get("engineering_practices", [])

        return {
            "tech_stack_from_blog": tech_stack,
            "engineering_practices": practices,
            "blog_last_updated": result.get("blog_last_updated"),
        }


async def gather_company_intelligence(
    company_id: int,
    website: str,
    model_name: str = "qwen2.5:7b",
) -> dict[str, Any]:
    """Convenience function to gather company intelligence.

    Args:
        company_id: Database ID of company
        website: Company website URL
        model_name: Ollama model to use

    Returns:
        Intelligence data dictionary
    """
    agent = CompanyIntelligenceAgent(model_name=model_name)

    state: AgentState = {
        "company_data": {
            "id": company_id,
            "website": website,
        },
        "workflow_status": "in_progress",
        "retry_count": 0,
    }

    result_state = await agent.run(state)

    if result_state.get("intel_error"):
        raise RuntimeError(f"Intelligence gathering failed: {result_state['intel_error']}")

    return result_state.get("company_intelligence", {})
