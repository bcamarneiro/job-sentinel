# Logging Configuration

Job Sentinel uses a centralized, production-ready logging system with automatic log rotation and flexible configuration.

## Quick Start

### Basic Usage

```python
from src.utils.logging_config import get_logger

logger = get_logger(__name__)
logger.info("Processing started")
logger.error("An error occurred", exc_info=True)
```

### Configuration via Environment

Add these to your `.env` file:

```bash
# Basic logging
LOG_LEVEL=INFO                          # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_FILE=data/job_intelligence.log      # Log file path

# Advanced logging (optional)
LOG_MAX_BYTES=10485760                  # 10MB (default)
LOG_BACKUP_COUNT=5                      # Keep 5 backup files (default)
LOG_TO_CONSOLE=true                     # Log to console (default: true)
LOG_TO_FILE=true                        # Log to file (default: true)
```

## Features

### 1. Automatic Log Rotation

Prevents disk space issues:
- Default: 10MB per file, 5 backup files
- Files are automatically rotated when they reach `LOG_MAX_BYTES`
- Old logs: `job_intelligence.log.1`, `job_intelligence.log.2`, etc.

### 2. Separate Handlers

**File Handler** (detailed):
```
2025-01-27 10:30:45 - src.application.scraping.orchestrator - INFO - Starting scrape for Company X
```

**Console Handler** (concise):
```
INFO - Starting scrape for Company X
```

### 3. Environment-Based Configuration

All logging settings can be controlled via environment variables - no code changes needed!

## Advanced Usage

### Custom Logger Configuration

```python
from src.utils.logging_config import setup_logging

# Console only (no file logging)
logger = setup_logging(__name__, log_to_file=False)

# File only (no console output)
logger = setup_logging(__name__, log_to_console=False)

# Custom rotation settings
logger = setup_logging(
    __name__,
    max_bytes=50 * 1024 * 1024,  # 50MB
    backup_count=10               # 10 backup files
)
```

### Log Levels

Use appropriate log levels for different scenarios:

```python
logger.debug("Detailed information for debugging")
logger.info("General information about progress")
logger.warning("Something unexpected but recoverable")
logger.error("An error occurred", exc_info=True)
logger.critical("Critical failure, application may crash")
```

### Logging in Tests

For tests, you may want to reduce verbosity:

```python
# In conftest.py or test setup
import logging
logging.getLogger().setLevel(logging.WARNING)
```

## Migration from Old Logging

### Before (hardcoded)

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)
```

### After (centralized with rotation)

```python
from src.utils.logging_config import get_logger

logger = get_logger(__name__)
```

## Best Practices

1. **Use module-level loggers**: `logger = get_logger(__name__)`
2. **Don't log sensitive data**: API keys, passwords, tokens
3. **Use appropriate levels**: INFO for normal flow, ERROR for exceptions
4. **Include context**: Log what, why, and relevant IDs
5. **Enable exc_info for errors**: `logger.error("...", exc_info=True)`

## Troubleshooting

### Logs not appearing?

Check your `LOG_LEVEL` setting:
```bash
LOG_LEVEL=DEBUG  # Most verbose
```

### Too many log files?

Reduce `LOG_BACKUP_COUNT`:
```bash
LOG_BACKUP_COUNT=3  # Keep only 3 backup files
```

### Logs growing too fast?

Reduce `LOG_MAX_BYTES` or increase `LOG_BACKUP_COUNT`:
```bash
LOG_MAX_BYTES=5242880      # 5MB per file
LOG_BACKUP_COUNT=10        # More backups
```

### Want to disable file logging temporarily?

```bash
LOG_TO_FILE=false
```

## Technical Details

### Log Rotation

Uses Python's `RotatingFileHandler`:
- Atomic file operations (thread-safe)
- Automatic cleanup of old files
- No manual log management needed

### Performance

- Minimal overhead (<1ms per log call)
- Async-friendly (no blocking I/O)
- Handles high-frequency logging well

### Thread Safety

The logging system is fully thread-safe and works with:
- Asyncio
- Threading
- Multiprocessing (with separate log files)
