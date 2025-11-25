# Job Intelligence System

An automated multi-agent system for finding, analyzing, and matching job opportunities to your profile.

## 🎯 What Is This?

An **automated job search system** that:
1. **Scrapes** job postings from company career pages
2. **Scores** them against your profile (skills, preferences)
3. **Shows** you the best matches
4. **Exports** results for easy review

Think of it as a **smart job aggregator that knows what you want**.

---

## 📊 Current Status: Phase 1 MVP ✅

**What works now:**
- ✅ Scrape jobs from Greenhouse-powered companies
- ✅ Score jobs against your profile (keyword matching)
- ✅ View matches in terminal
- ✅ Export to CSV

**⚠️ Important**: No AI/LLMs are used yet! Phase 1 uses simple keyword matching and regex parsing. It's fast, works offline, and doesn't require Ollama.

**Future Phases** (not yet built):
- Phase 2: AI-powered parsing with local LLMs (LangChain/LangGraph + Ollama)
- Phase 3: Automated scheduling + Todoist/Notion integration
- Phase 4: Web dashboard

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the complete roadmap.

---

## ⚡ Super Quick Start (5 minutes)

```bash
# 1. Setup (one time)
./setup.sh

# 2. Edit your preferences
vim config/profile.yaml
# (Add your skills, set remote preference, etc.)

# 3. Save profile
source venv/bin/activate
python scripts/init_profile.py

# 4. Scrape some jobs
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli scrape "Stripe" "stripe"

# 5. Match & view
python -m src.cli match
python -m src.cli list --min-score 85

# 6. Export to spreadsheet
python -m src.cli export --output jobs.csv
```

**Done!** Open `jobs.csv` to see your matches.

---

## 📁 Project Structure

```plaintext
job-sentinel/
├── app.py                      # Streamlit GUI entry point
├── pages/                      # Streamlit multi-page app
│   ├── 1_📋_Jobs.py           # Browse and filter jobs
│   ├── 2_🏢_Companies.py      # Manage company URLs
│   ├── 3_⚙️_Scraping.py       # Monitor scraping progress
│   └── 4_👤_Profile.py        # Configure user profile
├── src/
│   ├── cli/                   # Command-line interface
│   ├── database/              # SQLAlchemy models & migrations
│   ├── scrapers/              # Job scraping implementations
│   │   ├── greenhouse.py      # Greenhouse ATS scraper
│   │   ├── lever.py           # Lever ATS scraper
│   │   ├── workable.py        # Workable ATS scraper
│   │   └── llm_playwright.py  # LLM-powered generic scraper
│   ├── matchers/              # Job matching algorithms
│   ├── agents/                # LangGraph agent workflows
│   └── notifications/         # Todoist/notification integrations
├── scripts/                   # Utility scripts
│   ├── init_profile.py        # Initialize user profile
│   ├── scrape_all_companies.py       # Batch scraping (sync)
│   ├── scrape_all_companies_async.py # Batch scraping (async)
│   └── scrape_all_companies_llm.py   # LLM-based batch scraping
├── tests/                     # Test suites
│   ├── agents/               # Agent tests
│   └── scrapers/             # Scraper tests
├── config/
│   └── profile.yaml          # User preferences template
├── data/                     # Runtime data (gitignored)
│   ├── jobs.db              # SQLite database
│   └── profile.json         # Streamlit user profile
├── docs/                    # Additional documentation
└── GUI_README.md           # Streamlit GUI guide
```

See [GUI_README.md](GUI_README.md) for details on the Streamlit interface.

---

## 🐍 Python for JavaScript/TypeScript Developers

Coming from npm/TypeScript/React? This section explains Python concepts using JavaScript comparisons.

### 1. Virtual Environment (venv) = node_modules

**JavaScript:**
```bash
npm install           # Installs to ./node_modules/
```

**Python:**
```bash
python3 -m venv venv              # Create environment (once)
source venv/bin/activate          # Activate (every terminal!)
pip install -r requirements.txt   # Install deps
```

**Why?** Python packages install globally by default. `venv` isolates your project.

**Remember**: Always run `source venv/bin/activate` first! You'll see `(venv)` in your prompt when active.

