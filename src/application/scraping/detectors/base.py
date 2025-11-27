"""Base class for board detection strategies."""

import logging
from abc import ABC, abstractmethod
from typing import Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class BoardDetector(ABC):
    """Abstract base class for board detection strategies."""

    # Invalid identifier patterns that indicate error pages
    INVALID_IDENTIFIERS = {
        "oops",
        "404",
        "error",
        "not-found",
        "notfound",
        "page-not-found",
        "unavailable",
        "maintenance",
    }

    @property
    @abstractmethod
    def board_type(self) -> str:
        """Return the board type identifier (e.g., 'greenhouse', 'lever')."""
        pass

    @abstractmethod
    def can_detect(self, url: str) -> bool:
        """Check if this detector can handle the given URL.

        Args:
            url: URL to check

        Returns:
            True if this detector can parse this URL
        """
        pass

    @abstractmethod
    def extract_identifier(self, url: str) -> Optional[str]:
        """Extract the board identifier from the URL.

        Args:
            url: URL to parse

        Returns:
            Board identifier or None if extraction fails
        """
        pass

    def detect(self, url: str) -> Tuple[Optional[str], Optional[str]]:
        """Detect board type and identifier from URL.

        Args:
            url: URL to analyze

        Returns:
            Tuple of (board_type, board_identifier) or (None, None)
        """
        if not self.can_detect(url):
            return None, None

        identifier = self.extract_identifier(url)

        if not self._is_valid_identifier(identifier):
            logger.warning(
                f"Invalid {self.board_type} identifier detected: {identifier} "
                f"(likely error page)"
            )
            return None, None

        return self.board_type, identifier

    def _is_valid_identifier(self, identifier: Optional[str]) -> bool:
        """Check if an identifier is valid (not an error page pattern).

        Args:
            identifier: Board identifier to validate

        Returns:
            True if valid, False if it matches error page patterns
        """
        if not identifier:
            return False

        identifier_lower = identifier.lower()

        # Check against invalid patterns
        if identifier_lower in self.INVALID_IDENTIFIERS:
            return False

        # Check if it contains invalid patterns
        for invalid in self.INVALID_IDENTIFIERS:
            if invalid in identifier_lower:
                return False

        return True
