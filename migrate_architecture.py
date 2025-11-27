#!/usr/bin/env python3
"""
Architecture Migration Script
Migrates from flat structure to clean architecture (Option A)
"""
import os
import shutil
from pathlib import Path

# Define the migration mapping
MIGRATIONS = {
    # Infrastructure layer
    "src/database": "src/infrastructure/database",
    "src/scrapers": "src/infrastructure/scrapers",
    "src/agents": "src/infrastructure/llm/agents",
    "src/workers": "src/infrastructure/workers",
    "src/matchers": "src/infrastructure/llm/matchers",
    "src/parsers": "src/infrastructure/parsers",

    # Application layer
    "src/services/scraper.py": "src/application/scraping/orchestrator.py",
    "src/services/scraping_job.py": "src/application/scraping/job_service.py",
    "src/services/board_detection.py": "src/application/scraping/board_detection.py",
    "src/services/matching.py": "src/application/matching/service.py",
    "src/services/company_discovery.py": "src/application/discovery/service.py",
    "src/services/company.py": "src/application/company/service.py",
    "src/services/job.py": "src/application/job/service.py",
    "src/services/url_healing.py": "src/application/discovery/url_healing.py",
    "src/services/observability.py": "src/infrastructure/observability/service.py",
    "src/services/base.py": "src/core/interfaces/base_service.py",

    # Presentation layer
    "pages": "src/presentation/streamlit/pages",
    "src/cli": "src/presentation/cli",

    # Keep utilities at root level for now
    "src/utils": "src/utils",
    "src/config.py": "src/config.py",
}


def create_init_files():
    """Create __init__.py files in all new directories"""
    base_dirs = [
        "src/core",
        "src/core/domain",
        "src/core/interfaces",
        "src/core/exceptions",
        "src/infrastructure",
        "src/infrastructure/database",
        "src/infrastructure/llm",
        "src/infrastructure/llm/agents",
        "src/infrastructure/llm/matchers",
        "src/infrastructure/http",
        "src/infrastructure/scrapers",
        "src/infrastructure/workers",
        "src/infrastructure/parsers",
        "src/infrastructure/observability",
        "src/application",
        "src/application/scraping",
        "src/application/matching",
        "src/application/discovery",
        "src/application/company",
        "src/application/job",
        "src/presentation",
        "src/presentation/streamlit",
        "src/presentation/streamlit/pages",
        "src/presentation/cli",
    ]

    for dir_path in base_dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        init_file = Path(dir_path) / "__init__.py"
        if not init_file.exists():
            init_file.write_text('"""Auto-generated module file"""\n')
            print(f"Created {init_file}")


def print_migration_plan():
    """Print what will be migrated"""
    print("\n" + "="*80)
    print("MIGRATION PLAN")
    print("="*80 + "\n")

    for src, dst in MIGRATIONS.items():
        src_path = Path(src)
        dst_path = Path(dst)

        if src_path.exists():
            if src_path.is_dir():
                file_count = len(list(src_path.rglob("*.py")))
                print(f"📁 {src} ({file_count} files) -> {dst}")
            else:
                print(f"📄 {src} -> {dst}")
        else:
            print(f"⚠️  {src} does not exist (skipping)")

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    print("🚀 Architecture Migration Tool")
    print("This script will reorganize the codebase to clean architecture")
    print("\nStep 1: Creating directory structure...")
    create_init_files()

    print("\nStep 2: Migration plan...")
    print_migration_plan()

    print("\n⚠️  This is a DRY RUN. Files have NOT been moved yet.")
    print("Next steps:")
    print("1. Review the migration plan above")
    print("2. Move files manually or modify this script to do actual copying")
    print("3. Update imports across the codebase")
    print("4. Test that everything works")
