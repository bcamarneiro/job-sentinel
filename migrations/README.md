# Database Migrations

This directory contains Alembic database migrations for Job Sentinel.

## Quick Start

### Creating a New Migration

After modifying database models in `src/infrastructure/database/models.py`:

```bash
# Auto-generate migration from model changes
./venv/bin/alembic revision --autogenerate -m "description_of_changes"

# Review the generated migration in migrations/versions/
# Edit if needed to ensure correctness
```

### Running Migrations

```bash
# Upgrade to latest version
./venv/bin/alembic upgrade head

# Upgrade by one version
./venv/bin/alembic upgrade +1

# Downgrade by one version
./venv/bin/alembic downgrade -1

# View current version
./venv/bin/alembic current

# View migration history
./venv/bin/alembic history
```

### Common Tasks

```bash
# Check pending migrations
./venv/bin/alembic current
./venv/bin/alembic history

# Show SQL without running migration (dry-run)
./venv/bin/alembic upgrade head --sql

# Stamp database to specific version (without running migrations)
./venv/bin/alembic stamp head
```

## Migration Guidelines

1. **Always review auto-generated migrations** - Alembic's autogenerate is smart but not perfect
2. **Test migrations both ways** - Ensure both upgrade and downgrade work correctly
3. **Use descriptive names** - Migration names should clearly indicate what changed
4. **One logical change per migration** - Makes rollbacks easier
5. **Batch operations for SQLite** - The `render_as_batch=True` setting handles this automatically

## Important Notes

- **Database URL**: Configured automatically from `src.config.settings.database_url`
- **SQLite Support**: Batch mode is enabled for SQLite ALTER operations
- **Models**: All models are imported from `src.infrastructure.database.models.Base`

## Manual Migrations (Archived)

The old manual migration scripts have been moved to `migrations_manual_backup/`. These were:
- `add_phase_fields.py` - 3-phase architecture fields
- `add_error_tracking.py` - Error tracking enhancements
- `add_board_config.py` - Board configuration
- `add_observability_tables.py` - Scraping observability
- `add_match_fields.py` - Matching fields

All schema changes from these scripts are now captured in the initial Alembic migration.
