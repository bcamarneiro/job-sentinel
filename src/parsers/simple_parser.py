"""Simple keyword-based parser for MVP phase."""

import re
from typing import Optional


class SimpleParser:
    """Simple parser for extracting structured data from job descriptions."""

    # Common tech keywords to extract
    TECH_KEYWORDS = {
        "frontend": [
            "react",
            "vue",
            "angular",
            "svelte",
            "typescript",
            "javascript",
            "html",
            "css",
            "tailwind",
            "next.js",
            "nuxt",
            "webpack",
            "vite",
            "lit",
            "web components",
            "micro-frontend",
            "microfrontend",
        ],
        "backend": [
            "node.js",
            "python",
            "java",
            "go",
            "rust",
            "php",
            "ruby",
            "django",
            "flask",
            "fastapi",
            "express",
            "spring boot",
        ],
        "database": [
            "postgresql",
            "mysql",
            "mongodb",
            "redis",
            "elasticsearch",
            "dynamodb",
        ],
        "devops": [
            "docker",
            "kubernetes",
            "aws",
            "azure",
            "gcp",
            "terraform",
            "ci/cd",
            "jenkins",
            "github actions",
        ],
        "testing": ["jest", "cypress", "playwright", "selenium", "pytest", "junit"],
    }

    SENIORITY_PATTERNS = {
        "senior": r"\b(senior|sr\.?|lead)\b",
        "mid": r"\b(mid-?level|intermediate)\b",
        "junior": r"\b(junior|jr\.?|entry-?level)\b",
        "principal": r"\b(principal|staff)\b",
    }

    def extract_tech_stack(self, text: str) -> list[str]:
        """Extract technology stack from job description.

        Args:
            text: Job description text

        Returns:
            List of identified technologies
        """
        if not text:
            return []

        text_lower = text.lower()
        found_tech = []

        for category, keywords in self.TECH_KEYWORDS.items():
            for keyword in keywords:
                # Look for whole word matches
                pattern = r"\b" + re.escape(keyword.lower()) + r"\b"
                if re.search(pattern, text_lower):
                    found_tech.append(keyword)

        return list(set(found_tech))

    def extract_seniority(self, title: str, description: str) -> Optional[str]:
        """Extract seniority level from title and description.

        Args:
            title: Job title
            description: Job description

        Returns:
            Seniority level or None
        """
        text = f"{title} {description}".lower()

        for level, pattern in self.SENIORITY_PATTERNS.items():
            if re.search(pattern, text, re.IGNORECASE):
                return level

        return None

    def extract_salary_range(self, text: str) -> tuple[Optional[float], Optional[float], Optional[str]]:
        """Extract salary range from text.

        Args:
            text: Job description text

        Returns:
            Tuple of (min_salary, max_salary, currency)
        """
        if not text:
            return None, None, None

        # Pattern for salary ranges like "$100,000 - $150,000" or "€60k-80k"
        patterns = [
            r"([€$£])(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*-\s*([€$£])?(\d{1,3}(?:,\d{3})*(?:\.\d+)?)",
            r"(\d{1,3})k?\s*-\s*(\d{1,3})k\s*([€$£])",
        ]

        currency_map = {"$": "USD", "€": "EUR", "£": "GBP"}

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) == 4:  # Full currency + amount format
                    currency = currency_map.get(groups[0], "USD")
                    min_salary = float(groups[1].replace(",", ""))
                    max_salary = float(groups[3].replace(",", ""))
                    return min_salary, max_salary, currency

        return None, None, None

    def extract_experience_years(self, text: str) -> Optional[int]:
        """Extract years of experience requirement.

        Args:
            text: Job description text

        Returns:
            Years of experience or None
        """
        if not text:
            return None

        # Pattern for "5+ years" or "3-5 years"
        patterns = [
            r"(\d+)\+?\s*years?\s+(?:of\s+)?experience",
            r"(\d+)-(\d+)\s*years?\s+(?:of\s+)?experience",
        ]

        for pattern in patterns:
            match = re.search(pattern, text.lower())
            if match:
                return int(match.group(1))

        return None

    def is_remote_friendly(self, text: str) -> bool:
        """Check if job is remote-friendly.

        Args:
            text: Job description text

        Returns:
            True if remote-friendly
        """
        if not text:
            return False

        text_lower = text.lower()
        remote_keywords = [
            "remote",
            "work from home",
            "wfh",
            "distributed",
            "anywhere",
        ]

        return any(keyword in text_lower for keyword in remote_keywords)
