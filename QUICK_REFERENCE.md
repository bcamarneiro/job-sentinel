# Clean Architecture - Quick Reference

**Last Updated:** November 27, 2025

---

## 🗂️ Where to Find Things

### Database Models
```python
# OLD (deprecated)
from src.database.models import Company, JobPosting

# NEW
from src.infrastructure.database.models import Company, JobPosting
from src.infrastructure.database.session import get_session
```

### Services
```python
# OLD (deprecated, but still works)
from src.services import CompanyService, JobService, MatchingService

# NEW
from src.application.company.service import CompanyService
from src.application.job.service import JobService
from src.application.matching.service import MatchingService
```

### Scrapers
```python
# OLD
from src.scrapers.greenhouse import GreenhouseScraper

# NEW
from src.infrastructure.scrapers.greenhouse import GreenhouseScraper
```

### LLM Agents
```python
# OLD
from src.agents.matcher import MatcherAgent
from src.matchers import MatcherService

# NEW
from src.infrastructure.llm.agents.matcher import MatcherAgent
from src.infrastructure.llm.matchers import MatcherService
```

### Workers
```python
# OLD
from src.workers.scraping_worker import ScrapingWorker

# NEW
from src.infrastructure.workers.scraping_worker import ScrapingWorker
```

### Presentation (UI/CLI)
```python
# Pages moved but imports updated automatically
# CLI commands:

# NEW
from src.presentation.cli.commands import discover_companies
```

---

## 📋 Common Tasks

### Adding a New Scraper

```python
# 1. Create file in infrastructure
# src/infrastructure/scrapers/mycompany.py

from .base import BaseScraper

class MyCompanyScraper(BaseScraper):
    def scrape(self, url: str):
        # Implementation
        pass

# 2. Register in __init__.py
# src/infrastructure/scrapers/__init__.py
from .mycompany import MyCompanyScraper
```

### Adding a New Service

```python
# 1. Create file in application
# src/application/myfeature/service.py

from src.infrastructure.database.models import MyModel
from src.core.interfaces.base_service import BaseService

class MyFeatureService(BaseService):
    def __init__(self, db):
        self.db = db

    def do_something(self):
        # Business logic here
        pass

# 2. Use in presentation layer
# src/presentation/streamlit/pages/mypage.py

from src.application.myfeature.service import MyFeatureService
from src.infrastructure.database.session import get_session

with get_session() as db:
    service = MyFeatureService(db)
    result = service.do_something()
```

### Adding a New UI Page

```python
# Create file in presentation
# src/presentation/streamlit/pages/6_📊_MyPage.py

import streamlit as st
from src.application.myfeature.service import MyFeatureService
from src.infrastructure.database.session import get_session

st.title("My New Page")

with get_session() as db:
    service = MyFeatureService(db)
    data = service.get_data()
    st.write(data)
```

---

## 🎯 Layer Rules

### ✅ Allowed Dependencies

```
Presentation → Application → Infrastructure → Core
```

### ❌ Forbidden Dependencies

- Core **cannot** import from anywhere
- Infrastructure **cannot** import from Application or Presentation
- Application **cannot** import from Presentation

### 📦 Correct Import Patterns

```python
# ✅ GOOD: Presentation → Application
from src.presentation.streamlit.pages import JobsPage
from src.application.job.service import JobService

# ✅ GOOD: Application → Infrastructure
from src.application.scraping.orchestrator import ScraperService
from src.infrastructure.scrapers.base import BaseScraper

# ❌ BAD: Core → Infrastructure
# NEVER import infrastructure in core!

# ❌ BAD: Infrastructure → Application
# Infrastructure should not know about application layer
```

---

## 🔍 Finding Files

### By Responsibility

| What | Where |
|------|-------|
| Business logic | `src/application/*/service.py` |
| Database models | `src/infrastructure/database/models.py` |
| Scrapers | `src/infrastructure/scrapers/*.py` |
| LLM agents | `src/infrastructure/llm/agents/*.py` |
| UI pages | `src/presentation/streamlit/pages/*.py` |
| CLI commands | `src/presentation/cli/commands.py` |
| Base classes | `src/core/interfaces/*.py` |

### By Feature

| Feature | Files |
|---------|-------|
| Job matching | `src/application/matching/`, `src/infrastructure/llm/matchers/` |
| Web scraping | `src/application/scraping/`, `src/infrastructure/scrapers/` |
| Company discovery | `src/application/discovery/` |
| Database | `src/infrastructure/database/` |

---

## 🚀 Migration Checklist

When updating old code:

- [ ] Replace `from src.database` with `from src.infrastructure.database`
- [ ] Replace `from src.services` with `from src.application.*/service`
- [ ] Replace `from src.agents` with `from src.infrastructure.llm.agents`
- [ ] Replace `from src.scrapers` with `from src.infrastructure.scrapers`
- [ ] Replace `from src.workers` with `from src.infrastructure.workers`
- [ ] Verify tests still pass
- [ ] Update any documentation

---

## 📚 Documentation

- **Complete Guide:** [ARCHITECTURE.md](./ARCHITECTURE.md)
- **Migration History:** [MIGRATION_SUMMARY.md](./MIGRATION_SUMMARY.md)
- **Future Plans:** [PROJECT_AUDIT.md](./PROJECT_AUDIT.md#9-future-path-to-microservices)

---

## 💡 Tips

1. **Use your IDE's auto-import** - It will suggest the correct new paths
2. **Follow the dependency rule** - Always import from inner layers
3. **Keep services small** - One service per feature/domain
4. **Test in isolation** - Mock infrastructure when testing application logic
5. **Document decisions** - Update ARCHITECTURE.md when making structural changes

---

## ⚠️ Deprecation Warnings

If you see:
```
DeprecationWarning: The 'src.services' module is deprecated.
Please import from: src.application/, src.infrastructure/, or src.core/
```

**Fix it by:**
1. Find the import statement
2. Replace with new path (see examples above)
3. Re-run and verify warning is gone

---

## 🎓 Learning Resources

- [Clean Architecture by Robert C. Martin](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)
- [Domain-Driven Design](https://martinfowler.com/bliki/DomainDrivenDesign.html)

---

**Questions?** See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed explanations.
