"""BambooHR board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class BambooHRDetector(BoardDetector):
    """Detector for BambooHR job boards."""

    @property
    def board_type(self) -> str:
        return "bamboohr"

    def can_detect(self, url: str) -> bool:
        return "bamboohr.com" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)
        # https://company.bamboohr.com/careers
        return parsed.netloc.split(".")[0]
