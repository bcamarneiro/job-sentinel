"""
DEPRECATED: This module has been refactored into the clean architecture.

For backward compatibility, this module re-exports services from their new locations.

New structure:
- Application logic: src/application/
- Infrastructure: src/infrastructure/
- Domain models: src/core/
- Presentation: src/presentation/

Please update your imports to use the new paths directly.
"""

import warnings

# Core re-exports
from src.core.interfaces.base_service import BaseService  # noqa: F401

# Application layer re-exports
from src.application.company.service import CompanyService  # noqa: F401
from src.application.job.service import JobService  # noqa: F401
from src.application.matching.service import MatchingService  # noqa: F401
from src.application.scraping.orchestrator import ScraperService  # noqa: F401

__all__ = [
    "BaseService",
    "CompanyService",
    "JobService",
    "MatchingService",
    "ScraperService",
]

warnings.warn(
    "The 'src.services' module is deprecated. "
    "Please import from the new architecture: "
    "src.application/, src.infrastructure/, or src.core/",
    DeprecationWarning,
    stacklevel=2
)