### 2. Running Code

**JavaScript:**
```bash
npm run dev
node src/index.js
tsx src/index.ts
```

**Python:**
```bash
python script.py
python -m src.cli.commands  # Run as module (better for imports)
```

### 3. Package Management

**JavaScript:**
```bash
npm install axios
# Automatically updates package.json
```

**Python:**
```bash
pip install httpx
# Manually add to requirements.txt
echo "httpx>=0.26.0" >> requirements.txt
```

### 4. Imports

**JavaScript:**
```javascript
import { scrape } from './scrapers/greenhouse';
import * as fs from 'fs';
```

**Python:**
```python
from scrapers.greenhouse import scrape
import os
```

### 5. Functions and Type Hints

**TypeScript:**
```typescript
function calculateScore(skills: string[], years: number): number {
    return skills.length * years;
}
```

**Python:**
```python
def calculate_score(skills: list[str], years: int) -> int:
    return len(skills) * years
```

### 6. Classes

**TypeScript:**
```typescript
class JobMatcher {
    private minScore: number;

    constructor(minScore: number) {
        this.minScore = minScore;
    }

    match(job: Job): number {
        return this.calculateScore(job);
    }
}
```

**Python:**
```python
class JobMatcher:
    def __init__(self, min_score: int):
        self.min_score = min_score

    def match(self, job: Job) -> int:
        return self._calculate_score(job)
```

**Key differences:**
- No `{}` braces - Python uses **indentation** (4 spaces)
- No `this` - use `self`
- Constructor is `__init__`
- Private methods use `_prefix` by convention

### 7. Data Structures

**JavaScript:**
```javascript
const config = {
    skills: ['React', 'TypeScript'],
    remote: true
};

const scores = [85, 92, 78];
```

**Python:**
```python
config = {
    'skills': ['React', 'TypeScript'],
    'remote': True
}

scores = [85, 92, 78]
```

**Key differences:**
- `true/false` → `True/False` (capitalized)
- `null` → `None`
- Single or double quotes work for strings

### 8. Array/List Methods

**JavaScript:**
```javascript
const numbers = [1, 2, 3, 4, 5];
const doubled = numbers.map(n => n * 2);
const filtered = numbers.filter(n => n > 2);
const sum = numbers.reduce((a, b) => a + b, 0);
```

**Python:**
```python
numbers = [1, 2, 3, 4, 5]
doubled = [n * 2 for n in numbers]           # List comprehension
filtered = [n for n in numbers if n > 2]
total = sum(numbers)                         # Built-in sum()
```

### 9. String Formatting

**JavaScript:**
```javascript
const name = "Alice";
const age = 30;
console.log(`${name} is ${age} years old`);
```

**Python:**
```python
name = "Alice"
age = 30
print(f"{name} is {age} years old")  # f-string
```

### 10. Async/Await

**JavaScript:**
```javascript
async function fetchJobs() {
    const response = await fetch(url);
    const data = await response.json();
    return data;
}
```

**Python:**
```python
async def fetch_jobs():
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        data = response.json()
        return data
```

**Note**: Phase 1 doesn't use async - it's simpler synchronous code.

### 11. Error Handling

**JavaScript:**
```javascript
try {
    const result = riskyOperation();
} catch (error) {
    console.error(error.message);
} finally {
    cleanup();
}
```

**Python:**
```python
try:
    result = risky_operation()
except Exception as error:
    print(f"Error: {error}")
finally:
    cleanup()
```

### 12. File Operations

**JavaScript:**
```javascript
import fs from 'fs';

const data = fs.readFileSync('config.json', 'utf-8');
const config = JSON.parse(data);
```

**Python:**
```python
import json

with open('config.json', 'r') as f:
    config = json.load(f)
```

**Key difference**: `with` ensures file is closed automatically (like try-finally).

### 13. Dependencies Used (Phase 1)

| JavaScript | Python | Purpose |
|------------|--------|---------|
| `axios` | `httpx` | HTTP client |
| `cheerio` | `beautifulsoup4` | HTML parsing |
| `commander` | `typer` | CLI framework |
| `chalk` | `rich` | Terminal colors |
| `zod` | `pydantic` | Validation |
| `prisma` | `sqlalchemy` | Database ORM |
| - | `pyyaml` | YAML parsing |

