# PostgreSQL Migration Guide

This guide explains how to migrate from SQLite to PostgreSQL for Job Sentinel.

## When to Migrate

Migrate to PostgreSQL when:

- ✅ **>500 companies** - SQLite becomes slower with large datasets
- ✅ **Multi-user access** - PostgreSQL handles concurrent writes better
- ✅ **Production deployment** - Better performance, reliability, and scaling
- ✅ **Cloud hosting** - Most cloud platforms offer managed PostgreSQL

## Prerequisites

### 1. Install PostgreSQL

**macOS (Homebrew):**
```bash
brew install postgresql@16
brew services start postgresql@16
```

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
sudo systemctl enable postgresql
```

**Docker:**
```bash
docker run --name job-sentinel-postgres \
  -e POSTGRES_PASSWORD=yourpassword \
  -e POSTGRES_DB=job_sentinel \
  -p 5432:5432 \
  -d postgres:16
```

### 2. Install Python PostgreSQL Driver

The `psycopg2-binary` package is already included in `requirements.txt`, but if you need to install it separately:

```bash
pip install psycopg2-binary>=2.9.9
```

## Migration Steps

### Step 1: Create PostgreSQL Database

**Using psql:**
```bash
# Connect to PostgreSQL
psql -U postgres

# Create database and user
CREATE DATABASE job_sentinel;
CREATE USER job_sentinel_user WITH PASSWORD 'secure_password_here';
GRANT ALL PRIVILEGES ON DATABASE job_sentinel TO job_sentinel_user;

# PostgreSQL 15+ requires additional grant
\c job_sentinel
GRANT ALL ON SCHEMA public TO job_sentinel_user;

# Exit psql
\q
```

**Using Docker:**
```bash
docker exec -it job-sentinel-postgres psql -U postgres -c "CREATE DATABASE job_sentinel;"
```

### Step 2: Update Configuration

Update your `.env` file to use PostgreSQL:

```env
# Comment out SQLite:
# DATABASE_URL=sqlite:///data/jobs.db

# Add PostgreSQL connection string:
DATABASE_URL=postgresql://job_sentinel_user:secure_password_here@localhost:5432/job_sentinel
```

**Connection String Format:**
```
postgresql://username:password@host:port/database
```

**Common Examples:**
- Local: `postgresql://postgres:password@localhost:5432/job_sentinel`
- Docker: `postgresql://postgres:password@postgres:5432/job_sentinel`
- Heroku: `postgres://user:pass@host:5432/dbname` (provided by Heroku)
- AWS RDS: `postgresql://user:pass@instance.region.rds.amazonaws.com:5432/dbname`

### Step 3: Run Database Migrations

Job Sentinel uses Alembic for database migrations. The migrations will automatically create all tables:

```bash
# Run migrations to create tables
alembic upgrade head
```

### Step 4: Migrate Data (Optional)

If you have existing data in SQLite that you want to migrate:

**Option A: Using SQLAlchemy (Recommended for <1000 records)**

Create a migration script:

```python
# scripts/migrate_sqlite_to_postgres.py
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.infrastructure.database.models import Base, Company, Job

# Source (SQLite)
sqlite_url = "sqlite:///data/jobs.db"
sqlite_engine = create_engine(sqlite_url)
SQLiteSession = sessionmaker(bind=sqlite_engine)

# Destination (PostgreSQL)
postgres_url = os.getenv("DATABASE_URL")
postgres_engine = create_engine(postgres_url)
PostgresSession = sessionmaker(bind=postgres_engine)

def migrate_data():
    """Migrate data from SQLite to PostgreSQL."""
    sqlite_session = SQLiteSession()
    postgres_session = PostgresSession()

    try:
        # Migrate companies
        companies = sqlite_session.query(Company).all()
        print(f"Migrating {len(companies)} companies...")

        for company in companies:
            # Create new company instance (detached from SQLite session)
            new_company = Company(
                id=company.id,
                name=company.name,
                domain=company.domain,
                website=company.website,
                careers_url=company.careers_url,
                board_type=company.board_type,
                # ... copy all fields
            )
            postgres_session.merge(new_company)

        postgres_session.commit()
        print("✅ Companies migrated successfully")

        # Migrate jobs
        jobs = sqlite_session.query(Job).all()
        print(f"Migrating {len(jobs)} jobs...")

        for job in jobs:
            new_job = Job(
                id=job.id,
                company_id=job.company_id,
                title=job.title,
                url=job.url,
                # ... copy all fields
            )
            postgres_session.merge(new_job)

        postgres_session.commit()
        print("✅ Jobs migrated successfully")

    except Exception as e:
        postgres_session.rollback()
        print(f"❌ Migration failed: {e}")
        raise
    finally:
        sqlite_session.close()
        postgres_session.close()

if __name__ == "__main__":
    migrate_data()
```

Run the migration:
```bash
python scripts/migrate_sqlite_to_postgres.py
```

**Option B: Using pgloader (For large datasets)**

Install pgloader:
```bash
# macOS
brew install pgloader

# Ubuntu
sudo apt install pgloader
```

Create a pgloader configuration file:
```lisp
; pgloader.conf
LOAD DATABASE
  FROM sqlite:///path/to/data/jobs.db
  INTO postgresql://user:pass@localhost:5432/job_sentinel

WITH include drop, create tables, create indexes, reset sequences

SET work_mem to '128MB', maintenance_work_mem to '512 MB';
```

Run pgloader:
```bash
pgloader pgloader.conf
```

### Step 5: Verify Migration

Test the connection and verify data:

