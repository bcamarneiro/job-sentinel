# Refactoring Roadmap: Making Job Sentinel More Approachable

**Target Audience:** Frontend TypeScript/React developers
**Goal:** Reduce cognitive complexity and improve maintainability
**Timeline:** 2-3 weeks of focused effort

---

## Quick Wins (1-2 days total)

### ✅ Refactor #1: Add Constants File
**Effort:** 🟢 1 hour
**Impact:** 🟢 Improves readability
**Files:** Create `src/config/constants.py`

**Before:**
```python
# Scattered throughout codebase
ttl_seconds = 86400  # What is this?
if consecutive_success >= 10:  # Why 10?
    frequency *= 2  # Why 2x?
timeout = 30  # Why 30?
```

**After:**
```python
# src/config/constants.py
"""Application-wide constants with clear names."""

# Caching Configuration
DEFAULT_CACHE_TTL_SECONDS = 24 * 60 * 60  # 24 hours
DEFAULT_CACHE_MAX_SIZE = 1000

# Scraping Configuration
DEFAULT_SCRAPE_TIMEOUT_SECONDS = 30
DEFAULT_PAGE_LOAD_TIMEOUT_MS = 30_000
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_MULTIPLIER = 2.0
INITIAL_RETRY_DELAY_SECONDS = 1.0

# Company Stability Thresholds
STABILITY_THRESHOLD_STABLE = 10  # 10+ consecutive successes
STABILITY_THRESHOLD_VERY_STABLE = 20  # 20+ consecutive successes
STABILITY_MULTIPLIER_STABLE = 2.0  # Double frequency
STABILITY_MULTIPLIER_VERY_STABLE = 4.0  # Quadruple frequency

# Worker Configuration
DEFAULT_WORKER_COUNT = 3
DEFAULT_QUEUE_SIZE = 100
DEFAULT_WORKER_SHUTDOWN_TIMEOUT = 5.0  # seconds

# Browser Pool
DEFAULT_BROWSER_POOL_SIZE = 3
BROWSER_REUSE_LIMIT = 50  # Recycle browser after N uses
```

**Files to Update:**
1. [src/infrastructure/cache/board_cache.py](src/infrastructure/cache/board_cache.py)
2. [src/infrastructure/workers/queue.py](src/infrastructure/workers/queue.py)
3. [src/infrastructure/scrapers/browser_pool.py](src/infrastructure/scrapers/browser_pool.py)
4. [src/utils/caching.py](src/utils/caching.py)

**Example Usage:**
```python
from src.config.constants import (
    DEFAULT_CACHE_TTL_SECONDS,
    STABILITY_THRESHOLD_STABLE,
    STABILITY_MULTIPLIER_STABLE
)

class BoardDetectionCache:
    def __init__(self, ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS):
        self.ttl_seconds = ttl_seconds
```

---

### ✅ Refactor #2: Document Complex Functions
**Effort:** 🟢 2 hours
**Impact:** 🟢 Improves understanding
**Files:** Add docstrings to key functions

**Functions Needing Documentation:**

1. **Board Detection Loop**
   ```python
   # src/application/scraping/board_detection.py:80
   def detect_board_type(self, url: str) -> tuple[str, Optional[str]]:
       """
       Detect the ATS board type from a career page URL.

       Tries each detector in sequence (order matters) until one matches.
       Results are cached for 24 hours to avoid repeated detection.

       Detection order:
       1. Greenhouse (most common)
       2. Lever
       3. Workable
       4. BambooHR
       5. Ashby
       6. Recruitee

       Args:
           url: Career page URL to analyze

       Returns:
           tuple[board_type, identifier] where:
           - board_type: ATS platform name (e.g., "greenhouse")
           - identifier: Company slug/ID for that platform
           - Returns ("unknown", None) if no detector matches

       Example:
           >>> detector.detect_board_type("https://boards.greenhouse.io/gitlab")
           ("greenhouse", "gitlab")
       """
   ```