---

## 🚀 Installation & Setup

### Prerequisites

```bash
# Check Python version (need 3.11+)
python3 --version

# macOS: Install if needed
brew install python@3.11
```

### Automated Setup

```bash
# One command to set up everything
./setup.sh
```

This script:
1. Creates virtual environment
2. Installs dependencies
3. Creates necessary directories
4. Initializes database
5. Sets up example configuration

### Manual Setup

If you prefer step-by-step:

```bash
# 1. Create virtual environment
python3 -m venv venv

# 2. Activate it (do this EVERY time you open a new terminal)
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create data directory
mkdir -p data

# 5. Copy environment template
cp config/example.env .env

# 6. Initialize database
python -m src.cli init

# 7. Configure profile
vim config/profile.yaml

# 8. Load profile to database
python scripts/init_profile.py
```

---

## 📋 CLI Commands Reference

### Core Commands

#### `init` - Initialize Database

```bash
python -m src.cli init
```

Creates database tables. Run once after installation.

#### `scrape` - Scrape Jobs

```bash
python -m src.cli scrape "Company Name" "greenhouse-board-id"

# Options:
--source, -s    Job board source (default: greenhouse)

# Examples:
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli scrape "Stripe" "stripe" --source greenhouse
```

#### `match` - Match Jobs

```bash
python -m src.cli match

# Options:
--min-score, -m    Only match jobs scoring above threshold (default: 70)

# Example:
python -m src.cli match --min-score 80
```

#### `list` - List Matches

```bash
python -m src.cli list

# Options:
--min-score, -m    Minimum score to display (default: 70)
--limit, -l        Max results (default: 20)

# Examples:
python -m src.cli list --min-score 85
python -m src.cli list --limit 50 --min-score 75
```

#### `show` - Show Job Details

```bash
python -m src.cli show <job_id>

# Example:
python -m src.cli show 5
```

#### `export` - Export to CSV

```bash
python -m src.cli export

# Options:
--output, -o       Output filename (default: matched_jobs.csv)
--min-score, -m    Minimum score (default: 70)

# Examples:
python -m src.cli export --output jobs.csv
python -m src.cli export --min-score 85 --output high_matches.csv
```

#### `stats` - View Statistics

```bash
python -m src.cli stats
```

Shows:
- Total companies tracked
- Total jobs scraped
- Jobs with matches
- Average match score
- Score distribution

### Command Help

```bash
# General help
python -m src.cli --help

# Command-specific help
python -m src.cli scrape --help
python -m src.cli match --help
```

---

## 🔔 Telegram Notifications

Get instant alerts on your phone when high-scoring job matches are found!

### Quick Setup

```bash
# 1. Create bot via @BotFather on Telegram
# 2. Get your chat ID from @userinfobot
# 3. Add to .env file:
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
NOTIFY_MIN_SCORE=85  # Optional, defaults to 85

# 4. Test configuration
python -m src.cli notify
```

### When Notifications Are Sent

Notifications are automatically sent when:

- Running `discover` command and finding matches ≥ 85 (configurable)
- Running `match` command and finding matches ≥ 85 (configurable)

### What's Included

Each notification shows:

- 🔥 Job title and company
- 📊 Match score breakdown
- 💰 Salary information
- 📍 Location and remote policy
- 💭 AI reasoning for the match
- 🔗 Direct link to apply

**For detailed setup instructions**, see [docs/TELEGRAM_SETUP.md](docs/TELEGRAM_SETUP.md)

---

## ⚙️ Configuration

### Profile Configuration (`config/profile.yaml`)

Edit this file to customize what jobs you're looking for:

