# Error Handling Strategy

This document defines the standardized error handling approach for the Job Sentinel application.

## Overview

Job Sentinel uses a hierarchical exception system with clear categorization of errors:

- **Base exceptions** (`JobSentinelError`) for all application errors
- **Retryable vs Non-Retryable** to guide retry logic
- **Domain-specific exceptions** for scraping, matching, database, etc.
- **Rich error context** with structured details

## Exception Hierarchy

```
JobSentinelError (base)
├── RetryableError (transient failures)
│   ├── HTTPError (status 5xx, timeouts)
│   ├── TimeoutError
│   ├── ConnectionError
│   ├── RateLimitError
│   ├── LLMError
│   ├── LLMTimeoutError
│   ├── DatabaseConnectionError
│   └── DatabaseLockError
│
└── NonRetryableError (permanent failures)
    ├── UnsupportedBoardError
    ├── ParseError
    ├── LLMParseError
    ├── ConfigurationError
    └── ValidationError
```

## When to Use Each Exception

### Scraping Errors

**`UnsupportedBoardError`** - Board type not supported
```python
from src.core.exceptions import UnsupportedBoardError

if board_type not in SUPPORTED_BOARDS:
    raise UnsupportedBoardError(board_type)
```

**`HTTPError`** - HTTP request failed
```python
from src.core.exceptions import HTTPError

if response.status_code >= 400:
    raise HTTPError(response.status_code, url)
```

**`TimeoutError`** - Request timed out
```python
from src.core.exceptions import TimeoutError

try:
    response = client.get(url, timeout=10)
except httpx.TimeoutException:
    raise TimeoutError(url, timeout_seconds=10) from None
```

**`ConnectionError`** - Network connection failed
```python
from src.core.exceptions import ConnectionError

try:
    response = client.get(url)
except httpx.ConnectError:
    raise ConnectionError(url) from None
```

**`RateLimitError`** - Rate limit exceeded
```python
from src.core.exceptions import RateLimitError

if response.status_code == 429:
    retry_after = int(response.headers.get('Retry-After', 60))
    raise RateLimitError(url, retry_after=retry_after)
```

**`ParseError`** - Failed to parse content
```python
from src.core.exceptions import ParseError

try:
    data = json.loads(response.text)
except json.JSONDecodeError:
    raise ParseError("JSON") from None
```

### Matching Errors

**`LLMError`** - LLM service error
```python
from src.core.exceptions import LLMError

try:
    result = await llm.generate(prompt)
except httpx.HTTPStatusError as e:
    raise LLMError(model="qwen2.5:7b", message=str(e)) from e
```

**`LLMTimeoutError`** - LLM request timed out
```python
from src.core.exceptions import LLMTimeoutError

try:
    result = await asyncio.wait_for(llm.generate(prompt), timeout=300)
except asyncio.TimeoutError:
    raise LLMTimeoutError(model="qwen2.5:7b", timeout_seconds=300) from None
```

**`LLMParseError`** - Failed to parse LLM response
```python
from src.core.exceptions import LLMParseError

try:
    data = json.loads(llm_response)
except json.JSONDecodeError:
    raise LLMParseError(model="qwen2.5:7b", response=llm_response) from None
```

### Database Errors

**`DatabaseConnectionError`** - Database connection failed
```python
from src.core.exceptions import DatabaseConnectionError

try:
    engine = create_engine(database_url)
except SQLAlchemyError as e:
    raise DatabaseConnectionError(database_url) from e
```

**`DatabaseLockError`** - Database locked (SQLite)
```python
from src.core.exceptions import DatabaseLockError

try:
    session.commit()
except OperationalError as e:
    if "database is locked" in str(e).lower():
        raise DatabaseLockError(operation="commit") from e
    raise
```

### Configuration/Validation Errors

**`ConfigurationError`** - Invalid configuration
```python
from src.core.exceptions import ConfigurationError

if not settings.anthropic_api_key:
    raise ConfigurationError("anthropic_api_key", "API key is required")
```

**`ValidationError`** - Data validation failed
```python
from src.core.exceptions import ValidationError

if not url.startswith("http"):
    raise ValidationError("url", url, "URL must start with http/https")
```

## Error Handling Patterns

### Pattern 1: Catch and Re-raise with Context

Convert library exceptions to domain exceptions:

```python
from src.core.exceptions import ConnectionError, TimeoutError
import httpx

try:
    response = get_http_pool().client.get(url, timeout=10)
except httpx.TimeoutException:
    raise TimeoutError(url, timeout_seconds=10) from None
except httpx.ConnectError:
    raise ConnectionError(url) from None
```

### Pattern 2: Retry Logic Based on Error Type

Use `RetryableError` vs `NonRetryableError` to guide retries:

```python
from src.core.exceptions import RetryableError, NonRetryableError

max_retries = 3
for attempt in range(max_retries):
    try:
        return scrape_company(company)
    except RetryableError as e:
        if attempt < max_retries - 1:
            logger.warning(f"Retryable error, attempt {attempt + 1}/{max_retries}: {e}")
            time.sleep(2 ** attempt)  # Exponential backoff
            continue
        raise  # Max retries exceeded
    except NonRetryableError:
        raise  # Don't retry permanent errors
```