2. **Worker Loop**
   ```python
   # src/infrastructure/workers/scraping_worker.py:210
   async def _worker_loop(self):
       """
       Main worker loop that processes scraping tasks from the queue.

       Flow:
       1. Dequeue task (blocks until available)
       2. Execute scraping with retry logic
       3. Record result to database
       4. Re-queue on failure if retries remaining
       5. Repeat until shutdown signal

       Retry Logic:
       - Max retries: 3 (configurable)
       - Exponential backoff: 1s, 2s, 4s
       - Only retries RetryableError exceptions
       - NonRetryableError fails immediately

       Concurrency:
       - Multiple workers can run in parallel
       - Each worker processes one task at a time
       - Queue is thread-safe (AsyncIO queue)

       Shutdown:
       - Set self.running = False to stop gracefully
       - Current task completes before shutdown
       """
   ```

3. **LangGraph Workflow**
   ```python
   # src/infrastructure/llm/agents/workflow.py:35
   def create_workflow() -> CompiledGraph:
       """
       Create the LangGraph workflow for intelligent job processing.

       Graph Structure:

       START → coordinator → [conditional routing]
                   ↓
           ┌───────┴───────┐
           ↓               ↓
         parser         matcher
           ↓               ↓
       coordinator ← [back to coordinator]
           ↓
          END

       Coordinator decides routing based on:
       - If job needs parsing → route to parser
       - If job needs matching → route to matcher
       - If both complete → END

       State Management:
       - State flows through graph as AgentState dict
       - Each agent modifies state and returns it
       - Coordinator tracks workflow_status

       Example Flow:
       1. Coordinator sees new job URL → route to parser
       2. Parser extracts job data → back to coordinator
       3. Coordinator sees parsed data → route to matcher
       4. Matcher scores job → back to coordinator
       5. Coordinator sees complete → END

       Returns:
           CompiledGraph ready for execution via .ainvoke()
       """
   ```

---

## Medium Priority (3-5 days total)

### ✅ Refactor #3: Replace TypedDict with Pydantic Models
**Effort:** 🟡 3 hours
**Impact:** 🔴 Prevents runtime bugs
**Files:** [src/infrastructure/llm/agents/state.py](src/infrastructure/llm/agents/state.py)

**Current Issue:**
```python
from typing_extensions import TypedDict

class AgentState(TypedDict):
    job_url: Optional[str]
    parsed_job_data: Optional[dict[str, Any]]
    # ... more fields

# BUG: Typo not caught at runtime
state: AgentState = {
    "job_urll": "https://...",  # TYPO!
    "parsed_job_data": None
}
```

**Solution:**
```python
from pydantic import BaseModel, Field, validator
from typing import Optional, Any

class AgentState(BaseModel):
    """
    State object that flows through the LangGraph workflow.

    Validated by Pydantic to catch typos and type errors at runtime.
    """

    # Input
    job_url: Optional[str] = Field(None, description="URL of the job to process")

    # Parser outputs
    parsed_job_data: Optional[dict[str, Any]] = Field(
        None, description="Structured job data from parser agent"
    )

    # Matcher outputs
    match_result: Optional[dict[str, Any]] = Field(
        None, description="Matching score and reasons from matcher agent"
    )

    # Workflow management
    current_agent: str = Field("coordinator", description="Currently active agent")
    workflow_status: str = Field("pending", description="Overall workflow status")
    retry_count: int = Field(0, ge=0, description="Number of retry attempts")
    error: Optional[str] = Field(None, description="Error message if failed")

    @validator("workflow_status")
    def validate_status(cls, v):
        """Ensure status is one of the valid values."""
        valid_statuses = ["pending", "in_progress", "completed", "failed"]
        if v not in valid_statuses:
            raise ValueError(f"Invalid status: {v}. Must be one of {valid_statuses}")
        return v

    class Config:
        extra = "allow"  # Allow extra fields for forward compatibility
        validate_assignment = True  # Validate on attribute assignment
```

**Benefits:**
- ✅ Typos caught immediately: `AgentState(job_urll="...")` → `ValidationError`
- ✅ Type checking enforced: `AgentState(retry_count="abc")` → `ValidationError`
- ✅ Clear documentation in Field descriptions
- ✅ Custom validators for business rules
- ✅ Better IDE autocomplete

**Files to Update:**
1. [src/infrastructure/llm/agents/state.py](src/infrastructure/llm/agents/state.py) - Main change
2. [src/infrastructure/llm/agents/coordinator.py](src/infrastructure/llm/agents/coordinator.py) - Update to use `.dict()`
3. [src/infrastructure/llm/agents/parser.py](src/infrastructure/llm/agents/parser.py) - Update to use `.dict()`
4. [src/infrastructure/llm/agents/matcher.py](src/infrastructure/llm/agents/matcher.py) - Update to use `.dict()`