```yaml
# Your skills (used for matching)
skills:
  - React
  - TypeScript
  - Node.js
  - Python
  - PostgreSQL
  - AWS
  - Docker

# Years of experience
experience_years: 10

# What roles you want
desired_roles:
  - Frontend Lead
  - Senior Frontend Developer
  - Staff Engineer
  - Engineering Manager

# Job preferences
preferences:
  # Remote requirement: required, preferred, flexible, on_site
  remote_requirement: required

  # Where you'd work
  location_preferences:
    - Portugal
    - Remote EU
    - Remote Worldwide

  # Minimum salary
  salary_minimum: 60000

  # Keywords that disqualify a job (score = 0)
  avoid_keywords:
    - Java backend
    - PHP
    - On-site only
    - No remote

  # Keywords that must appear in job
  must_have_keywords:
    - React
    - TypeScript
```

After editing, reload your profile:

```bash
python scripts/init_profile.py
```

### Environment Variables (`.env`)

```bash
# Database
DATABASE_URL=sqlite:///data/jobs.db

# Logging
LOG_LEVEL=INFO

# Matching
MIN_MATCH_SCORE=70
HIGH_PRIORITY_THRESHOLD=85

# Future: Ollama (Phase 2)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b
```

---

## 🎯 Finding Greenhouse Board IDs

Many tech companies use Greenhouse for their careers page. To find a company's board ID:

1. Visit their careers page
2. Click on any job posting
3. Look at the URL: `https://boards.greenhouse.io/COMPANY_ID/jobs/...`
4. Use `COMPANY_ID` as the second parameter to scrape

**Examples of Greenhouse companies:**

| Company | Board ID | Command |
|---------|----------|---------|
| GitLab | `gitlab` | `python -m src.cli scrape "GitLab" "gitlab"` |
| Stripe | `stripe` | `python -m src.cli scrape "Stripe" "stripe"` |
| Coinbase | `coinbase` | `python -m src.cli scrape "Coinbase" "coinbase"` |
| Airbnb | `airbnb` | `python -m src.cli scrape "Airbnb" "airbnb"` |
| DoorDash | `doordash` | `python -m src.cli scrape "DoorDash" "doordash"` |

---

## 📊 How Match Scoring Works

Jobs are scored 0-100 based on weighted criteria:

### Scoring Breakdown

1. **Skills Match (40%)**
   - Compares your skills against job requirements
   - Partial matches count (e.g., "React.js" matches "React")
   - More matching skills = higher score

2. **Role Match (30%)**
   - Job title relevance to your desired roles
   - Looks for keywords in title
   - Senior/Lead levels weighted appropriately

3. **Location/Remote (20%)**
   - Remote policy alignment
   - Location preferences
   - Remote-required gets highest score if you require remote

4. **Salary (10%)**
   - Alignment with your minimum
   - Missing salary data scores 50% (neutral)

### Dealbreakers

Jobs containing `avoid_keywords` score **0** regardless of other factors.

Jobs missing all `must_have_keywords` score **0**.

### Score Ranges

- **85-100**: Apply immediately! Strong match
- **70-84**: Worth reviewing carefully
- **<70**: Probably skip unless desperate

---

## 🏗️ Project Structure

```
job-sentinel/
├── src/
│   ├── scrapers/              # Job board integrations
│   │   ├── base.py            # Base scraper interface
│   │   └── greenhouse.py      # Greenhouse implementation
│   ├── parsers/               # Data extraction
│   │   └── simple_parser.py   # Regex-based parser (Phase 1)
│   ├── matchers/              # Scoring logic
│   │   └── simple_matcher.py  # Keyword matcher (Phase 1)
│   ├── database/              # Data layer
│   │   ├── models.py          # SQLAlchemy schema
│   │   └── session.py         # DB session management
│   ├── cli/                   # Command-line interface
│   │   └── commands.py        # Typer CLI commands
│   └── config.py              # Pydantic settings
├── config/
│   ├── profile.yaml           # Your job preferences ← EDIT THIS
│   └── example.env            # Environment template
├── scripts/
│   └── init_profile.py        # Load profile to DB
├── data/                      # SQLite database
│   └── jobs.db               # Created on first run
├── tests/                     # Test suite
├── venv/                      # Virtual environment (like node_modules)
├── requirements.txt           # Python dependencies
├── setup.sh                   # Automated setup script
├── README.md                  # This file
└── PROJECT_PLAN.md            # Implementation roadmap
```

