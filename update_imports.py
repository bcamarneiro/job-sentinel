#!/usr/bin/env python3
"""
Import Update Script
Updates all imports to reflect the new architecture
"""
import re
from pathlib import Path
from typing import Dict, List, Tuple

# Define import mappings (old -> new)
IMPORT_MAPPINGS = {
    # Infrastructure
    r"from src\.database": "from src.infrastructure.database",
    r"import src\.database": "import src.infrastructure.database",
    r"from src\.scrapers": "from src.infrastructure.scrapers",
    r"import src\.scrapers": "import src.infrastructure.scrapers",
    r"from src\.agents": "from src.infrastructure.llm.agents",
    r"import src\.agents": "import src.infrastructure.llm.agents",
    r"from src\.workers": "from src.infrastructure.workers",
    r"import src\.workers": "import src.infrastructure.workers",
    r"from src\.matchers": "from src.infrastructure.llm.matchers",
    r"import src\.matchers": "import src.infrastructure.llm.matchers",
    r"from src\.parsers": "from src.infrastructure.parsers",
    r"import src\.parsers": "import src.infrastructure.parsers",

    # Application services
    r"from src\.services\.scraper": "from src.application.scraping.orchestrator",
    r"import src\.services\.scraper": "import src.application.scraping.orchestrator",
    r"from src\.services\.scraping_job": "from src.application.scraping.job_service",
    r"import src\.services\.scraping_job": "import src.application.scraping.job_service",
    r"from src\.services\.board_detection": "from src.application.scraping.board_detection",
    r"import src\.services\.board_detection": "import src.application.scraping.board_detection",
    r"from src\.services\.matching": "from src.application.matching.service",
    r"import src\.services\.matching": "import src.application.matching.service",
    r"from src\.services\.company_discovery": "from src.application.discovery.service",
    r"import src\.services\.company_discovery": "import src.application.discovery.service",
    r"from src\.services\.company": "from src.application.company.service",
    r"import src\.services\.company": "import src.application.company.service",
    r"from src\.services\.job": "from src.application.job.service",
    r"import src\.services\.job": "import src.application.job.service",
    r"from src\.services\.url_healing": "from src.application.discovery.url_healing",
    r"import src\.services\.url_healing": "import src.application.discovery.url_healing",
    r"from src\.services\.observability": "from src.infrastructure.observability.service",
    r"import src\.services\.observability": "import src.infrastructure.observability.service",
    r"from src\.services\.base": "from src.core.interfaces.base_service",
    r"import src\.services\.base": "import src.core.interfaces.base_service",

    # Presentation (for absolute imports in streamlit)
    r"from pages\.": "from src.presentation.streamlit.pages.",
    r"import pages\.": "import src.presentation.streamlit.pages.",
    r"from src\.cli": "from src.presentation.cli",
    r"import src\.cli": "import src.presentation.cli",

    # Database specific imports (common pattern)
    r"from database\.models": "from src.infrastructure.database.models",
    r"from database\.session": "from src.infrastructure.database.session",
    r"import database\.models": "import src.infrastructure.database.models",
    r"import database\.session": "import src.infrastructure.database.session",
}


def update_file_imports(file_path: Path) -> Tuple[int, List[str]]:
    """Update imports in a single file"""
    try:
        content = file_path.read_text(encoding='utf-8')
        original_content = content
        changes_made = []

        for old_pattern, new_import in IMPORT_MAPPINGS.items():
            # Find all matches
            matches = list(re.finditer(old_pattern, content))
            if matches:
                content = re.sub(old_pattern, new_import, content)
                for match in matches:
                    changes_made.append(f"  {match.group()} -> {new_import}")

        if content != original_content:
            file_path.write_text(content, encoding='utf-8')
            return len(changes_made), changes_made
        return 0, []

    except Exception as e:
        print(f"❌ Error processing {file_path}: {e}")
        return 0, []


def find_python_files() -> List[Path]:
    """Find all Python files in the project"""
    python_files = []

    # Search in src directory
    for py_file in Path("src").rglob("*.py"):
        python_files.append(py_file)

    # Search in root directory for any remaining files
    for py_file in Path(".").glob("*.py"):
        if py_file.name not in ["setup.py", "migrate_architecture.py", "update_imports.py", "execute_migration.sh"]:
            python_files.append(py_file)

    # Search in tests directory
    if Path("tests").exists():
        for py_file in Path("tests").rglob("*.py"):
            python_files.append(py_file)

    return python_files


def main():
    print("🔄 Updating Imports")
    print("=" * 80)
    print()

    python_files = find_python_files()
    print(f"Found {len(python_files)} Python files to process\n")

    total_changes = 0
    files_modified = 0

    for file_path in python_files:
        changes_count, changes = update_file_imports(file_path)
        if changes_count > 0:
            files_modified += 1
            total_changes += changes_count
            print(f"📝 {file_path} ({changes_count} changes)")
            for change in changes:
                print(change)
            print()

    print("=" * 80)
    print(f"✅ Complete!")
    print(f"   Files modified: {files_modified}/{len(python_files)}")
    print(f"   Total changes: {total_changes}")
    print()

    if files_modified == 0:
        print("ℹ️  No imports needed updating")
    else:
        print("⚠️  Please review the changes and test the application")


if __name__ == "__main__":
    main()