**Migration:**
```python
# Old way (TypedDict)
state: AgentState = {"job_url": url, "current_agent": "parser"}

# New way (Pydantic)
state = AgentState(job_url=url, current_agent="parser")

# To pass to LangGraph (expects dict)
workflow.ainvoke(state.dict())
```

---

### ✅ Refactor #4: Extract Retry Logic to Separate Class
**Effort:** 🟡 4 hours
**Impact:** 🟠 Improves testability
**Files:** Create `src/infrastructure/workers/retry_manager.py`

**Current Issue:**
```python
# Retry logic scattered across multiple files
# src/infrastructure/workers/scraping_worker.py
if task.retry_count < self.max_retries:
    await self.task_queue.put(task.increment_retry())

# src/infrastructure/llm/agents/coordinator.py
if state["retry_count"] < 3:
    state["retry_count"] += 1
    return state
```

**Solution - Create Retry Manager:**

```python
# src/infrastructure/workers/retry_manager.py
"""Centralized retry logic with exponential backoff."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Callable, TypeVar, Optional
from src.core.exceptions import RetryableError, NonRetryableError

T = TypeVar('T')

logger = logging.getLogger(__name__)

@dataclass
class RetryConfig:
    """Configuration for retry behavior."""
    max_retries: int = 3
    initial_delay: float = 1.0  # seconds
    backoff_multiplier: float = 2.0  # exponential backoff
    max_delay: float = 60.0  # cap at 60 seconds

class RetryManager:
    """
    Handles retry logic with exponential backoff.

    Only retries RetryableError exceptions. NonRetryableError
    exceptions are raised immediately without retry.

    Example:
        retry_manager = RetryManager(RetryConfig(max_retries=3))
        result = await retry_manager.execute_with_retry(scrape_job, job_url)
    """

    def __init__(self, config: RetryConfig):
        self.config = config

    async def execute_with_retry(
        self,
        fn: Callable[..., T],
        *args,
        **kwargs
    ) -> T:
        """
        Execute async function with retry logic.

        Args:
            fn: Async function to execute
            *args: Positional arguments for fn
            **kwargs: Keyword arguments for fn

        Returns:
            Result from fn

        Raises:
            NonRetryableError: Immediately if raised by fn
            RetryableError: After max retries exhausted
        """
        retry_count = 0
        delay = self.config.initial_delay

        while True:
            try:
                logger.info(f"Executing {fn.__name__} (attempt {retry_count + 1})")
                return await fn(*args, **kwargs)

            except NonRetryableError:
                # Don't retry non-retryable errors
                logger.error(f"{fn.__name__} failed with non-retryable error")
                raise

            except RetryableError as e:
                retry_count += 1

                if retry_count >= self.config.max_retries:
                    logger.error(
                        f"{fn.__name__} failed after {retry_count} retries: {e}"
                    )
                    raise

                # Calculate delay with exponential backoff
                current_delay = min(delay, self.config.max_delay)
                logger.warning(
                    f"{fn.__name__} failed (attempt {retry_count}), "
                    f"retrying in {current_delay:.1f}s: {e}"
                )

                await asyncio.sleep(current_delay)
                delay *= self.config.backoff_multiplier

            except Exception as e:
                # Unknown exception - treat as retryable
                logger.exception(f"Unexpected error in {fn.__name__}: {e}")
                retry_count += 1

                if retry_count >= self.config.max_retries:
                    raise

                await asyncio.sleep(delay)
                delay *= self.config.backoff_multiplier
```

**Usage in Workers:**

```python
# src/infrastructure/workers/scraping_worker.py
from src.infrastructure.workers.retry_manager import RetryManager, RetryConfig

class ScrapingWorker:
    def __init__(self, db: Session):
        self.db = db
        self.retry_manager = RetryManager(RetryConfig(
            max_retries=3,
            initial_delay=1.0,
            backoff_multiplier=2.0
        ))

    async def _worker_loop(self):
        while self.running:
            task = await self.task_queue.get()

            try:
                # Let retry manager handle retries
                result = await self.retry_manager.execute_with_retry(
                    self._scrape_company,
                    task.company
                )
                await self._record_success(task, result)

            except Exception as e:
                await self._record_failure(task, e)

    async def _scrape_company(self, company):
        """Actual scraping logic - no retry logic here."""
        scraper = self._create_scraper(company)
        return await scraper.scrape_jobs()
```

