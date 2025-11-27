"""Recruitee board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class RecruiteeDetector(BoardDetector):
    """Detector for Recruitee job boards."""

    @property
    def board_type(self) -> str:
        return "recruitee"

    def can_detect(self, url: str) -> bool:
        return "recruitee.com" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)
        # https://company.recruitee.com
        return parsed.netloc.split(".")[0]
