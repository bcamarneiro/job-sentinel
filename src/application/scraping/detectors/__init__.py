"""Board detection strategies for various ATS platforms."""

from .base import BoardDetector
from .greenhouse import GreenhouseDetector
from .lever import LeverDetector
from .workable import WorkableDetector
from .bamboohr import BambooHRDetector
from .ashby import AshbyDetector
from .recruitee import RecruiteeDetector

__all__ = [
    "BoardDetector",
    "GreenhouseDetector",
    "LeverDetector",
    "WorkableDetector",
    "BambooHRDetector",
    "AshbyDetector",
    "RecruiteeDetector",
]