**Benefits:**
- ✅ Single source of truth for retry logic
- ✅ Consistent behavior across all workers
- ✅ Easy to test retry logic in isolation
- ✅ Clear logging of retry attempts
- ✅ Configurable per use case

---

### ✅ Refactor #5: Split Large CLI File
**Effort:** 🟠 4 hours
**Impact:** 🟡 Improves maintainability
**Files:** Split [src/presentation/cli/commands.py](src/presentation/cli/commands.py) (1161 LOC)

**Current Issue:**
- Single file with 1161 lines
- Mixes scraping, matching, export, init commands
- Hard to navigate
- Merge conflicts likely

**Solution - Modular Structure:**

```
src/presentation/cli/
├── __init__.py
├── app.py              # Main Typer app (registers subcommands)
└── commands/
    ├── __init__.py
    ├── scraping.py     # scrape, discover commands
    ├── matching.py     # match, list, show commands
    ├── export.py       # export, stats commands
    └── initialization.py  # init command
```

**Example - Scraping Commands:**

```python
# src/presentation/cli/commands/scraping.py
"""Scraping-related CLI commands."""

import typer
from rich.console import Console
from src.application.scraping import ScrapingOrchestrator
from src.infrastructure.database import get_session

app = typer.Typer(help="Scrape jobs from company career pages")
console = Console()

@app.command()
def scrape(
    company_name: str = typer.Argument(..., help="Company name"),
    board_id: str = typer.Argument(..., help="Board identifier/slug"),
    force: bool = typer.Option(False, "--force", "-f", help="Force re-scrape"),
):
    """
    Scrape jobs from a company's career page.

    Examples:
        $ python -m src.cli scrape "GitLab" "gitlab"
        $ python -m src.cli scrape "Stripe" "stripe" --force
    """
    with console.status(f"Scraping {company_name}..."):
        with get_session() as db:
            orchestrator = ScrapingOrchestrator(db)
            jobs = orchestrator.scrape_company(company_name, board_id, force=force)

    console.print(f"✓ Found {len(jobs)} jobs", style="green")

@app.command()
def discover():
    """
    Discover companies with open career pages.

    Searches common ATS platforms for active job boards.
    """
    with console.status("Discovering companies..."):
        # ... implementation

    console.print("✓ Discovery complete", style="green")
```

**Main App:**

```python
# src/presentation/cli/app.py
"""Main CLI application with all subcommands."""

import typer
from src.presentation.cli.commands import (
    scraping,
    matching,
    export,
    initialization
)

app = typer.Typer(
    name="job-sentinel",
    help="Automated job scraping and matching system"
)

# Register subcommands
app.add_typer(scraping.app, name="scrape")
app.add_typer(matching.app, name="match")
app.add_typer(export.app, name="export")
app.add_typer(initialization.app, name="init")

if __name__ == "__main__":
    app()
```

**CLI Module Init:**

```python
# src/presentation/cli/__init__.py
"""CLI entry point."""

from src.presentation.cli.app import app

__all__ = ["app"]
```

**Benefits:**
- ✅ Smaller, focused files (~200-300 LOC each)
- ✅ Easier to navigate and understand
- ✅ Reduced merge conflicts
- ✅ Clear separation of concerns
- ✅ Can test each command group independently

---

## High Priority (5-7 days total)

### ✅ Refactor #6: Replace Singleton with Dependency Injection
**Effort:** 🟠 6 hours
**Impact:** 🟠 Improves testability + removes global state
**Files:** [src/infrastructure/scrapers/browser_pool.py](src/infrastructure/scrapers/browser_pool.py)

**Current Issue:**

```python
# Singleton pattern with thread locks
class BrowserPool:
    _instance = None
    _lock = threading.Lock()  # Thread lock in async code!

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:  # Double-checked locking
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

# Usage (global state)
class GenericPlaywrightScraper:
    def __init__(self):
        self._browser_pool = BrowserPool()  # Gets singleton
```

**Problems:**
1. Global state (hard to test)
2. Can't mock in tests
3. Mixing threading + asyncio (potential deadlock)
4. Hidden dependencies

**Solution - Dependency Injection:**

