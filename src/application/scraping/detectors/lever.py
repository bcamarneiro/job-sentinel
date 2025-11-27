"""Lever board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class LeverDetector(BoardDetector):
    """Detector for Lever job boards."""

    @property
    def board_type(self) -> str:
        return "lever"

    def can_detect(self, url: str) -> bool:
        return "lever.co" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)

        if "jobs.lever.co" in parsed.netloc:
            # https://jobs.lever.co/company
            parts = parsed.path.split("/")
            return parts[1] if len(parts) > 1 else None
        else:
            # https://company.lever.co
            return parsed.netloc.split(".")[0]
