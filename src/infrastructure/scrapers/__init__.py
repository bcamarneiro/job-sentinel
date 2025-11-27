"""Web scraping implementations for various ATS platforms."""

from .ashby import AshbyScraper
from .bamboohr import BambooHRScraper
from .base import BaseScraper, JobData
from .browser_pool import BrowserPool, get_browser_pool
from .generic import GenericPlaywrightScraper
from .greenhouse import GreenhouseScraper
from .lever import LeverScraper
from .llm_playwright import LLMPlaywrightScraper
from .recruitee import RecruiteeScraper
from .remoteok import RemoteOKScraper
from .weworkremotely import WeWorkRemotelyScraper
from .workable import WorkableScraper

__all__ = [
    "BaseScraper",
    "JobData",
    "BrowserPool",
    "get_browser_pool",
    "AshbyScraper",
    "BambooHRScraper",
    "GenericPlaywrightScraper",
    "GreenhouseScraper",
    "LeverScraper",
    "LLMPlaywrightScraper",
    "RecruiteeScraper",
    "RemoteOKScraper",
    "WeWorkRemotelyScraper",
    "WorkableScraper",
]