```python
# src/infrastructure/scrapers/browser_pool.py
"""Browser pool without singleton pattern."""

import asyncio
from contextlib import asynccontextmanager
from playwright.async_api import async_playwright, Browser, BrowserContext

class BrowserPool:
    """
    Pool of reusable browser contexts for web scraping.

    NOT a singleton - create one instance and inject it into scrapers.
    Thread-safe using AsyncIO locks (not thread locks).
    """

    def __init__(self, pool_size: int = 3):
        self.pool_size = pool_size
        self._browser: Optional[Browser] = None
        self._contexts: list[BrowserContext] = []
        self._lock = asyncio.Lock()  # AsyncIO lock, not thread lock
        self._playwright = None

    async def __aenter__(self):
        """Async context manager entry."""
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.cleanup()

    async def initialize(self):
        """Start Playwright and create browser."""
        if self._browser is not None:
            return  # Already initialized

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True
        )

    async def cleanup(self):
        """Close all contexts and browser."""
        async with self._lock:
            for context in self._contexts:
                await context.close()
            self._contexts.clear()

            if self._browser:
                await self._browser.close()

            if self._playwright:
                await self._playwright.stop()

    @asynccontextmanager
    async def get_context(self, user_agent: Optional[str] = None):
        """
        Get a browser context from the pool.

        Usage:
            async with browser_pool.get_context() as context:
                page = await context.new_page()
                # ... use page
        """
        async with self._lock:
            if not self._contexts:
                # Create new context
                context = await self._browser.new_context(
                    user_agent=user_agent
                )
                self._contexts.append(context)
            else:
                context = self._contexts.pop(0)

        try:
            yield context
        finally:
            async with self._lock:
                # Return to pool
                self._contexts.append(context)
```

**Usage in Scrapers:**

```python
# src/infrastructure/scrapers/generic_playwright.py
class GenericPlaywrightScraper:
    def __init__(self, browser_pool: BrowserPool):
        """Inject browser pool dependency."""
        self._browser_pool = browser_pool

    async def scrape_jobs(self) -> list[dict]:
        """Scrape using injected browser pool."""
        async with self._browser_pool.get_context() as context:
            page = await context.new_page()
            # ... scraping logic
```

**Dependency Injection in CLI:**

```python
# src/presentation/cli/commands/scraping.py
async def scrape_command(company_name: str, board_id: str):
    """Scrape with dependency injection."""

    # Create browser pool (not singleton)
    async with BrowserPool(pool_size=3) as browser_pool:
        with get_session() as db:
            # Inject dependencies
            scraper = GenericPlaywrightScraper(browser_pool=browser_pool)
            orchestrator = ScrapingOrchestrator(
                db=db,
                scraper_factory=lambda: scraper
            )

            jobs = await orchestrator.scrape_company(company_name, board_id)
```

**Benefits:**
- ✅ No global state
- ✅ Easy to test (can inject mock)
- ✅ Clear dependencies
- ✅ AsyncIO-native (no thread locks)
- ✅ Can create multiple pools if needed

**Testing Example:**

```python
# tests/test_scraper.py
import pytest
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_scraper():
    # Create mock browser pool
    mock_pool = AsyncMock(spec=BrowserPool)

    # Inject into scraper
    scraper = GenericPlaywrightScraper(browser_pool=mock_pool)

    # Test scraper with mocked dependency
    jobs = await scraper.scrape_jobs()

    # Verify mock was called
    mock_pool.get_context.assert_called_once()
```

---

### ✅ Refactor #7: Add Pydantic Validation to JSON Columns
**Effort:** 🟠 5 hours
**Impact:** 🟠 Prevents runtime bugs in DB
**Files:** [src/infrastructure/database/models.py](src/infrastructure/database/models.py)

**Current Issue:**

```python
# Unvalidated JSON columns
class MatchScore(Base):
    tech_stack: Mapped[Optional[dict]] = mapped_column(JSON)
    reasons: Mapped[Optional[dict]] = mapped_column(JSON)
    missing_skills: Mapped[Optional[dict]] = mapped_column(JSON)

# BUG: No schema validation
match_score.tech_stack = {"technolgies": ["Python"]}  # TYPO!
match_score.reasons = "not a dict"  # WRONG TYPE!

# Later access fails
techs = match_score.tech_stack["technologies"]  # KeyError!
```

**Solution - Pydantic Type Decorator:**

