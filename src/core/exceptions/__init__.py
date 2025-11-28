"""Custom exceptions for Job Sentinel application.

This module defines a hierarchy of custom exceptions that provide:
- Clear error categorization
- Consistent error handling across layers
- Better error messages for debugging
- Retry-ability information for resilience
"""


# Base Exceptions
class JobSentinelError(Exception):
    """Base exception for all Job Sentinel errors.

    All custom exceptions should inherit from this to allow
    catching all application-specific errors.
    """

    def __init__(self, message: str, details: dict | None = None):
        """Initialize error with message and optional details.

        Args:
            message: Human-readable error message
            details: Optional dictionary with additional error context
        """
        self.message = message
        self.details = details or {}
        super().__init__(message)


class RetryableError(JobSentinelError):
    """Base class for errors that should trigger a retry.

    Use this for transient errors like network timeouts,
    rate limits, temporary service unavailability, etc.
    """

    pass


class NonRetryableError(JobSentinelError):
    """Base class for errors that should NOT trigger a retry.

    Use this for permanent errors like invalid input,
    authentication failures, resource not found, etc.
    """

    pass


# Scraping Errors
class ScrapingError(JobSentinelError):
    """Base exception for scraping-related errors."""

    pass


class UnsupportedBoardError(NonRetryableError, ScrapingError):
    """Board type is not supported or invalid."""

    def __init__(self, board_type: str, message: str | None = None):
        """Initialize with board type.

        Args:
            board_type: The unsupported board type
            message: Optional custom message
        """
        self.board_type = board_type
        msg = message or f"Unsupported board type: {board_type}"
        super().__init__(msg, {"board_type": board_type})


class HTTPError(RetryableError, ScrapingError):
    """HTTP request failed."""

    def __init__(self, status_code: int, url: str, message: str | None = None):
        """Initialize with HTTP details.

        Args:
            status_code: HTTP status code
            url: URL that failed
            message: Optional custom message
        """
        self.status_code = status_code
        self.url = url
        msg = message or f"HTTP {status_code} error for {url}"
        super().__init__(msg, {"status_code": status_code, "url": url})


class TimeoutError(RetryableError, ScrapingError):
    """Request timed out."""

    def __init__(self, url: str, timeout_seconds: float, message: str | None = None):
        """Initialize with timeout details.

        Args:
            url: URL that timed out
            timeout_seconds: Timeout threshold that was exceeded
            message: Optional custom message
        """
        self.url = url
        self.timeout_seconds = timeout_seconds
        msg = message or f"Request timeout after {timeout_seconds}s: {url}"
        super().__init__(msg, {"url": url, "timeout_seconds": timeout_seconds})


class ConnectionError(RetryableError, ScrapingError):
    """Network connection failed."""

    def __init__(self, url: str, message: str | None = None):
        """Initialize with connection details.

        Args:
            url: URL that failed to connect
            message: Optional custom message
        """
        self.url = url
        msg = message or f"Connection error: {url}"
        super().__init__(msg, {"url": url})


class RateLimitError(RetryableError, ScrapingError):
    """Rate limit exceeded."""

    def __init__(self, url: str, retry_after: int | None = None, message: str | None = None):
        """Initialize with rate limit details.

        Args:
            url: URL that was rate limited
            retry_after: Optional seconds to wait before retry
            message: Optional custom message
        """
        self.url = url
        self.retry_after = retry_after
        msg = message or f"Rate limit exceeded: {url}"
        if retry_after:
            msg += f" (retry after {retry_after}s)"
        super().__init__(msg, {"url": url, "retry_after": retry_after})


class ParseError(NonRetryableError, ScrapingError):
    """Failed to parse scraped content."""

    def __init__(self, content_type: str, message: str | None = None):
        """Initialize with parse details.

        Args:
            content_type: Type of content that failed to parse
            message: Optional custom message
        """
        self.content_type = content_type
        msg = message or f"Failed to parse {content_type}"
        super().__init__(msg, {"content_type": content_type})


