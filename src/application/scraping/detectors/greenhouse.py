"""Greenhouse board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class GreenhouseDetector(BoardDetector):
    """Detector for Greenhouse job boards."""

    @property
    def board_type(self) -> str:
        return "greenhouse"

    def can_detect(self, url: str) -> bool:
        return "greenhouse.io" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)

        if "boards.greenhouse.io" in parsed.netloc:
            # https://boards.greenhouse.io/company
            parts = parsed.path.split("/")
            return parts[1] if len(parts) > 1 else None
        else:
            # https://company.greenhouse.io
            return parsed.netloc.split(".")[0]
