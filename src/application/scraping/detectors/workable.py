"""Workable board detector."""

from typing import Optional
from urllib.parse import urlparse

from .base import BoardDetector


class WorkableDetector(BoardDetector):
    """Detector for Workable job boards."""

    @property
    def board_type(self) -> str:
        return "workable"

    def can_detect(self, url: str) -> bool:
        return "workable.com" in url.lower()

    def extract_identifier(self, url: str) -> Optional[str]:
        parsed = urlparse(url)

        if "apply.workable.com" in parsed.netloc:
            # https://apply.workable.com/company
            parts = parsed.path.split("/")
            return parts[1] if len(parts) > 1 else None
        else:
            # https://company.workable.com
            return parsed.netloc.split(".")[0]