### Key Files to Edit

1. **[config/profile.yaml](config/profile.yaml)** - Your skills and preferences
2. **[.env](.env)** - Environment variables (optional)

### Files You'll Use

1. **[data/jobs.csv](data/jobs.csv)** - Exported matches
2. **[data/jobs.db](data/jobs.db)** - SQLite database

---

## 📖 Daily Workflow Examples

### Workflow 1: Quick Check

```bash
# Activate venv
source venv/bin/activate

# Scrape a few companies
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli scrape "Stripe" "stripe"

# Match and view
python -m src.cli match
python -m src.cli list --min-score 85
```

### Workflow 2: Comprehensive Search

```bash
# Activate venv
source venv/bin/activate

# Scrape 10+ companies
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli scrape "Stripe" "stripe"
python -m src.cli scrape "Coinbase" "coinbase"
python -m src.cli scrape "Airbnb" "airbnb"
python -m src.cli scrape "DoorDash" "doordash"
# ... add more

# Match all jobs
python -m src.cli match

# Review by tier
python -m src.cli list --min-score 85  # Must apply
python -m src.cli list --min-score 70  # Worth reviewing

# Export for spreadsheet review
python -m src.cli export --min-score 75 --output jobs.csv

# Check stats
python -m src.cli stats
```

### Workflow 3: Update Profile

```bash
# Edit profile
vim config/profile.yaml

# Reload to database
python scripts/init_profile.py

# Re-match all jobs with new profile
python -m src.cli match --min-score 0

# See new results
python -m src.cli list --min-score 85
```

---

## 🐛 Troubleshooting

### "No module named 'src'"

**Cause**: Virtual environment not activated

**Fix**:
```bash
source venv/bin/activate
```

You should see `(venv)` in your prompt.

### "command not found: python"

**Cause**: macOS uses `python3`

**Fix**:
```bash
# Use python3 instead
python3 -m src.cli ...

# OR create alias in ~/.zshrc:
alias python=python3
```

### "IndentationError"

**Cause**: Python uses indentation (4 spaces) instead of `{}`

**Fix**: Configure your editor:
- **VSCode**: Set "Tab Size" to 4, enable "Insert Spaces"
- **Vim**: Add to `~/.vimrc`:
  ```vim
  set tabstop=4 shiftwidth=4 expandtab
  ```

### No Jobs Found

**Possible causes:**
1. Company doesn't use Greenhouse
2. Incorrect board ID
3. Network issues

**Fixes:**
```bash
# Try a known working company first
python -m src.cli scrape "GitLab" "gitlab"

# Check board ID on company careers page
# Look for: boards.greenhouse.io/COMPANY_ID
```

### Database Errors

**Fix**: Reset database
```bash
python -m src.cli init --force
python scripts/init_profile.py
```

### Import Errors After Installing Packages

**Fix**: Reinstall dependencies
```bash
source venv/bin/activate
pip install -r requirements.txt --force-reinstall
```

### "Cannot read profile"

**Cause**: Profile not loaded to database

**Fix**:
```bash
# Make sure profile.yaml exists and is valid
cat config/profile.yaml

# Load it
python scripts/init_profile.py
```

---

## 💡 Tips & Best Practices

### 1. Always Activate venv First

```bash
# Every new terminal session:
source venv/bin/activate

# You'll know it's active when you see:
(venv) user@computer:~/job-sentinel$
```

### 2. Update Your Profile Regularly

As you learn new skills or change preferences:

```bash
vim config/profile.yaml
python scripts/init_profile.py
python -m src.cli match  # Re-score all jobs
```

### 3. Use Score Thresholds Wisely

- **85+**: Priority applications
- **70-84**: Review carefully
- **<70**: Usually skip

Adjust based on how desperate/selective you are.

### 4. Export for Review

```bash
# Export and open in spreadsheet
python -m src.cli export --min-score 75 --output jobs.csv
open jobs.csv  # macOS
```

Easier to review/annotate in Excel/Sheets.

### 5. Track Stats Over Time

```bash
# Check progress
python -m src.cli stats
```

Helps you see if you're expanding your search or need to adjust profile.

