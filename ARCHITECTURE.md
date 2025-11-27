# Job Sentinel Architecture

## Overview

Job Sentinel has been refactored to follow **Clean Architecture** principles, providing clear separation of concerns and improved maintainability.

## Directory Structure

```
src/
├── core/                   # Domain logic (no external dependencies)
│   ├── domain/            # Domain models (pure Python objects)
│   ├── interfaces/        # Abstract base classes & contracts
│   └── exceptions/        # Custom domain exceptions
│
├── infrastructure/         # External concerns & implementations
│   ├── database/          # SQLAlchemy models & sessions
│   ├── llm/               # LLM integrations
│   │   ├── agents/       # LangGraph agents
│   │   └── matchers/     # Matching logic
│   ├── scrapers/          # Web scraping implementations
│   ├── workers/           # Background workers
│   ├── parsers/           # Job parsing logic
│   └── observability/     # Logging & monitoring
│
├── application/            # Business logic & use cases
│   ├── scraping/          # Scraping orchestration
│   ├── matching/          # Job matching service
│   ├── discovery/         # Company discovery
│   ├── company/           # Company management
│   └── job/               # Job management
│
└── presentation/           # User interfaces
    ├── streamlit/         # Web UI (Streamlit)
    │   └── pages/        # UI pages
    └── cli/               # Command-line interface

utils/                      # Shared utilities
config.py                   # Application configuration
```

## Architectural Layers

### 1. Core Layer (`src/core/`)

**Purpose:** Define the business domain without any external dependencies.

**Contents:**
- `domain/`: Pure domain models (DTOs, value objects)
- `interfaces/`: Abstract base classes for services and repositories
- `exceptions/`: Custom exceptions for domain errors

**Rules:**
- ✅ No external dependencies (no imports from infrastructure/application/presentation)
- ✅ Pure Python data structures
- ✅ Business rules and validation logic

**Example:**
```python
# src/core/interfaces/base_service.py
from abc import ABC

class BaseService(ABC):
    """Abstract base class for all services"""
    pass
```

### 2. Infrastructure Layer (`src/infrastructure/`)

**Purpose:** Implement external concerns (database, APIs, file system, etc.)

**Contents:**
- `database/`: SQLAlchemy ORM models and session management
- `llm/`: LLM integrations (Ollama, LangGraph agents)
- `scrapers/`: Web scraping implementations (Playwright, requests)
- `workers/`: Background processing workers
- `parsers/`: Job parsing implementations
- `observability/`: Logging, metrics, monitoring

**Rules:**
- ✅ Can depend on core layer
- ✅ Implements interfaces from core
- ❌ Should not depend on application or presentation layers

**Example:**
```python
# src/infrastructure/database/models.py
from sqlalchemy import Column, String
from src.core.interfaces.base_model import BaseModel

class Company(BaseModel):
    __tablename__ = "companies"
    name = Column(String, nullable=False)
```

### 3. Application Layer (`src/application/`)

**Purpose:** Orchestrate business use cases and coordinate between layers.

**Contents:**
- `scraping/`: Scraping orchestration and job services
- `matching/`: Job matching service
- `discovery/`: Company discovery and URL healing
- `company/`: Company management service
- `job/`: Job management service

**Rules:**
- ✅ Can depend on core and infrastructure
- ✅ Implements business logic and use cases
- ❌ Should not depend on presentation layer
- ✅ Coordinates between infrastructure services

**Example:**
```python
# src/application/scraping/orchestrator.py
from src.infrastructure.database.session import get_session
from src.infrastructure.scrapers.base import BaseScraper

class ScraperService:
    def scrape_company(self, company_id: str):
        # Orchestrate scraping logic
        pass
```

### 4. Presentation Layer (`src/presentation/`)

**Purpose:** Handle user interactions and display information.

**Contents:**
- `streamlit/`: Web UI built with Streamlit
- `cli/`: Command-line interface

**Rules:**
- ✅ Can depend on all other layers
- ✅ Only layer that interacts with users
- ❌ Contains no business logic
- ✅ Delegates to application layer

**Example:**
```python
# src/presentation/streamlit/pages/1_📋_Jobs.py
from src.application.job.service import JobService
from src.infrastructure.database.session import get_session

with get_session() as db:
    job_service = JobService(db)
    jobs = job_service.get_all_jobs()
```

## Dependency Rules

