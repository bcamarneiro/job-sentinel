# CI/CD with GitHub Actions

Job Sentinel uses GitHub Actions for automated testing, linting, and security scanning.

## Overview

The CI/CD pipeline runs on:
- **Push** to `main` or `develop` branches
- **Pull requests** targeting `main` or `develop`

## Jobs

### 1. **Test** - Automated Testing

Runs the full test suite across multiple Python versions.

**Matrix Strategy:**
- Python 3.11, 3.12, 3.13
- Fail-fast disabled (all versions run even if one fails)

**Steps:**
1. Checkout code
2. Set up Python with pip caching
3. Install dependencies
4. Install Playwright browsers (Chromium)
5. Run pytest with verbose output

**Environment:**
- `OPENAI_API_KEY`: Required for LLM tests (from secrets)
- `DATABASE_URL`: Test database (SQLite)
- `LOG_LEVEL`: WARNING (reduce noise in CI)

### 2. **Lint** - Code Quality

Enforces code style and quality standards.

**Tools:**
- **Black**: Code formatting (100 char line length)
- **Ruff**: Fast linting (auto-fix disabled)
- **MyPy**: Type checking

**Runs on**: Python 3.13 (latest)

### 3. **Security** - Security Scanning

Scans for security vulnerabilities.

**Tools:**
- **Bandit**: Python security linter

**Configuration**: Uses `pyproject.toml` settings

### 4. **Pre-commit** - All Hooks

Runs all pre-commit hooks on the entire codebase.

**Validates:**
- Trailing whitespace
- End-of-file fixers
- YAML/JSON/TOML syntax
- Large files
- Merge conflicts
- Private keys

## Required Secrets

Configure these in GitHub repository settings:

### `OPENAI_API_KEY`

**Required for**: LLM-based tests

**Setup:**
1. Go to repository **Settings** → **Secrets and variables** → **Actions**
2. Click **New repository secret**
3. Name: `OPENAI_API_KEY`
4. Value: Your OpenAI API key
5. Click **Add secret**

**Security Note**: This secret is only exposed to test jobs and is never logged.

## Workflow File

Location: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)

## Local Testing

### Run What CI Runs

Before pushing, test locally to catch issues early:

```bash
# Run tests (same as CI)
pytest tests/ -v --tb=short

# Run linting (same as CI)
black --check --line-length=100 src/ tests/
ruff check src/ tests/
mypy src/ --ignore-missing-imports --check-untyped-defs

# Run security scan (same as CI)
bandit -c pyproject.toml -r src/

# Run pre-commit hooks (same as CI)
pre-commit run --all-files
```

### Quick Pre-push Check

```bash
# One command to run everything
./venv/bin/pre-commit run --all-files && \
pytest tests/ -v --tb=short
```

## Viewing Results

### Pull Request Checks

When you open a PR, GitHub shows all CI checks at the bottom:

- ✅ **All checks passed** - Ready to merge
- ❌ **Some checks failed** - Click "Details" to see why
- 🟡 **Checks running** - Wait for completion

### Action Logs

To view detailed logs:

1. Go to the **Actions** tab in GitHub
2. Click on the workflow run
3. Click on a job (e.g., "Test Python 3.13")
4. View step-by-step logs

### Status Badge

Add this to README.md to show build status:

```markdown
![CI](https://github.com/bcamarneiro/job-sentinel/actions/workflows/ci.yml/badge.svg)
```

## Common Issues

### Test Failures

**Error**: Tests fail in CI but pass locally

**Common Causes:**
- Missing environment variables
- Different Python version
- Missing Playwright browsers
- Database state issues

**Fix:**
```bash
# Test with the same Python version as CI
python3.13 -m pytest tests/ -v

# Ensure Playwright is installed
playwright install chromium
```

### Linting Failures

**Error**: Black or Ruff fails in CI

**Fix:**
```bash
# Auto-fix formatting issues
black src/ tests/

# Auto-fix linting issues
ruff check src/ tests/ --fix

# Commit the fixes
git add .
git commit -m "fix: apply Black and Ruff auto-fixes"
```

### MyPy Type Errors

**Error**: MyPy fails with type errors

**Fix:**
```bash
# Run MyPy locally
mypy src/ --ignore-missing-imports --check-untyped-defs

# Add type hints or use type: ignore for edge cases
```

### Security Scan Failures

**Error**: Bandit reports security issues

**Fix:**
```bash
# Run Bandit locally
bandit -c pyproject.toml -r src/

# Address the security issue or add to skips in pyproject.toml if false positive
```

### Pre-commit Hook Failures

**Error**: Pre-commit hooks fail

**Fix:**
```bash
# Run pre-commit locally
pre-commit run --all-files

# Fix issues and commit
git add .
git commit -m "fix: address pre-commit issues"
```

## Performance

### Typical Run Times

- **Test** job: 2-5 minutes (depends on test count)
- **Lint** job: 30-60 seconds
- **Security** job: 20-40 seconds
- **Pre-commit** job: 30-60 seconds

**Total**: ~5-7 minutes for all jobs (run in parallel)

### Optimization Tips

1. **Use pip caching**: Already configured with `cache: 'pip'`
2. **Parallel matrix**: Tests run across Python versions simultaneously
3. **Fail-fast disabled**: See all failures, not just the first
4. **Minimal logs in CI**: `LOG_LEVEL=WARNING` reduces output

## Best Practices

1. **Run pre-commit locally**: Catch issues before pushing
2. **Test before PR**: Run full test suite locally
3. **Don't skip CI**: Even for "small" changes
4. **Fix failures immediately**: Don't merge with failing CI
5. **Keep dependencies updated**: Regularly update actions versions

## Extending the Workflow

### Add Code Coverage

```yaml
- name: Run tests with coverage
  run: |
    pytest tests/ --cov=src --cov-report=xml

- name: Upload coverage
  uses: codecov/codecov-action@v3
  with:
    files: ./coverage.xml
```

### Add Deployment

```yaml
deploy:
  name: Deploy to Production
  runs-on: ubuntu-latest
  needs: [test, lint, security, pre-commit]
  if: github.ref == 'refs/heads/main'

  steps:
    - name: Deploy
      run: |
        # Deployment commands here
```

### Add Dependency Scanning

```yaml
- name: Check dependencies for vulnerabilities
  run: |
    pip install safety
    safety check
```

## Troubleshooting CI

### Debugging CI Failures

1. **Check the logs**: Click "Details" next to failed check
2. **Reproduce locally**: Use same Python version and commands
3. **Check secrets**: Ensure required secrets are set
4. **Compare environments**: CI vs local dependencies

### Re-running Jobs

Failed due to transient issue? Re-run from GitHub UI:

1. Go to **Actions** tab
2. Click on the failed workflow run
3. Click **Re-run jobs** → **Re-run failed jobs**

## Security

### Secret Management

- Never commit secrets to the repository
- Use GitHub Secrets for sensitive data
- Secrets are encrypted and only exposed to workflows
- Limit secret access to necessary jobs only

### Dependabot

GitHub Dependabot automatically:
- Scans for vulnerable dependencies
- Creates PRs to update them
- Runs CI on update PRs

Enable in **Settings** → **Security** → **Dependabot**

## Team Workflow

1. **Developer** creates PR
2. **CI** runs automatically (4 jobs in parallel)
3. **Review** build status before code review
4. **Fix** any CI failures
5. **Merge** only when all checks pass

This ensures code quality and prevents broken code from reaching main.
