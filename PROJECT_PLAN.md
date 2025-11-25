# Job Intelligence System - Project Plan

## Overview

A multi-agent system for automated job search, analysis, and matching. Built with Python, SQLAlchemy, and (future) LangGraph + Ollama.

---

## Phase 1: Core Functionality (MVP) ✅ **COMPLETE**

**Status**: Production Ready

### Goals

Build a working job scraper and matcher with manual operation via CLI.

### Features Implemented

1. **Database Layer**
   - SQLite with SQLAlchemy ORM
   - 7 tables: companies, job_postings, match_scores, user_profile, scrape_history, user_interactions, company_intelligence
   - Proper relationships and indexes

2. **Job Scraping**
   - Greenhouse API integration
   - HTTP client with proper headers
   - HTML parsing with BeautifulSoup
   - Error handling and retry logic
   - Scrape history tracking

3. **Job Matching**
   - Simple keyword-based matcher (no AI)
   - Weighted scoring: 40% skills, 30% role, 20% location, 10% salary
   - Dealbreaker keywords (avoid_keywords)
   - Must-have keywords (must_have_keywords)
   - Score breakdown per category

4. **CLI Interface**
   - `init` - Initialize database
   - `scrape` - Scrape jobs from companies
   - `match` - Match jobs against profile
   - `list` - Display matches with filtering
   - `show` - Show detailed job info
   - `export` - Export to CSV
   - `stats` - View database statistics

5. **Configuration**
   - YAML-based user profile (config/profile.yaml)
   - Environment variables via .env
   - Pydantic settings validation
   - Profile loading script

6. **Testing**
   - pytest framework
   - Test coverage for matchers
   - Test fixtures

### Technical Stack

```txt
sqlalchemy>=2.0.0          # Database ORM
httpx>=0.26.0              # HTTP client
beautifulsoup4>=4.12.0     # HTML parsing
lxml>=5.1.0                # XML parser
typer>=0.9.0               # CLI framework
rich>=13.7.0               # Terminal formatting
python-dotenv>=1.0.0       # Environment config
pydantic>=2.5.0            # Data validation
pydantic-settings>=2.1.0   # Settings management
pyyaml>=6.0.1              # YAML parsing
pytest>=7.4.0              # Testing
black>=24.1.0              # Code formatting
```

### Architecture

```
User → CLI (Typer) → Database (SQLAlchemy) → SQLite
              ↓
        Scraper (httpx + BeautifulSoup)
              ↓
        Parser (regex-based)
              ↓
        Matcher (keyword-based)
```

### Limitations

- No AI/LLMs - pure keyword matching
- Single job board support (Greenhouse only)
- Manual operation required
- No scheduling or automation
- No integration with external tools

---

## Phase 2: Intelligence Layer 🚧 **PLANNED**

**Status**: Not Started

### Goals

Replace simple parsers/matchers with LangGraph multi-agent system powered by local LLMs.

### Features to Add

1. **LangGraph Multi-Agent System**
   - **Coordinator Agent**: Orchestrates workflow
   - **Scraper Agent**: Intelligent scraping with fallbacks
   - **Parser Agent**: LLM-powered job parsing
   - **Matcher Agent**: AI-based job matching with reasoning
   - **Company Intelligence Agent**: Gather company data

2. **Local LLM Integration (Ollama)**
   - Run Ollama locally on M4 Mac
   - Model: Qwen2.5:7b or Llama 3.2:3b
   - Structured output for parsing
   - Prompt engineering for accuracy
   - Token optimization

3. **Intelligent Job Parsing**
   - Extract tech stack with confidence scores
   - Identify experience requirements
   - Parse salary ranges (even informal mentions)
   - Detect remote policy nuances
   - Classify role level (junior/mid/senior/staff)

4. **Smart Matching**
   - LLM-based semantic similarity
   - Reasoning for match scores
   - Identify transferable skills
   - Detect misaligned requirements
   - Explain why a job matches/doesn't match

5. **Company Intelligence**
   - Scrape company info from website
   - Engineering blog analysis
   - Tech stack detection
   - Company size/stage estimation
   - Culture/values extraction

### Technical Stack (Additional)