```
┌─────────────────┐
│  Presentation   │  ← User Interfaces
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Application   │  ← Business Logic & Use Cases
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Infrastructure  │  ← External Concerns
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│      Core       │  ← Domain Logic
└─────────────────┘
```

**Key Principle:** Dependencies point inward. Outer layers can depend on inner layers, but never the reverse.

## Migration from Old Structure

### Import Changes

**Before:**
```python
from src.database.models import Company
from src.services.company import CompanyService
from src.agents.matcher import MatcherAgent
from src.scrapers.greenhouse import GreenhouseScraper
```

**After:**
```python
from src.infrastructure.database.models import Company
from src.application.company.service import CompanyService
from src.infrastructure.llm.agents.matcher import MatcherAgent
from src.infrastructure.scrapers.greenhouse import GreenhouseScraper
```

### Backward Compatibility

The old `src.services` module still exists and re-exports from new locations with deprecation warnings:

```python
# Still works but shows warning
from src.services import CompanyService  # DeprecationWarning
```

**Please update to:**
```python
from src.application.company.service import CompanyService
```

## Benefits of New Architecture

1. **Clear Boundaries**: Each layer has well-defined responsibilities
2. **Testability**: Business logic isolated from infrastructure
3. **Flexibility**: Easy to swap implementations (e.g., SQLite → PostgreSQL)
4. **Maintainability**: Changes in one layer don't cascade to others
5. **Scalability**: Clear path to microservices if needed

## Future: Path to Microservices

If the system needs to scale beyond the monolith, the current architecture provides a clean migration path:

### Option 1: Extract Services Gradually

```
Monolith (Current)
├── core/
├── infrastructure/
├── application/
└── presentation/

       ↓ Extract

Service-Oriented Architecture
├── scraping-service/      (extracts application/scraping + infrastructure/scrapers)
├── matching-service/      (extracts application/matching + infrastructure/llm)
├── api-gateway/           (presentation/cli + FastAPI)
└── web-ui/               (presentation/streamlit)
```

### Option 2: Domain-Driven Microservices

```
├── company-service/       (company management & discovery)
├── job-service/          (job management & storage)
├── scraping-service/     (scraping orchestration)
├── matching-service/     (LLM matching)
└── api-gateway/          (routing & authentication)
```

### When to Migrate

Consider microservices when:
- ✅ >1000 companies tracked
- ✅ >5000 active jobs
- ✅ Multiple users/tenants
- ✅ Need independent scaling
- ✅ Team size >5 developers

### What Would Change

1. **Add API Layer**: Convert application services to REST/gRPC APIs
2. **Add Message Queue**: Redis/RabbitMQ for async communication
3. **Split Database**: Each service gets its own database
4. **Add Service Discovery**: Consul/etcd for service registry
5. **Add API Gateway**: Kong/Traefik for routing

**Importantly:** The current clean architecture means minimal code changes - just extract modules into separate deployable units.

## Testing Strategy

### Unit Tests
- Test core domain logic in isolation
- Mock infrastructure dependencies

### Integration Tests
- Test application services with real infrastructure
- Use test database/containers

### End-to-End Tests
- Test presentation layer flows
- Use Playwright for UI testing

## Common Patterns

### Service Pattern
```python
# src/application/company/service.py
class CompanyService:
    def __init__(self, db_session):
        self.db = db_session

    def get_company(self, company_id: str):
        # Business logic here
        pass
```

### Repository Pattern (Future)
```python
# src/core/interfaces/repository.py
class CompanyRepository(ABC):
    @abstractmethod
    def get_by_id(self, id: str) -> Company:
        pass

# src/infrastructure/database/repositories.py
class SQLAlchemyCompanyRepository(CompanyRepository):
    def get_by_id(self, id: str) -> Company:
        return self.db.query(Company).filter_by(id=id).first()
```

## Naming Conventions

- **Core**: Domain-focused names (`Job`, `Company`, `Match`)
- **Infrastructure**: Technology-focused names (`SQLAlchemySession`, `PlaywrightScraper`)
- **Application**: Use-case names (`ScrapingOrchestrator`, `MatchingService`)
- **Presentation**: UI-focused names (`JobsPage`, `CompaniesPage`)

## Additional Resources

- [Clean Architecture by Robert C. Martin](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)
- [Domain-Driven Design](https://martinfowler.com/bliki/DomainDrivenDesign.html)

## Questions?

For questions about the architecture, please:
1. Review this document
2. Check the code comments in each layer
3. Look at existing examples in the codebase
4. Refer to PROJECT_AUDIT.md for implementation details
