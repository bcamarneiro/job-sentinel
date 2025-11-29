# Pre-commit Hooks

Job Sentinel uses [pre-commit](https://pre-commit.com/) to automatically run code quality checks before commits.

## Quick Start

### Installation

```bash
# Install pre-commit (already in requirements.txt)
./venv/bin/pip install -r requirements.txt

# Install the git hooks
./venv/bin/pre-commit install
```

### Usage

Once installed, hooks run automatically on `git commit`:

```bash
git add .
git commit -m "your message"
# Hooks run automatically before commit
```

## What Gets Checked

### 1. **Black** - Code Formatting
- Automatically formats Python code
- Line length: 100 characters
- Configuration: [pyproject.toml](../pyproject.toml)

### 2. **Ruff** - Linting
- Fast Python linter (replaces flake8, isort, and more)
- Auto-fixes common issues
- Configuration: [pyproject.toml](../pyproject.toml)

### 3. **MyPy** - Type Checking
- Static type checking
- Helps catch type errors before runtime
- Configuration: [pyproject.toml](../pyproject.toml)

### 4. **Bandit** - Security Checks
- Scans for common security issues
- Skips test files
- Configuration: [pyproject.toml](../pyproject.toml)

### 5. **General Checks**
- Trailing whitespace removal
- End-of-file fixer
- YAML/JSON/TOML validation
- Large file detection (>1MB)
- Merge conflict detection
- Private key detection

## Manual Execution

### Run on All Files

```bash
# Run all hooks on all files
./venv/bin/pre-commit run --all-files

# Run specific hook on all files
./venv/bin/pre-commit run black --all-files
./venv/bin/pre-commit run ruff --all-files
./venv/bin/pre-commit run mypy --all-files
```

### Run on Staged Files

```bash
# Run all hooks on staged files only
./venv/bin/pre-commit run
```

## Skipping Hooks

### Skip All Hooks (Not Recommended)

```bash
git commit --no-verify -m "emergency fix"
```

### Skip Specific Hook

```bash
# Set environment variable
SKIP=mypy git commit -m "skip mypy for this commit"

# Skip multiple hooks
SKIP=mypy,bandit git commit -m "skip type checking and security"
```

## Updating Hooks

Pre-commit hooks are versioned and cached. Update them regularly:

```bash
# Update to latest versions
./venv/bin/pre-commit autoupdate

# Clean cache and reinstall
./venv/bin/pre-commit clean
./venv/bin/pre-commit install-hooks
```

## Troubleshooting

### Hook Fails with Import Errors

MyPy may fail if it can't find installed packages:

```bash
# Install type stubs
./venv/bin/pip install types-requests types-python-dateutil types-PyYAML
```

### Black and Manual Edits Conflict

If Black reformats your code unexpectedly:

```bash
# Run Black manually to see changes
./venv/bin/black src/ tests/

# Check diff before committing
git diff
```

### Ruff Auto-fix Changes Code

Ruff may auto-fix issues. Review the changes:

```bash
# Run Ruff manually
./venv/bin/ruff check src/ tests/ --fix

# See what changed
git diff
```

### MyPy Too Strict

If MyPy is blocking legitimate code, you can:

1. Add `# type: ignore` comment to specific lines
2. Update MyPy configuration in `pyproject.toml`
3. Exclude specific files in `.pre-commit-config.yaml`

## Configuration Files

- **Pre-commit hooks**: [`.pre-commit-config.yaml`](../.pre-commit-config.yaml)
- **Black**: [`pyproject.toml`](../pyproject.toml) `[tool.black]`
- **Ruff**: [`pyproject.toml`](../pyproject.toml) `[tool.ruff]`
- **MyPy**: [`pyproject.toml`](../pyproject.toml) `[tool.mypy]`
- **Bandit**: [`pyproject.toml`](../pyproject.toml) `[tool.bandit]`

## CI Integration

Pre-commit hooks also run in CI/CD (GitHub Actions). See [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## Best Practices

1. **Run hooks before pushing**: `pre-commit run --all-files`
2. **Keep hooks updated**: `pre-commit autoupdate` monthly
3. **Don't skip hooks**: They catch real issues
4. **Fix issues, don't ignore**: Address root causes
5. **Review auto-fixes**: Understand what changed

## Performance

Pre-commit is fast because it:
- Only runs on changed files
- Caches tool installations
- Runs checks in parallel
- Uses fast tools (Ruff > flake8)

Typical commit time: **2-5 seconds**

## Team Workflow

1. **Everyone installs hooks**: `pre-commit install`
2. **Hooks enforce consistency**: No style debates
3. **CI catches missed issues**: Safety net
4. **Fast feedback**: Fix issues before review
