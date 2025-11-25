# Job Sentinel 🔍

Automated job scraping and matching system. Scrapes company career pages, scores jobs against your profile, and shows you the best matches.

## Quick Start

```bash
# Setup
./setup.sh
vim config/profile.yaml  # Add your skills
source venv/bin/activate
python scripts/init_profile.py

# Use GUI (recommended)
streamlit run app.py

# Or use CLI
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli match
python -m src.cli list --min-score 70
```

## Features

**Web GUI** (Streamlit):

- Browse and filter jobs
- Manage company URLs (fix broken scrapers)
- Monitor scraping progress
- Configure your profile

**CLI**:

- Scrape jobs from company career pages
- Score jobs against your skills/preferences
- Export matches to CSV

**Supported ATS**:

- Greenhouse
- Lever
- Workable
- BambooHR
- Generic (LLM-powered fallback with Playwright)

## Project Structure

```plaintext
job-sentinel/
├── app.py                    # GUI entry point
├── pages/                    # Streamlit pages
├── scripts/                  # Batch scraping
├── src/
│   ├── cli/                 # CLI commands
│   ├── database/            # SQLAlchemy models
│   ├── scrapers/            # ATS scrapers
│   ├── matchers/            # Job matching
│   └── agents/              # LangGraph workflows
├── tests/
├── config/profile.yaml      # Your skills/preferences
└── data/jobs.db            # SQLite database
```

## CLI Commands

```bash
# Initialize
python -m src.cli init                    # Create database

# Scraping
python -m src.cli scrape "Company" "board-id"
python -m src.cli discover                # Find companies

# Matching
python -m src.cli match                   # Score all jobs
python -m src.cli list [--min-score 70]  # List matches
python -m src.cli show <job-id>          # Job details

# Export
python -m src.cli export --output jobs.csv
python -m src.cli stats                   # View statistics
```

## Configuration

### Profile (`config/profile.yaml`)

```yaml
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

### Environment (`.env`)

```bash
DATABASE_URL=sqlite:///data/jobs.db
OLLAMA_BASE_URL=http://localhost:11434  # For LLM scraper
TELEGRAM_BOT_TOKEN=your_token           # Optional
TELEGRAM_CHAT_ID=your_chat_id          # Optional
```

## How Matching Works

Jobs are scored 0-100 based on:

- **Skills match** (40%): Your skills vs job requirements
- **Tech stack** (30%): Preferred technologies
- **Remote policy** (15%): Remote/hybrid/onsite preference
- **Location** (10%): Geographic match
- **Experience** (5%): Seniority level

**Score ranges**:

- 80-100: Excellent match
- 60-79: Good match
- 40-59: Fair match
- 0-39: Poor match

## Troubleshooting

**No module 'src'**: Run `python -m src.cli` not `python src/cli.py`

**No jobs found**: Check company URL in GUI → Companies page. Test scraping there.

**Database errors**: Delete `data/jobs.db` and run `python -m src.cli init`

**Virtual environment**: Always run `source venv/bin/activate` first

## Documentation

- [GUI Guide](GUI_README.md) - Streamlit interface details
- [Project Plan](PROJECT_PLAN.md) - Roadmap and architecture
- [docs/](docs/) - Setup guides for specific features

## What's Next

Current phase: **Phase 1 MVP** ✅

- ✅ Scraping from ATS platforms
- ✅ Keyword-based matching
- ✅ Web GUI
- ✅ CSV export

Future phases:

- Phase 2: AI-powered job parsing (LangGraph agents)
- Phase 3: Automated scheduling + integrations

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for details.

### Phase 2 Progress

This project is currently in **Phase 2** development - Intelligence Layer:

**Completed**:

- ✅ LangGraph multi-agent architecture
- ✅ Parser Agent (AI-powered job parsing)
- ✅ Matcher Agent (semantic job matching)
- ✅ Company Intelligence Agent (web scraping + analysis)
- ✅ Coordinator Agent (workflow orchestration)
- ✅ Discovery & Finder agents

**In Progress**:

- 🚧 CLI integration of agents
- 🚧 Testing and benchmarking AI vs keyword matching

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for full roadmap.

## License

MIT
