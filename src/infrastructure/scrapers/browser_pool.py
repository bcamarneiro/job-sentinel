"""Browser pool for reusing Playwright browser instances across scraping tasks.

This pool eliminates the 2-3s browser startup overhead by reusing browser instances
across multiple companies during scraping operations.
"""

import logging
import threading
from contextlib import contextmanager
from typing import Optional

from playwright.sync_api import sync_playwright, Browser, BrowserContext, Playwright

logger = logging.getLogger(__name__)


class BrowserPool:
    """Thread-safe pool of Playwright browser instances."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern to ensure only one pool exists."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the browser pool."""
        if self._initialized:
            return

        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._contexts: list[BrowserContext] = []
        self._context_lock = threading.Lock()
        self._initialized = True
        logger.info("Browser pool initialized")

    def _ensure_browser(self):
        """Ensure browser is launched (lazy initialization)."""
        if self._browser is None:
            with self._lock:
                if self._browser is None:
                    logger.info("Launching Playwright browser for pool...")
                    self._playwright = sync_playwright().start()
                    self._browser = self._playwright.chromium.launch(
                        headless=True,
                        # Browser-level args for better performance
                        args=[
                            '--disable-dev-shm-usage',  # Overcome limited resource problems
                            '--disable-gpu',  # Not needed in headless
                            '--no-sandbox',  # Required for some environments
                        ]
                    )
                    logger.info("✓ Browser launched and ready for pooling")

    @contextmanager
    def get_context(self, user_agent: str = None, viewport: dict = None):
        """Get a browser context from the pool.

        Contexts are lightweight and cheap to create/destroy, while the browser
        instance is expensive. This provides isolation between scraping tasks
        while reusing the browser process.

        Args:
            user_agent: Optional user agent string
            viewport: Optional viewport configuration

        Yields:
            BrowserContext instance
        """
        self._ensure_browser()

        # Default configuration
        if user_agent is None:
            user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

        if viewport is None:
            viewport = {"width": 1920, "height": 1080}

        # Create new context (lightweight operation)
        context = self._browser.new_context(
            viewport=viewport,
            user_agent=user_agent,
        )

        try:
            logger.debug("Browser context acquired from pool")
            yield context
        finally:
            # Clean up context
            context.close()
            logger.debug("Browser context returned to pool")

    def close(self):
        """Close all browser resources."""
        with self._lock:
            if self._browser:
                logger.info("Closing browser pool...")
                self._browser.close()
                self._browser = None

            if self._playwright:
                self._playwright.stop()
                self._playwright = None

            self._contexts.clear()
            logger.info("✓ Browser pool closed")

    def __del__(self):
        """Cleanup on deletion."""
        self.close()


# Global instance
_browser_pool = BrowserPool()


def get_browser_pool() -> BrowserPool:
    """Get the global browser pool instance.

    Returns:
        BrowserPool singleton instance
    """
    return _browser_pool