```python
# src/infrastructure/database/types.py
"""Custom SQLAlchemy types with Pydantic validation."""

from sqlalchemy import TypeDecorator, String
from pydantic import BaseModel

class PydanticType(TypeDecorator):
    """
    SQLAlchemy type that serializes/deserializes Pydantic models to JSON.

    Provides runtime validation of JSON data stored in database.
    """
    impl = String  # Store as JSON string
    cache_ok = True

    def __init__(self, pydantic_model: type[BaseModel]):
        self.pydantic_model = pydantic_model
        super().__init__()

    def process_bind_param(self, value, dialect):
        """Convert Pydantic model to JSON string for database."""
        if value is None:
            return None

        # Validate with Pydantic
        if not isinstance(value, self.pydantic_model):
            value = self.pydantic_model(**value)  # Validate dict

        return value.json()  # Serialize to JSON string

    def process_result_value(self, value, dialect):
        """Convert JSON string from database to Pydantic model."""
        if value is None:
            return None

        # Deserialize and validate
        return self.pydantic_model.parse_raw(value)
```

**Define Pydantic Schemas:**

```python
# src/infrastructure/database/schemas.py
"""Pydantic schemas for database JSON columns."""

from pydantic import BaseModel, Field

class TechStack(BaseModel):
    """Schema for tech_stack JSON column."""
    technologies: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)

class MatchReasons(BaseModel):
    """Schema for match reasons JSON column."""
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    transferable_skills: list[str] = Field(default_factory=list)
    notes: str = Field(default="")

class CompanyIntelligence(BaseModel):
    """Schema for company intelligence JSON column."""
    size: Optional[str] = None  # "1-10", "11-50", etc.
    industry: Optional[str] = None
    funding_stage: Optional[str] = None
    values: list[str] = Field(default_factory=list)
    culture_keywords: list[str] = Field(default_factory=list)
```

**Update Models:**

```python
# src/infrastructure/database/models.py
from src.infrastructure.database.types import PydanticType
from src.infrastructure.database.schemas import TechStack, MatchReasons

class MatchScore(Base):
    __tablename__ = "match_scores"

    # ... other columns

    # Validated JSON columns
    tech_stack: Mapped[Optional[TechStack]] = mapped_column(
        PydanticType(TechStack)
    )
    reasons: Mapped[Optional[MatchReasons]] = mapped_column(
        PydanticType(MatchReasons)
    )

# Now validation happens automatically!
match_score = MatchScore()

# ✓ Valid
match_score.tech_stack = TechStack(
    technologies=["Python", "TypeScript"],
    frameworks=["FastAPI", "React"]
)

# ✗ ValidationError (typo caught)
match_score.tech_stack = TechStack(technolgies=["Python"])

# ✗ ValidationError (wrong type)
match_score.tech_stack = "not a TechStack"

# ✓ Access is type-safe
techs = match_score.tech_stack.technologies  # list[str]
```

**Benefits:**
- ✅ Runtime validation of JSON data
- ✅ Catches typos and type errors
- ✅ Clear schema documentation
- ✅ Type-safe access in IDE
- ✅ Prevents KeyError bugs

---

## Optional Improvements (Low Priority)

### ✅ Refactor #8: Break Circular Dependencies
**Effort:** 🔴 8-10 hours
**Impact:** 🟠 Improves architecture
**Files:** Multiple

**Current Issue:**

```python
# src/application/scraping/orchestrator.py
def _get_board_detection_service(db):
    # Lazy import to avoid circular dependency
    from src.application.scraping.board_detection import BoardDetectionService
    return BoardDetectionService(db)
```

**Solution - Restructure Modules:**

**Option 1: Extract to Common Module**
```
src/application/
├── common/
│   ├── __init__.py
│   └── interfaces.py  # Shared interfaces
├── scraping/
│   ├── orchestrator.py  # Imports from common
│   └── board_detection.py  # Imports from common
```

**Option 2: Dependency Injection**
```python
# Pass services via constructor instead of lazy import
class ScrapingOrchestrator:
    def __init__(
        self,
        db: Session,
        board_detection: BoardDetectionService  # Inject
    ):
        self.db = db
        self.board_detection = board_detection
```

---

### ✅ Refactor #9: Add Type Stubs for Better IDE Support
**Effort:** 🟡 3 hours
**Impact:** 🟢 Better IDE autocomplete

Create `.pyi` stub files for complex modules:

