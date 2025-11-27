"""Ashby board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class AshbyDetector(BoardDetector):
    """Detector for Ashby job boards."""

    @property
    def board_type(self) -> str:
        return "ashby"

    def can_detect(self, url: str) -> bool:
        return "ashbyhq.com" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)

        if "jobs.ashbyhq.com" in parsed.netloc:
            # https://jobs.ashbyhq.com/company
            parts = parsed.path.split("/")
            return parts[1] if len(parts) > 1 else None
        else:
            # https://company.ashbyhq.com
            return parsed.netloc.split(".")[0]
