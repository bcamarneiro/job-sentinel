"""Job board scrapers."""

from .base import BaseScraper, CompanyData, JobData
from .bamboohr import BambooHRScraper
from .generic import GenericPlaywrightScraper
from .greenhouse import GreenhouseScraper
from .lever import LeverScraper
from .llm_playwright import LLMPlaywrightScraper
from .remoteok import RemoteOKScraper
from .weworkremotely import WeWorkRemotelyScraper
from .workable import WorkableScraper

__all__ = [
    "BaseScraper",
    "CompanyData",
    "JobData",
    "BambooHRScraper",
    "GenericPlaywrightScraper",
    "GreenhouseScraper",
    "LeverScraper",
    "LLMPlaywrightScraper",
    "RemoteOKScraper",
    "WeWorkRemotelyScraper",
    "WorkableScraper",
]
