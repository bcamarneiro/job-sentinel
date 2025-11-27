"""Board detection result caching with TTL-based invalidation."""

import time
from threading import Lock
from typing import Optional, Tuple


class BoardDetectionCache:
    """Thread-safe cache for board detection results with TTL-based expiration.

    This cache stores board detection results (board_type, board_identifier)
    keyed by URL to avoid redundant HTTP requests and HTML parsing.

    Features:
    - Thread-safe operations with locks
    - TTL-based expiration (default: 24 hours)
    - Automatic cleanup of expired entries
    - Memory-efficient storage

    Example:
        >>> cache = BoardDetectionCache(ttl_seconds=86400)  # 24 hours
        >>> cache.set("https://example.com/jobs", "greenhouse", "example")
        >>> board_type, identifier = cache.get("https://example.com/jobs")
        >>> print(f"{board_type}: {identifier}")
        greenhouse: example
    """

    def __init__(self, ttl_seconds: int = 86400):
        """Initialize board detection cache.

        Args:
            ttl_seconds: Time-to-live for cache entries in seconds (default: 24 hours)
        """
        self._cache: dict[str, Tuple[Optional[str], Optional[str], float]] = {}
        self._lock = Lock()
        self.ttl_seconds = ttl_seconds

    def get(self, url: str) -> Optional[Tuple[Optional[str], Optional[str]]]:
        """Get cached board detection result for a URL.

        Args:
            url: URL to look up

        Returns:
            Tuple of (board_type, board_identifier) if cached and not expired,
            None if not cached or expired
        """
        with self._lock:
            if url not in self._cache:
                return None

            board_type, board_identifier, timestamp = self._cache[url]
            current_time = time.time()

            # Check if entry has expired
            if current_time - timestamp > self.ttl_seconds:
                # Remove expired entry
                del self._cache[url]
                return None

            return board_type, board_identifier

    def set(self, url: str, board_type: Optional[str], board_identifier: Optional[str]) -> None:
        """Cache board detection result for a URL.

        Args:
            url: URL to cache result for
            board_type: Detected board type (e.g., "greenhouse", "lever")
            board_identifier: Detected board identifier (e.g., company slug)
        """
        with self._lock:
            current_time = time.time()
            self._cache[url] = (board_type, board_identifier, current_time)

    def invalidate(self, url: str) -> None:
        """Invalidate (remove) cache entry for a specific URL.

        Args:
            url: URL to invalidate
        """
        with self._lock:
            if url in self._cache:
                del self._cache[url]

    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()

    def cleanup_expired(self) -> int:
        """Remove all expired cache entries.

        Returns:
            Number of entries removed
        """
        with self._lock:
            current_time = time.time()
            expired_keys = [
                url
                for url, (_, _, timestamp) in self._cache.items()
                if current_time - timestamp > self.ttl_seconds
            ]

            for key in expired_keys:
                del self._cache[key]

            return len(expired_keys)

    def size(self) -> int:
        """Get current cache size (number of entries).

        Returns:
            Number of cached entries
        """
        with self._lock:
            return len(self._cache)

    def stats(self) -> dict:
        """Get cache statistics.

        Returns:
            Dictionary with cache statistics:
            - size: Number of cached entries
            - ttl_seconds: TTL in seconds
        """
        with self._lock:
            return {
                "size": len(self._cache),
                "ttl_seconds": self.ttl_seconds,
            }
