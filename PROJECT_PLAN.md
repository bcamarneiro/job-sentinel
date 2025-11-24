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

## Phase 4: Chat Interface 💬 **PLANNED**

**Status**: Not Started

### Goals

Build a conversational interface via Telegram or Slack for managing job search on-the-go.

### Why Chat Instead of Web?

- **Simpler**: No frontend to build/maintain
- **Mobile-first**: Already optimized for phones
- **Notifications**: Push notifications built-in
- **Quick interactions**: Ask questions, get instant responses
- **Lower friction**: No login, just message the bot

### Features to Add

1. **Telegram Bot** (Primary)
   - `/start` - Initialize and get help
   - `/jobs` - List top matches
   - `/job <id>` - Get job details
   - `/scrape <company>` - Trigger scrape
   - `/profile` - View/edit profile
   - `/stats` - Get statistics
   - `/export` - Get CSV via file upload
   - Inline buttons for actions (Apply, Skip, Save)

2. **Slack Bot** (Alternative)
   - Slash commands for all operations
   - Interactive messages with buttons
   - Thread replies for detailed info
   - Channel notifications for new matches
   - DM for personal preferences

3. **Conversational Features**
   - Natural language queries: "Show me React jobs in Portugal"
   - Quick filters: "Only remote jobs over 80k"
   - Job comparisons: "Compare job 5 and job 8"
   - Company research: "Tell me about GitLab"

4. **Notifications**
   - Daily digest of new matches
   - Instant alerts for 85+ scores
   - Job closing reminders
   - Application deadline alerts

### Technical Stack (Additional)

```txt
# Option 1: Telegram
python-telegram-bot>=20.0  # Telegram bot library

# Option 2: Slack
slack-sdk>=3.23.0          # Slack bot library
slack-bolt>=1.18.0         # Slack app framework

# Both can coexist!
```

### Architecture

```
Telegram/Slack App
    ↓ Webhook/Polling
Bot Handler (FastAPI)
    ↓
Business Logic Layer
    ↓
SQLAlchemy + SQLite
    ↓
LangGraph Agents (Phase 2)
```

### Implementation Steps

#### Telegram Bot

1. **Setup**
   ```bash
   # Create bot via @BotFather on Telegram
   # Get API token
   pip install python-telegram-bot
   ```

2. **Core Commands**
   - `/start` - Welcome + quick setup
   - `/jobs` - List matches (with pagination)
   - `/job <id>` - Detailed view with inline buttons
   - `/scrape <company> <board_id>` - Trigger scrape

3. **Interactive Elements**
   - Inline keyboards for actions
   - Callback queries for button clicks
   - Conversation handlers for multi-step flows
   - File uploads for CSV export

4. **Advanced Features**
   - Natural language processing (simple)
   - Saved searches/filters
   - Job sharing
   - Voice commands (future)

#### Slack Bot

1. **Setup**
   ```bash
   # Create app on api.slack.com
   # Configure OAuth & permissions
   pip install slack-sdk slack-bolt
   ```

2. **Slash Commands**
   - `/jobs` - List matches
   - `/job <id>` - Details
   - `/scrape <company>` - Trigger scrape
   - `/profile` - Edit profile

3. **Interactive Messages**
   - Block Kit UI components
   - Action buttons (Apply, Skip, Save)
   - Modal dialogs for forms
   - Thread replies for context

4. **Channel Integration**
   - Post new high matches to channel
   - Team collaboration features
   - Shared job lists

### Example Interactions

**Telegram:**
```
You: /jobs
Bot: 🎯 Top 5 Matches (85+)

     [1] Senior Frontend - GitLab (92) 💰
     [2] Staff Engineer - Stripe (88)
     [3] Frontend Lead - Coinbase (86)

     ⬅️ Prev | Next ➡️

You: /job 1
Bot: 🎯 Senior Frontend Engineer
     📍 Remote (EU) | 💰 €80k-120k
     🏢 GitLab | ⭐ 92/100

     Match Reasons:
     ✅ React, TypeScript, Node.js
     ✅ Remote-first company
     ✅ Senior level aligned

     🔗 Apply Now  📋 Save  ⏭️ Skip
```

**Natural Language:**
```
You: Show me remote React jobs over 85
Bot: Found 3 matches:
     1. GitLab - Senior Frontend (92)
     2. Stripe - Staff Engineer (88)
     3. Coinbase - Frontend Lead (86)

You: Tell me more about GitLab
Bot: 🏢 GitLab

     • Tech Stack: Ruby, Go, Vue.js, PostgreSQL
     • Remote: 100% remote, worldwide
     • Size: ~2,000 employees
     • Stage: Public company (GTLB)

     Recent engineering blog posts:
     - "Building for Scale"
     - "Remote Work Culture"
```

### Bot Configuration

```yaml
# config/bot.yaml
telegram:
  enabled: true
  token: ${TELEGRAM_BOT_TOKEN}
  daily_digest_time: "08:00"
  instant_alerts_min_score: 85

slack:
  enabled: false
  token: ${SLACK_BOT_TOKEN}
  channel: "#job-alerts"

notifications:
  new_matches: true
  job_closed: true
  application_deadlines: true
```

### Deployment

**Simple:**
```bash
# Run bot alongside service
python -m src.bot.telegram &
python -m src.service &
```

**Production:**
```bash
# systemd service
sudo systemctl start job-sentinel-bot
sudo systemctl start job-sentinel-service
```

**Docker:**
```yaml
# docker-compose.yml
services:
  bot:
    build: .
    command: python -m src.bot.telegram
    environment:
      - TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}

  service:
    build: .
    command: python -m src.service
```

---

## Future Enhancements 💡

Ideas for beyond Phase 4:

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

### From Phase 3 → Phase 4

1. Bot runs alongside CLI/service
2. Shared business logic
3. Bot is mobile-first interface
4. CLI remains for advanced users
5. Both interfaces coexist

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

### Phase 4 (Target)
- Bot responds to commands instantly
- Natural language understanding working
- Daily digests delivered reliably
- Support for 10+ users (personal use + friends)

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

### Phase 4: Chat Interface
- **Estimated**: 1-2 weeks
- Telegram bot setup: 2 days
- Core commands: 3 days
- Interactive elements: 2 days
- Notifications: 2 days
- Testing: 2 days
- Optional Slack bot: +3 days

**Total**: 6-9 weeks for Phases 2-4

---

## Resources & References

### Documentation
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/)
- [LangChain Docs](https://python.langchain.com/)
- [LangGraph Guide](https://langchain-ai.github.io/langgraph/)
- [Ollama Models](https://ollama.ai/library)
- [python-telegram-bot](https://docs.python-telegram-bot.org/)
- [Slack Bolt Python](https://slack.dev/bolt-python/)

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

### Phase 4 Decisions Needed
- [ ] Telegram vs Slack vs both?
- [ ] Webhook vs polling for bot?
- [ ] How to handle multi-user auth/isolation?
- [ ] Natural language parsing approach (simple regex vs LLM)?

---

## Contributing

This is a personal project, but contributions are welcome:

1. **Bug Reports**: Open GitHub issues
2. **Feature Requests**: Discuss in issues first
3. **Pull Requests**: Fork, branch, PR with tests
4. **Documentation**: Improvements always welcome

---

**Version**: 0.1.0 (Phase 1 Complete)
**Last Updated**: November 24, 2025
**Status**: Phase 1 ✅ | Phase 2-4 🔮 Planned
