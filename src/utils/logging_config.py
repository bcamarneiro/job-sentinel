"""Centralized logging configuration with rotation support."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from src.config import settings


def setup_logging(
    name: Optional[str] = None,
    log_to_file: Optional[bool] = None,
    log_to_console: Optional[bool] = None,
    max_bytes: Optional[int] = None,
    backup_count: Optional[int] = None,
) -> logging.Logger:
    """Configure logging with rotation and proper formatting.

    This provides a centralized, production-ready logging setup with:
    - Log rotation (prevents disk space issues)
    - Separate file and console handlers
    - Configurable verbosity via settings.log_level
    - Consistent formatting across the application

    Args:
        name: Logger name (defaults to root logger if None)
        log_to_file: Whether to log to file (defaults to settings.log_to_file)
        log_to_console: Whether to log to console (defaults to settings.log_to_console)
        max_bytes: Maximum log file size before rotation (defaults to settings.log_max_bytes)
        backup_count: Number of backup files to keep (defaults to settings.log_backup_count)

    Returns:
        Configured logger instance

    Example:
        >>> from src.utils.logging_config import setup_logging
        >>> logger = setup_logging(__name__)
        >>> logger.info("Application started")
    """
    # Get or create logger
    logger = logging.getLogger(name)

    # Only configure if not already configured
    if logger.handlers:
        return logger

    # Use settings defaults if not provided
    log_to_file = log_to_file if log_to_file is not None else settings.log_to_file
    log_to_console = log_to_console if log_to_console is not None else settings.log_to_console
    max_bytes = max_bytes if max_bytes is not None else settings.log_max_bytes
    backup_count = backup_count if backup_count is not None else settings.log_backup_count

    # Set level from settings
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logger.setLevel(log_level)

    # Create formatters
    detailed_formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_formatter = logging.Formatter(
        fmt="%(levelname)s - %(message)s",
    )

    # File handler with rotation
    if log_to_file:
        log_path = Path(settings.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(detailed_formatter)
        logger.addHandler(file_handler)

    # Console handler
    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)

    # Prevent propagation to avoid duplicate logs
    logger.propagate = False

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a configured logger instance.

    This is a convenience wrapper around setup_logging() for typical usage.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Configured logger instance

    Example:
        >>> from src.utils.logging_config import get_logger
        >>> logger = get_logger(__name__)
        >>> logger.info("Processing started")
    """
    return setup_logging(name)


# Configure root logger on module import
# This ensures basic logging works even if modules don't explicitly configure it
_root_logger = setup_logging()