```python
# src/infrastructure/llm/agents/workflow.pyi
"""Type stubs for workflow module."""

from src.infrastructure.llm.agents.state import AgentState
from langgraph.graph import CompiledGraph

def create_workflow() -> CompiledGraph: ...

async def run_job_workflow(job_url: str) -> AgentState: ...
```

---

### ✅ Refactor #10: Add Integration Tests
**Effort:** 🔴 10-12 hours
**Impact:** 🔴 Confidence in refactors

Create comprehensive integration tests:

```python
# tests/integration/test_scraping_flow.py
@pytest.mark.asyncio
async def test_end_to_end_scraping():
    """Test full scraping flow with real database."""

    async with BrowserPool() as browser_pool:
        with get_session() as db:
            # Create test company
            company = Company(name="Test Corp", careers_url="https://...")
            db.add(company)
            db.commit()

            # Run scraping
            scraper = GenericPlaywrightScraper(browser_pool=browser_pool)
            jobs = await scraper.scrape_jobs()

            # Verify results
            assert len(jobs) > 0
            assert jobs[0]["title"]

            # Verify database
            saved_jobs = db.query(JobPosting).filter_by(
                company_id=company.id
            ).all()
            assert len(saved_jobs) == len(jobs)
```

---

## Implementation Timeline

### Week 1: Quick Wins
- **Day 1:** Refactor #1 (Constants) + Refactor #2 (Documentation)
- **Day 2-3:** Refactor #3 (Pydantic for AgentState)
- **Day 4-5:** Refactor #4 (Retry Manager)

### Week 2: Medium Priority
- **Day 1-2:** Refactor #5 (Split CLI)
- **Day 3-4:** Refactor #6 (Dependency Injection)
- **Day 5:** Refactor #7 (Pydantic for DB)

### Week 3: Testing & Polish
- **Day 1-2:** Add integration tests
- **Day 3:** Fix any bugs from refactors
- **Day 4-5:** Documentation + code review

---

## Testing Strategy

### Before Refactoring
1. **Run existing tests:**
   ```bash
   ./venv/bin/pytest tests/ -v
   ```

2. **Create baseline:**
   ```bash
   # Scrape a known company
   python -m src.cli scrape "GitLab" "gitlab"

   # Export results
   python -m src.cli export --output baseline.csv
   ```

### After Each Refactor
1. **Run tests again:**
   ```bash
   ./venv/bin/pytest tests/ -v
   ```

2. **Verify CLI still works:**
   ```bash
   python -m src.cli scrape "GitLab" "gitlab"
   python -m src.cli match
   python -m src.cli list --min-score 70
   ```

3. **Compare results:**
   ```bash
   python -m src.cli export --output after-refactor.csv
   diff baseline.csv after-refactor.csv
   ```

---

## Rollback Plan

If a refactor breaks something:

1. **Git reset:**
   ```bash
   git log --oneline  # Find last working commit
   git reset --hard <commit-hash>
   ```

2. **Cherry-pick good changes:**
   ```bash
   git cherry-pick <commit-hash>  # Pick specific commits
   ```

3. **Feature flags (if complex):**
   ```python
   # config.py
   USE_NEW_RETRY_MANAGER = os.getenv("USE_NEW_RETRY_MANAGER", "false") == "true"

   # In code
   if USE_NEW_RETRY_MANAGER:
       retry_manager = RetryManager(config)
   else:
       # Old logic
   ```

---

## Success Metrics

### Code Quality
- ✅ Pylint score > 8.0
- ✅ MyPy type coverage > 80%
- ✅ Test coverage > 70%

### Maintainability
- ✅ Largest file < 500 LOC
- ✅ Cyclomatic complexity < 10 per function
- ✅ No circular dependencies

### Functionality
- ✅ All existing tests pass
- ✅ CLI commands work unchanged
- ✅ Scraping produces same results

---

## Conclusion

These refactors will make the codebase:
- **More approachable** for frontend developers
- **Easier to test** with dependency injection
- **Less error-prone** with Pydantic validation
- **More maintainable** with smaller, focused files

Start with **Quick Wins** (Week 1) to build momentum, then tackle **Medium Priority** refactors (Week 2). The improvements compound - each refactor makes the next one easier.

**Total effort: 2-3 weeks** (part-time) or **1 week** (full-time focus)

Good luck! 🚀