### Pattern 3: Log and Record Errors

Always log errors with context and record to database:

```python
from src.core.exceptions import ScrapingError

try:
    jobs = scraper.scrape_company(company_name, company_domain)
except ScrapingError as e:
    # Log with structured context
    logger.error(
        f"Scraping failed for {company_name}",
        extra={
            "error_type": type(e).__name__,
            "error_details": e.details,
            "company": company_name,
        }
    )

    # Record error to database
    record_scraping_error(
        company_id=company.id,
        error_type=type(e).__name__,
        error_message=str(e),
        error_details=e.details,
    )

    return []  # Return empty list on error
```

### Pattern 4: Graceful Degradation

Catch errors and provide fallbacks:

```python
from src.core.exceptions import LLMError

try:
    match_score = await llm_matcher.match_job_async(job)
except LLMError as e:
    logger.warning(f"LLM matching failed, using fallback: {e}")
    # Fall back to rule-based matching
    match_score = rule_based_matcher.match_job(job)
```

### Pattern 5: Error Context in User Interfaces

Provide helpful error messages to users:

```python
from src.core.exceptions import UnsupportedBoardError, HTTPError

try:
    jobs = orchestrator.scrape_company(company)
except UnsupportedBoardError as e:
    st.error(f"❌ {company.name} uses {e.board_type} which is not yet supported")
except HTTPError as e:
    if e.status_code == 404:
        st.warning(f"⚠️ Careers page not found for {company.name}")
    elif e.status_code >= 500:
        st.error(f"❌ Server error at {company.name} (try again later)")
```

## Best Practices

### ✅ Do

1. **Use specific exceptions** - Raise `UnsupportedBoardError` not generic `ValueError`
2. **Add context** - Include URLs, IDs, models in error details
3. **Preserve chain** - Use `raise NewError() from original_error`
4. **Log before raising** - Log errors with structured data
5. **Handle at boundaries** - Catch exceptions at API/UI layer
6. **Provide recovery** - Return empty lists, use fallbacks, retry transient errors

### ❌ Don't

1. **Catch generic `Exception`** - Unless you're at the top-level handler
2. **Silent failures** - Always log errors, even if recovering
3. **Expose internals** - Redact credentials, sanitize error messages for users
4. **Retry permanent errors** - Check for `NonRetryableError` before retrying
5. **Lose context** - Always preserve error details dictionary
6. **Block on errors** - Use async, timeouts, circuit breakers

## Migration Guide

To migrate existing code to use custom exceptions:

### Step 1: Import exceptions
```python
from src.core.exceptions import (
    HTTPError,
    TimeoutError,
    ConnectionError,
    UnsupportedBoardError,
)
```

### Step 2: Replace generic exceptions
```python
# Before
if board_type not in SUPPORTED_BOARDS:
    raise ValueError(f"Unsupported board: {board_type}")

# After
if board_type not in SUPPORTED_BOARDS:
    raise UnsupportedBoardError(board_type)
```

### Step 3: Wrap library exceptions
```python
# Before
try:
    response = requests.get(url)
except requests.exceptions.Timeout:
    logger.error(f"Timeout: {url}")
    return []

# After
try:
    response = client.get(url)
except httpx.TimeoutException:
    raise TimeoutError(url, timeout_seconds=10) from None
```

### Step 4: Update error handlers
```python
# Before
except Exception as e:
    logger.error(f"Error: {e}")
    return []

# After
except RetryableError as e:
    logger.warning(f"Retryable error: {e}", extra={"details": e.details})
    # Retry logic
except NonRetryableError as e:
    logger.error(f"Permanent error: {e}", extra={"details": e.details})
    return []
```

## Testing Exceptions

Write tests to verify exception behavior:

```python
import pytest
from src.core.exceptions import UnsupportedBoardError, TimeoutError

def test_unsupported_board_error():
    """Test UnsupportedBoardError includes board type."""
    error = UnsupportedBoardError("custom_board")
    assert error.board_type == "custom_board"
    assert "custom_board" in str(error)
    assert error.details["board_type"] == "custom_board"

def test_timeout_error_is_retryable():
    """Test TimeoutError is marked as retryable."""
    error = TimeoutError("https://example.com", timeout_seconds=10)
    assert isinstance(error, RetryableError)
    assert error.url == "https://example.com"
    assert error.timeout_seconds == 10
```

## Summary

The standardized error handling strategy provides:

✅ **Clear categorization** - Know what went wrong and why
✅ **Retry guidance** - Automatic retry for transient errors
✅ **Rich context** - Structured error details for debugging
✅ **Better UX** - Meaningful error messages for users
✅ **Easier debugging** - Consistent logging with context
✅ **Type safety** - Catch specific exceptions, not generic ones

All new code should use these custom exceptions. Existing code can be migrated gradually.
