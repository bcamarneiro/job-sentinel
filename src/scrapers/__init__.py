"""Job board scrapers."""

from .ashby import AshbyScraper
from .base import BaseScraper, CompanyData, JobData
from .bamboohr import BambooHRScraper
from .generic import GenericPlaywrightScraper
from .greenhouse import GreenhouseScraper
from .lever import LeverScraper
from .llm_playwright import LLMPlaywrightScraper
from .recruitee import RecruiteeScraper
from .remoteok import RemoteOKScraper
from .weworkremotely import WeWorkRemotelyScraper
from .workable import WorkableScraper

__all__ = [
    "AshbyScraper",
    "BaseScraper",
    "CompanyData",
    "JobData",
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
