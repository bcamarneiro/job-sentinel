# Job Sentinel 🔍

## An experimental meta-project: Building an LLM-powered application using LLM assistance

> This project exists to answer a question: Can I understand how to build software with LLMs by actually building software with LLMs?

## What Is This?

Job Sentinel is a **learning experiment** that explores LLM-assisted development by creating a job scraping and matching system. The interesting part isn't the job search tool itself—it's the meta-nature of the project:

- **Built by**: Claude Code (Anthropic's LLM)
- **Built for**: Understanding if LLM-powered development is comprehensible
- **Built with**: LLMs for parsing, matching, and scraping (Ollama + LangGraph)

Think of it as "turtles all the way down" but for AI development.

## The Experiment

### Research Question

> If I build an application using an LLM assistant, where the application itself uses LLMs to solve problems, can I understand what I've built?

### Hypothesis

Modern LLMs can help developers create complex systems without requiring deep expertise in every layer of the stack.

### Method

1. Use Claude Code to architect and implement a multi-layered Python application
2. Use local LLMs (via Ollama) to power the application's core functionality
3. Build something real enough to test, but simple enough to understand
4. Document the journey and complexity honestly

## What Actually Got Built

A job search automation tool with:

**Frontend**: Streamlit GUI with 7 pages

- Browse jobs, manage companies, configure scraping, track matches

**Backend**: Clean architecture with 4 layers

- Domain models, application services, infrastructure, presentation

**LLM Agents**: LangGraph multi-agent workflow

- Parser agent (extract job data from HTML)
- Matcher agent (score jobs against your profile)
- Coordinator agent (orchestrate workflows)
- Discovery agent (find new companies)

**Scrapers**: Support for 4+ job board platforms

- Greenhouse, Lever, Workable, BambooHR
- Generic LLM-powered scraper with Playwright fallback

**Data**: SQLite database with optional PostgreSQL support

- Companies, job postings, match scores, user profiles

## Quick Start (To See It Work)

```bash
# One-time setup
./setup.sh

# Launch the app
python3 run_job_sentinel.py
# Browser opens at http://localhost:8501

# Follow the first-time wizard
# - Add your skills
# - Add companies to track
# - Run your first scrape
```

**What you'll need:**

- Python 3.11+
- Ollama (for LLM-powered features)
- Models: `deepseek-r1:8b` (parser) and `llama3.3:70b` (coordinator)

## Project Structure (Learning Reference)

```plaintext
job-sentinel/
├── app.py                          # Streamlit entry point
├── pages/                          # 7 UI pages + 3 setup wizard pages
│   ├── 1_📋_Jobs.py               # Browse and filter matched jobs
│   ├── 2_🏢_Companies.py          # Manage company URLs
│   ├── 3_⚙️_Scraping.py          # Scraping job management
│   ├── 4_👤_Profile.py            # Configure skills/preferences
│   └── ...
│
├── src/                           # Core application (86 files, ~14.7K LOC)
│   ├── core/                      # Domain layer (Clean Architecture)
│   │   ├── domain/                # Business entities
│   │   ├── interfaces/            # Repository contracts
│   │   └── exceptions/            # Custom error hierarchy
│   │
│   ├── application/               # Use cases & business logic
│   │   ├── scraping/              # Orchestration + board detection
│   │   ├── matching/              # Job matching service
│   │   ├── discovery/             # Company discovery
│   │   └── ...
│   │
│   ├── infrastructure/            # External concerns
│   │   ├── database/              # SQLAlchemy models
│   │   ├── llm/agents/            # LangGraph workflow (5 agents)
│   │   ├── scrapers/              # ATS-specific scrapers
│   │   ├── workers/               # Background job workers
│   │   └── cache/                 # Board detection caching
│   │
│   └── cli/                       # Typer CLI commands
│
├── tests/                         # 88+ tests (2.7K LOC)
│   ├── agents/                    # Agent unit tests
│   ├── integration/               # End-to-end tests
│   └── ...
│
├── docs/                          # Implementation guides
│   ├── ERROR_HANDLING.md          # Custom exception patterns
│   ├── POSTGRESQL_MIGRATION.md    # Database migration guide
│   ├── LOGGING.md                 # Observability setup
│   └── ...
│
└── data/jobs.db                   # SQLite database (created on first run)
```

## Complexity Hotspots (For Learning)

If you're trying to understand this codebase, start with these areas:

### 🟢 **Easy** - Good starting points

- `src/core/domain/` - Simple data classes
- `pages/` - Streamlit UI code (mostly straightforward)
- `src/cli/` - CLI commands (clear input/output)

### 🟡 **Medium** - Requires Python familiarity

- `src/application/` - Business logic services
- `src/infrastructure/database/` - SQLAlchemy ORM models
- `src/infrastructure/scrapers/` - HTTP scraping logic

### 🔴 **Hard** - Advanced patterns

- `src/infrastructure/llm/agents/` - LangGraph multi-agent workflow
- `src/application/scraping/orchestrator.py` - Async queue management
- `src/application/scraping/board_detection.py` - Strategy pattern with regex

See [COMPLEXITY_ANALYSIS.md](COMPLEXITY_ANALYSIS.md) for detailed breakdowns.

## CLI Commands (Reference)

```bash
# Initialize database
python -m src.cli init

# Scraping
python -m src.cli scrape "Company Name" "board-id"
python -m src.cli discover              # Find companies in your stack

# Matching
python -m src.cli match                 # Score all unmatched jobs
python -m src.cli list --min-score 70   # List top matches
python -m src.cli show <job-id>         # View job details

# Export
python -m src.cli export --output jobs.csv
python -m src.cli stats                 # View database stats
```

## Configuration

Profile settings are stored in the database (editable via GUI), but you can also use YAML:

```yaml
# config/profile.yaml
skills:
  - Python
  - React
  - PostgreSQL

preferences:
  remote_only: true
  min_salary: 120000
  exclude_keywords:
    - PHP
    - Windows

desired_roles:
  - Backend Engineer
  - Full Stack Engineer
```

Environment variables (`.env`):

```bash
DATABASE_URL=sqlite:///data/jobs.db
OLLAMA_BASE_URL=http://localhost:11434
TELEGRAM_BOT_TOKEN=your_token       # Optional notifications
```

## How It Actually Works

**Job Matching Algorithm** (0-100 score):

- 40%: Skills match (your skills vs job requirements)
- 30%: Tech stack (preferred technologies in job)
- 15%: Remote policy match
- 10%: Location preference
- 5%: Experience level

**LLM Workflow**:

1. Parser Agent extracts structured data from HTML chaos
2. Coordinator routes to appropriate scraper or fallback
3. Matcher Agent scores each job against your profile
4. Results saved to database for filtering/export

## Documentation Deep Dives

If you want to understand specific aspects:

- [PROJECT_AUDIT_2025-01-28.md](PROJECT_AUDIT_2025-01-28.md) - Comprehensive technical audit
- [COMPLEXITY_ANALYSIS.md](COMPLEXITY_ANALYSIS.md) - Code complexity breakdown for learners
- [UX_CRITIQUE.md](UX_CRITIQUE.md) - Honest assessment of over-engineering
- [GUI_IMPLEMENTATION_GUIDE.md](GUI_IMPLEMENTATION_GUIDE.md) - Streamlit UI patterns
- [docs/ERROR_HANDLING.md](docs/ERROR_HANDLING.md) - Exception design patterns
- [docs/POSTGRESQL_MIGRATION.md](docs/POSTGRESQL_MIGRATION.md) - Moving beyond SQLite

## Learnings & Reflections

### What Worked

✅ **Clean Architecture**: Layer separation made the codebase navigable
✅ **LangGraph**: Multi-agent coordination actually solved real parsing problems
✅ **Streamlit**: Rapid UI prototyping without frontend complexity
✅ **Type Hints**: Made the codebase self-documenting

### What's Over-Engineered

⚠️ **Too many scrapers**: Could have just used the LLM fallback for everything
⚠️ **Caching complexity**: Board detection cache adds cognitive overhead
⚠️ **Worker system**: Background jobs are overkill for personal use
⚠️ **CLI + GUI**: Pick one interface, not both

See [UX_CRITIQUE.md](UX_CRITIQUE.md) for the full unfiltered assessment.

## Troubleshooting

**"No module named 'src'"**: Run `python -m src.cli`, not `python src/cli.py`

**"No jobs found"**: Check company URL in GUI → Companies page. Test scraping there.

**Database errors**: Delete `data/jobs.db` and run `python -m src.cli init`

**Ollama connection failed**: Make sure Ollama is running (`ollama list`)

## Development Status

**Current State**: Functionally complete experiment

This is **not** a production-ready job search tool. It's a learning project that happens to work. The value is in understanding how LLMs can assist development, not in the job search capabilities themselves.

### What's Implemented

- ✅ Scraping from 4+ ATS platforms
- ✅ LLM-powered parsing fallback
- ✅ Semantic job matching
- ✅ Web GUI with 7 pages
- ✅ CLI interface
- ✅ PostgreSQL support
- ✅ 88+ tests

### What's Intentionally Missing

- ❌ Automated scheduling (use cron if you want this)
- ❌ Email/Slack notifications (integrations exist but untested)
- ❌ Multi-user support (single-user SQLite is fine)
- ❌ Authentication (local tool, no need)
- ❌ Production deployment guides (not the point)

## The Meta-Question

**Did I understand what I built?**

Partially. The LLM assistant (Claude Code) helped create a sophisticated system I wouldn't have built alone. But understanding it required:

- Reading 14K+ lines of generated code
- Debugging runtime errors
- Questioning architectural decisions
- Simplifying over-engineered parts

The answer: **LLMs lower the barrier to building complex systems, but understanding still requires effort.** They're powerful coding partners, not magic wands.

## License

MIT - Do whatever you want with this experiment.
