# Integration Tests

This directory contains integration test scripts for manual testing of Job Sentinel features.

## Test Scripts

- `test_matching_fix.py` - Tests parallel matching implementation with progress callbacks
- `test_self_healing.py` - Tests self-healing scraper configuration
- `test_self_healing_buffer.py` - Tests buffered self-healing approach
- `test_self_healing_buffer_v2.py` - Enhanced version of buffered self-healing
- `test_original_failed.py` - Tests recovery for companies that failed initially
- `test_all_failed.py` - Tests recovery for all failed companies
- `test_url_detection.py` - Tests URL detection and board type identification
- `test_web_interface.py` - Tests web UI functionality

## Running Tests

These are manual test scripts that can be run individually:

```bash
./venv/bin/python tests/integration/test_matching_fix.py
./venv/bin/python tests/integration/test_self_healing.py
# etc.
```

## Note

These scripts are for manual testing and debugging. For automated unit tests, see the `tests/` directory root.