```txt
langchain>=0.1.0           # LLM orchestration
langgraph>=0.0.20          # Multi-agent graphs
ollama>=0.1.6              # Local LLM client
```

### Architecture

```
User → CLI → LangGraph Coordinator
              ↓
    ┌─────────┴─────────┐
    ↓                   ↓
Scraper Agent      Parser Agent
    ↓                   ↓
Company Intel      Matcher Agent
    ↓                   ↓
         Database ← Results
```

### Implementation Steps

1. **Setup Ollama**
   ```bash
   brew install ollama
   ollama pull qwen2.5:7b
   ollama pull llama3.2:3b
   ```

2. **Create Agent Architecture**
   - Define LangGraph workflow
   - Create agent base classes
   - Implement coordinator logic
   - Add state management

3. **Implement Agents**
   - Scraper: Enhanced error handling, fallback strategies
   - Parser: LLM prompts for structured extraction
   - Matcher: Semantic matching with reasoning
   - Company Intel: Website scraping + analysis

4. **Optimize Performance**
   - Caching for LLM responses
   - Batch processing where possible
   - Parallel agent execution
   - Token usage optimization

5. **Testing**
   - Unit tests for each agent
   - Integration tests for workflow
   - Benchmark accuracy vs Phase 1
   - Performance profiling

### Expected Improvements

- **Parsing Accuracy**: 95%+ (vs ~70% regex)
- **Match Quality**: Semantic understanding vs keyword matching
- **Company Insights**: Automatic company research
- **Explainability**: Detailed reasoning for scores

---

## Phase 3: Automation & Integration 🔮 **PLANNED**

**Status**: Not Started

### Goals

Automate the job search workflow and integrate with productivity tools.

### Features to Add

1. **Scheduled Scraping**
   - Daily automated scraping (6 AM)
   - Configurable per-company schedules
   - Retry failed scrapes
   - Email notifications on errors

2. **Change Detection**
   - Detect new job postings
   - Detect closed/removed jobs
   - Track job description changes
   - Alert on updates to matched jobs

3. **Todoist Integration**
   - Auto-create tasks for high matches (85+)
   - Include job details in task description
   - Set due dates
   - Add labels (company, score tier)
   - Link to job posting

4. **Notion Integration**
   - Sync jobs to Notion database
   - Track application status
   - Store notes and research
   - Timeline view of applications
   - Custom properties per company

5. **Background Service**
   - Run as daemon/service
   - Health checks
   - Logging and monitoring
   - Graceful shutdown

### Technical Stack (Additional)

```txt
apscheduler>=3.10.4        # Scheduled tasks
todoist-api-python>=2.1.4  # Todoist integration
notion-client>=2.2.1       # Notion integration
```

### Architecture

```
APScheduler (cron)
    ↓
Scraper (daily)
    ↓
Matcher (automatic)
    ↓
High matches (85+) → Todoist Task
    ↓
All matches → Notion Database
    ↓
Email Notifications (new/errors)
```

### Implementation Steps

1. **Scheduling System**
   - Create background service
   - Configure APScheduler
   - Add job definitions
   - Implement error handling

2. **Change Detection**
   - Compare job snapshots
   - Hash-based change detection
   - Store job history
   - Generate change reports

3. **Todoist Integration**
   - API authentication
   - Task creation logic
   - Template for task content
   - Error handling

4. **Notion Integration**
   - Database schema design
   - Sync logic (create/update)
   - Handle rate limits
   - Batch operations

5. **Service Deployment**
   - systemd unit file (Linux)
   - launchd plist (macOS)
   - Docker container option
   - Health monitoring

### Configuration Example

```yaml
scheduling:
  enabled: true
  scrape_time: "06:00"  # 6 AM daily
  timezone: "Europe/Lisbon"

integrations:
  todoist:
    enabled: true
    min_score: 85
    project_name: "Job Applications"

  notion:
    enabled: true
    database_id: "xxx"
    sync_all: true
```

---

## Future Enhancements 💡

Ideas for future development:

### Job Board Support
- LinkedIn scraper
- Indeed scraper
- AngelList scraper
- Company-specific boards

### Advanced AI Features
- Resume tailoring suggestions
- Cover letter generation
- Interview question prediction
- Salary negotiation insights

