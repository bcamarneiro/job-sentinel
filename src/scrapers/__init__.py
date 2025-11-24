"""Job board scrapers."""

from .base import BaseScraper, JobData
from .greenhouse import GreenhouseScraper

__all__ = ["BaseScraper", "JobData", "GreenhouseScraper"]