### 6. Scrape Regularly

Job boards update frequently:

```bash
# Weekly re-scrape
python -m src.cli scrape "GitLab" "gitlab"
python -m src.cli match
```

(Phase 3 will automate this)

---

## 📦 Dependencies Explained

### What's Actually Used (Phase 1)

```txt
sqlalchemy>=2.0.0          # Database ORM (like Prisma)
httpx>=0.26.0              # HTTP client (like axios)
beautifulsoup4>=4.12.0     # HTML parsing (like cheerio)
lxml>=5.1.0                # XML parser (BeautifulSoup backend)
typer>=0.9.0               # CLI framework (like Commander)
rich>=13.7.0               # Terminal formatting (like chalk)
python-dotenv>=1.0.0       # Load .env files
pydantic>=2.5.0            # Validation (like Zod)
pydantic-settings>=2.1.0   # Settings from environment
pyyaml>=6.0.1              # YAML parsing
pytest>=7.4.0              # Testing
black>=24.1.0              # Code formatting
```

### What's NOT Used Yet (Future)

```txt
# Phase 2 - AI/LLMs
langchain>=0.1.0           # LLM orchestration
langgraph>=0.0.20          # Multi-agent graphs
ollama>=0.1.6              # Local LLM integration

# Phase 3 - Automation
apscheduler>=3.10.4        # Scheduled tasks
todoist-api-python>=2.1.4  # Todoist integration
notion-client>=2.2.1       # Notion integration

# Phase 4 - Web
fastapi>=0.109.0           # Web framework
uvicorn>=0.27.0            # Web server
```

All dependencies are in `requirements.txt` for convenience, but Phase 1 doesn't import the future ones.

---

## 🔄 Database Schema

The system uses SQLite with 7 tables:

### Core Tables

**companies**
- Tracks companies you're monitoring
- Stores board ID and metadata

**job_postings**
- All scraped jobs
- Raw content and parsed data
- Links to company

**match_scores**
- Job matching results
- Breakdown by category (skills, role, location, salary)
- Overall score and reasoning

**user_profile**
- Your preferences and skills
- Loaded from [config/profile.yaml](config/profile.yaml)

### Supporting Tables

**scrape_history**
- Track when companies were scraped
- Success/failure status

**user_interactions**
- Track jobs you viewed/applied to (Phase 3)

**company_intelligence**
- Company metadata enrichment (Phase 2)

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src

# Run specific test file
pytest tests/test_matcher.py

# Run specific test
pytest tests/test_matcher.py::test_skill_matching
```

---

## 🤝 Contributing

This is a personal project, but feel free to:
- Fork it for your own use
- Suggest improvements via issues
- Submit PRs for bug fixes

### Development Setup

```bash
# Install dev dependencies
pip install -r requirements.txt

# Format code
black src/ tests/

# Run tests
pytest
```

---

## 🚀 What's Next?

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the complete roadmap.

**Phase 2** will add:
- LangGraph multi-agent orchestration
- Ollama local LLMs for intelligent parsing
- Smarter matching with AI reasoning
- Company intelligence gathering

**Phase 3** will add:
- Automated daily scraping (APScheduler)
- Todoist/Notion integration
- Change detection (new/closed jobs)

**Phase 4** will add:
- Web dashboard (FastAPI + React)
- Visual analytics
- Saved searches

---

## 📄 License

MIT License - see LICENSE file for details

---

## 🆘 Quick Command Reference Card

```bash
# Setup (once)
./setup.sh

# Every new terminal
source venv/bin/activate

# Edit profile (when skills/preferences change)
vim config/profile.yaml
python scripts/init_profile.py

# Scrape jobs
python -m src.cli scrape "Company Name" "board-id"

# Match jobs
python -m src.cli match

# View matches
python -m src.cli list --min-score 85
python -m src.cli show 5

# Export
python -m src.cli export --output jobs.csv

# Stats
python -m src.cli stats

# Help
python -m src.cli --help
python -m src.cli scrape --help
```

---

**Version**: 0.1.0 (Phase 1 MVP)
**Status**: ✅ Production Ready
**Last Updated**: November 24, 2025