### Collaboration
- Share job lists with friends
- Team job search coordination
- Referral tracking

### Mobile Experience
- React Native app
- Push notifications
- Quick job review interface

### Advanced Analytics
- Market insights
- Career path recommendations
- Skill gap analysis
- Salary benchmarking

---

## Migration Path

### From Phase 1 → Phase 2

1. Keep existing scrapers working
2. Add LangGraph agents alongside
3. Feature flag to switch between modes
4. Compare results before full switch
5. Deprecate simple parsers/matchers

### From Phase 2 → Phase 3

1. CLI continues to work
2. Add service layer
3. Scheduling is opt-in
4. Integrations are opt-in
5. CLI for manual overrides

---

## Development Guidelines

### Code Style
- Black for formatting
- Type hints everywhere
- Docstrings for public APIs
- pytest for testing

### Commit Messages
```
feat: add LangGraph coordinator agent
fix: handle missing salary data in parser
docs: update setup instructions
test: add matcher accuracy tests
refactor: extract parsing logic to agents
```

### Branching Strategy
```
main          # Production-ready code
develop       # Integration branch
feature/*     # New features
fix/*         # Bug fixes
```

### Testing Requirements
- Unit tests for all agents
- Integration tests for workflows
- E2E tests for critical paths
- Minimum 80% coverage

---

## Success Metrics

### Phase 1 (Current)
- ✅ Can scrape jobs from Greenhouse
- ✅ Can match against user profile
- ✅ Can export to CSV
- ✅ Score accuracy: ~70%

### Phase 2 (Target)
- Parsing accuracy: 95%+
- Match relevance: user validation
- Company insights: automated
- LLM response time: <2s per job

### Phase 3 (Target)
- Zero manual scraping needed
- Todoist tasks created automatically
- Notion database always in sync
- 99% uptime for service

---

## Timeline Estimates

**Disclaimer**: These are rough estimates for solo development. Actual time may vary.

### Phase 2: Intelligence Layer
- **Estimated**: 3-4 weeks
- Setup Ollama + LangChain: 2 days
- Agent architecture: 1 week
- Parser agent: 3 days
- Matcher agent: 3 days
- Company intel agent: 5 days
- Testing & optimization: 1 week

### Phase 3: Automation
- **Estimated**: 2-3 weeks
- Scheduling system: 3 days
- Change detection: 2 days
- Todoist integration: 3 days
- Notion integration: 3 days
- Service deployment: 2 days
- Testing: 1 week

**Total**: 5-7 weeks for Phases 2-3

---

## Resources & References

### Documentation
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/)
- [LangChain Docs](https://python.langchain.com/)
- [LangGraph Guide](https://langchain-ai.github.io/langgraph/)
- [Ollama Models](https://ollama.ai/library)

### Inspiration
- [job-scraper projects on GitHub](https://github.com/topics/job-scraper)
- [LangGraph examples](https://github.com/langchain-ai/langgraph/tree/main/examples)

### Tools
- [Greenhouse API Docs](https://developers.greenhouse.io/)
- [Todoist API](https://developer.todoist.com/)
- [Notion API](https://developers.notion.com/)

---

## Questions & Decisions

### Phase 2 Decisions Needed
- [ ] Which Ollama model? Qwen2.5:7b vs Llama 3.2:3b
- [ ] How to handle LLM failures? Fallback to Phase 1?
- [ ] Caching strategy for LLM responses?
- [ ] How often to re-parse existing jobs?

### Phase 3 Decisions Needed
- [ ] Email provider for notifications?
- [ ] How to handle Todoist/Notion API rate limits?
- [ ] Run as systemd service vs Docker container?
- [ ] Backup strategy for SQLite database?

---

## Contributing

This is a personal project, but contributions are welcome:

1. **Bug Reports**: Open GitHub issues
2. **Feature Requests**: Discuss in issues first
3. **Pull Requests**: Fork, branch, PR with tests
4. **Documentation**: Improvements always welcome

---

**Version**: 0.2.0 (Phase 2 In Progress)
**Last Updated**: November 25, 2025
**Status**: Phase 1 ✅ | Phase 2 🚧 | Phase 3 🔮
