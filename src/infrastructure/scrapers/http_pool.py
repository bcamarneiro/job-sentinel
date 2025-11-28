"""Shared HTTP client pool for scrapers.

Provides a singleton httpx.Client instance that can be reused across multiple
scraper instances, reducing connection overhead and improving performance.
"""

import threading
from typing import Optional

import httpx

from src.config import settings


class HTTPClientPool:
    """Singleton pool for reusable HTTP clients.

    Benefits:
    - Connection reuse: Keep-alive connections reduce TCP handshake overhead
    - Resource efficiency: Single client instead of one per scraper
    - Thread-safe: Can be used from multiple threads
    """

    _instance: Optional["HTTPClientPool"] = None
    _lock = threading.Lock()

    def __new__(cls):
        """Ensure only one instance exists (singleton pattern)."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the HTTP client pool."""
        if self._initialized:
            return

        # Create a shared HTTP client with connection pooling
        self._client = httpx.Client(
            headers={
                "User-Agent": settings.user_agent,
            },
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
            # Connection pool limits
            limits=httpx.Limits(
                max_connections=100,  # Total connections
                max_keepalive_connections=20,  # Persistent connections
                keepalive_expiry=30.0,  # Keep connections alive for 30s
            ),
        )
        self._initialized = True

    @property
    def client(self) -> httpx.Client:
        """Get the shared HTTP client.

        Returns:
            Shared httpx.Client instance with connection pooling
        """
        return self._client

    def close(self):
        """Close the HTTP client and cleanup resources."""
        if hasattr(self, "_client"):
            self._client.close()


# Global function to get the pool
_pool: Optional[HTTPClientPool] = None


def get_http_pool() -> HTTPClientPool:
    """Get or create the global HTTP client pool.

    Returns:
        Singleton HTTPClientPool instance
    """
    global _pool
    if _pool is None:
        _pool = HTTPClientPool()
    return _pool