# Matching Errors
class MatchingError(JobSentinelError):
    """Base exception for matching-related errors."""

    pass


class LLMError(RetryableError, MatchingError):
    """LLM service error."""

    def __init__(self, model: str, message: str | None = None, details: dict | None = None):
        """Initialize with LLM details.

        Args:
            model: LLM model name
            message: Optional custom message
            details: Optional additional error context
        """
        self.model = model
        msg = message or f"LLM error with model {model}"
        super().__init__(msg, {**{"model": model}, **(details or {})})


class LLMTimeoutError(RetryableError, MatchingError):
    """LLM request timed out."""

    def __init__(self, model: str, timeout_seconds: float, message: str | None = None):
        """Initialize with timeout details.

        Args:
            model: LLM model name
            timeout_seconds: Timeout threshold that was exceeded
            message: Optional custom message
        """
        self.model = model
        self.timeout_seconds = timeout_seconds
        msg = message or f"LLM timeout after {timeout_seconds}s with model {model}"
        super().__init__(msg, {"model": model, "timeout_seconds": timeout_seconds})


class LLMParseError(NonRetryableError, MatchingError):
    """Failed to parse LLM response."""

    def __init__(self, model: str, response: str, message: str | None = None):
        """Initialize with parse details.

        Args:
            model: LLM model name
            response: Raw response that failed to parse
            message: Optional custom message
        """
        self.model = model
        self.response = response
        msg = message or f"Failed to parse LLM response from {model}"
        super().__init__(msg, {"model": model, "response_preview": response[:200]})


# Database Errors
class DatabaseError(JobSentinelError):
    """Base exception for database-related errors."""

    pass


class DatabaseConnectionError(RetryableError, DatabaseError):
    """Database connection failed."""

    def __init__(self, database_url: str, message: str | None = None):
        """Initialize with connection details.

        Args:
            database_url: Database URL (credentials redacted in message)
            message: Optional custom message
        """
        self.database_url = database_url
        # Redact credentials from URL
        safe_url = database_url.split("@")[-1] if "@" in database_url else database_url
        msg = message or f"Database connection error: {safe_url}"
        super().__init__(msg, {"database_url": safe_url})


class DatabaseLockError(RetryableError, DatabaseError):
    """Database is locked (SQLite specific)."""

    def __init__(self, operation: str, message: str | None = None):
        """Initialize with lock details.

        Args:
            operation: Database operation that was locked
            message: Optional custom message
        """
        self.operation = operation
        msg = message or f"Database locked during {operation}"
        super().__init__(msg, {"operation": operation})


# Configuration Errors
class ConfigurationError(NonRetryableError):
    """Invalid configuration or missing required settings."""

    def __init__(self, setting_name: str, message: str | None = None):
        """Initialize with config details.

        Args:
            setting_name: Name of the problematic setting
            message: Optional custom message
        """
        self.setting_name = setting_name
        msg = message or f"Invalid configuration: {setting_name}"
        super().__init__(msg, {"setting_name": setting_name})


# Validation Errors
class ValidationError(NonRetryableError):
    """Data validation failed."""

    def __init__(self, field: str, value: str, message: str | None = None):
        """Initialize with validation details.

        Args:
            field: Field that failed validation
            value: Invalid value
            message: Optional custom message
        """
        self.field = field
        self.value = value
        msg = message or f"Validation failed for {field}: {value}"
        super().__init__(msg, {"field": field, "value": value})


# Export all exceptions
__all__ = [
    # Base
    "JobSentinelError",
    "RetryableError",
    "NonRetryableError",
    # Scraping
    "ScrapingError",
    "UnsupportedBoardError",
    "HTTPError",
    "TimeoutError",
    "ConnectionError",
    "RateLimitError",
    "ParseError",
    # Matching
    "MatchingError",
    "LLMError",
    "LLMTimeoutError",
    "LLMParseError",
    # Database
    "DatabaseError",
    "DatabaseConnectionError",
    "DatabaseLockError",
    # Configuration
    "ConfigurationError",
    # Validation
    "ValidationError",
]