```bash
# Python REPL
python

>>> from src.infrastructure.database.session import get_session
>>> from src.infrastructure.database.models import Company, Job
>>>
>>> with get_session() as db:
...     company_count = db.query(Company).count()
...     job_count = db.query(Job).count()
...     print(f"Companies: {company_count}, Jobs: {job_count}")
```

### Step 6: Test Application

Run the application to ensure everything works:

```bash
# Start Streamlit UI
streamlit run app.py

# Or run CLI
job-sentinel --help
```

## Performance Tuning

### PostgreSQL Configuration

For better performance, tune PostgreSQL settings in `postgresql.conf`:

```conf
# Recommended settings for Job Sentinel

# Memory
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 64MB
maintenance_work_mem = 128MB

# Connections
max_connections = 100

# Write-Ahead Log
wal_buffers = 16MB
checkpoint_completion_target = 0.9

# Query planner
random_page_cost = 1.1  # For SSD
effective_io_concurrency = 200  # For SSD

# Parallel query
max_worker_processes = 4
max_parallel_workers_per_gather = 2
max_parallel_workers = 4
```

Restart PostgreSQL after changes:
```bash
# macOS
brew services restart postgresql@16

# Ubuntu
sudo systemctl restart postgresql
```

### Application Configuration

Update `.env` for production:

```env
# Use connection pooling
DATABASE_URL=postgresql://user:pass@localhost:5432/job_sentinel

# Increase pool size for concurrent access
# (These are already optimized in src/infrastructure/database/session.py)
```

## Connection Pooling

Job Sentinel uses SQLAlchemy's connection pooling (configured in `src/infrastructure/database/session.py`):

```python
engine = create_engine(
    settings.database_url,
    pool_size=20,          # Persistent connections
    max_overflow=30,       # Additional connections when needed
    pool_timeout=60,       # Wait time for a connection
    pool_recycle=3600,     # Recycle connections after 1 hour
    pool_pre_ping=True,    # Verify connections before use
)
```

This is optimized for both SQLite and PostgreSQL. No changes needed!

## Troubleshooting

### Connection Refused

```
sqlalchemy.exc.OperationalError: could not connect to server
```

**Solution:**
- Check PostgreSQL is running: `pg_isready`
- Verify host/port in connection string
- Check firewall rules

### Authentication Failed

```
sqlalchemy.exc.OperationalError: FATAL: password authentication failed
```

**Solution:**
- Verify username/password in connection string
- Check `pg_hba.conf` authentication method
- Ensure user has database privileges

### Permission Denied

```
sqlalchemy.exc.ProgrammingError: permission denied for schema public
```

**Solution (PostgreSQL 15+):**
```sql
\c job_sentinel
GRANT ALL ON SCHEMA public TO job_sentinel_user;
GRANT ALL ON ALL TABLES IN SCHEMA public TO job_sentinel_user;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO job_sentinel_user;
```

### Migration Fails

```
alembic.util.exc.CommandError: Can't locate revision identified by 'xxx'
```

**Solution:**
```bash
# Reset Alembic state
alembic stamp head

# Re-run migrations
alembic upgrade head
```

## Rollback to SQLite

If you need to rollback to SQLite:

1. Update `.env`:
   ```env
   DATABASE_URL=sqlite:///data/jobs.db
   ```

2. Restart the application (it will automatically use SQLite)

3. If you backed up data, restore it:
   ```bash
   cp data/jobs.db.backup data/jobs.db
   ```

## Best Practices

### 1. Always Backup Before Migration

```bash
# Backup SQLite
cp data/jobs.db data/jobs.db.backup

# Backup PostgreSQL
pg_dump -U job_sentinel_user job_sentinel > job_sentinel_backup.sql
```

### 2. Use Environment-Specific Configurations

```env
# Development
DATABASE_URL=sqlite:///data/jobs.db

# Production
DATABASE_URL=postgresql://user:pass@prod-host:5432/job_sentinel
```

### 3. Monitor Performance

```sql
-- Check slow queries
SELECT * FROM pg_stat_statements
WHERE mean_exec_time > 1000
ORDER BY mean_exec_time DESC;

-- Check active connections
SELECT count(*) FROM pg_stat_activity;

-- Check database size
SELECT pg_size_pretty(pg_database_size('job_sentinel'));
```

### 4. Regular Maintenance

```sql
-- Vacuum and analyze (run weekly)
VACUUM ANALYZE;

-- Reindex (run monthly)
REINDEX DATABASE job_sentinel;
```

## Cloud Deployment

### Heroku

Heroku provides PostgreSQL automatically:

```bash
# Add PostgreSQL addon
heroku addons:create heroku-postgresql:mini

# Get database URL (automatically set as DATABASE_URL)
heroku config:get DATABASE_URL

# Run migrations
heroku run alembic upgrade head
```

### AWS RDS

1. Create PostgreSQL instance in RDS
2. Note endpoint, port, username, password
3. Update `.env`:
   ```env
   DATABASE_URL=postgresql://user:pass@instance.region.rds.amazonaws.com:5432/job_sentinel
   ```
4. Run migrations:
   ```bash
   alembic upgrade head
   ```

### Digital Ocean

1. Create Managed PostgreSQL cluster
2. Download CA certificate
3. Update connection string with SSL:
   ```env
   DATABASE_URL=postgresql://user:pass@host:25060/job_sentinel?sslmode=require
   ```

## Summary

PostgreSQL migration is straightforward in Job Sentinel:

✅ **Already supported** - Code is database-agnostic
✅ **One-line change** - Update `DATABASE_URL` in `.env`
✅ **Automatic migrations** - Alembic handles schema
✅ **Connection pooling** - Already optimized
✅ **Production-ready** - Handles concurrent access, large datasets

The application automatically detects and optimizes for the database type. No code changes required!
