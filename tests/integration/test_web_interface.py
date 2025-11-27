"""Test script to verify web interface functionality."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

def test_imports():
    """Test that all pages can be imported without errors."""
    print("=" * 50)
    print("Testing page imports...")
    print("=" * 50)

    pages = {
        "app.py": "Main Dashboard",
        "pages/1_📋_Jobs.py": "Jobs Page",
        "pages/2_🏢_Companies.py": "Companies Page",
        "pages/3_⚙️_Scraping.py": "Scraping Page",
        "pages/4_👤_Profile.py": "Profile Page",
    }

    errors = []

    for page_file, page_name in pages.items():
        try:
            with open(page_file) as f:
                code = compile(f.read(), page_file, 'exec')
            print(f"✓ {page_name} syntax OK")
        except Exception as e:
            print(f"✗ {page_name} ERROR: {e}")
            errors.append((page_name, str(e)))

    return errors

def test_services():
    """Test service layer imports and basic functionality."""
    print("\n" + "=" * 50)
    print("Testing service layer...")
    print("=" * 50)

    errors = []

    try:
        from src.application.company.service import CompanyService
        from src.application.job.service import JobService
        from src.application.matching.service import MatchingService
        from src.application.scraping.orchestrator import ScraperService
        from src.infrastructure.database.session import get_session

        print("✓ Service imports OK")

        # Test service instantiation
        with get_session() as db:
            company_service = CompanyService(db)
            job_service = JobService(db)
            matching_service = MatchingService(db)
            scraper_service = ScraperService(db)

            print("✓ Service instantiation OK")

            # Test basic service methods
            try:
                company_stats = company_service.get_company_stats()
                print(f"✓ Company stats: {company_stats}")
            except Exception as e:
                errors.append(("CompanyService.get_company_stats", str(e)))
                print(f"✗ CompanyService.get_company_stats: {e}")

            try:
                job_stats = job_service.get_job_stats()
                print(f"✓ Job stats: {job_stats}")
            except Exception as e:
                errors.append(("JobService.get_job_stats", str(e)))
                print(f"✗ JobService.get_job_stats: {e}")

            try:
                match_stats = matching_service.get_match_stats()
                print(f"✓ Match stats: {match_stats}")
            except Exception as e:
                errors.append(("MatchingService.get_match_stats", str(e)))
                print(f"✗ MatchingService.get_match_stats: {e}")

    except Exception as e:
        errors.append(("Service Layer Import", str(e)))
        print(f"✗ Service layer import error: {e}")

    return errors

def test_database_schema():
    """Test database schema and required columns."""
    print("\n" + "=" * 50)
    print("Testing database schema...")
    print("=" * 50)

    errors = []

    try:
        from sqlalchemy import text
        from src.infrastructure.database.session import get_session

        with get_session() as db:
            # Check companies table
            result = db.execute(text("PRAGMA table_info(companies)"))
            company_columns = {row[1] for row in result.fetchall()}

            required_company_cols = {"board_type", "board_identifier"}
            missing_company = required_company_cols - company_columns

            if missing_company:
                errors.append(("companies table", f"Missing columns: {missing_company}"))
                print(f"✗ companies table missing: {missing_company}")
            else:
                print(f"✓ companies table has all required columns")

            # Check match_scores table
            result = db.execute(text("PRAGMA table_info(match_scores)"))
            match_columns = {row[1] for row in result.fetchall()}

            required_match_cols = {"reasons", "missing_skills"}
            missing_match = required_match_cols - match_columns

            if missing_match:
                errors.append(("match_scores table", f"Missing columns: {missing_match}"))
                print(f"✗ match_scores table missing: {missing_match}")
            else:
                print(f"✓ match_scores table has all required columns")

    except Exception as e:
        errors.append(("Database Schema Check", str(e)))
        print(f"✗ Database schema check error: {e}")

    return errors

def main():
    """Run all tests."""
    print("\n" + "=" * 50)
    print("JOB SENTINEL WEB INTERFACE TESTS")
    print("=" * 50 + "\n")

    all_errors = []

    # Run tests
    all_errors.extend(test_imports())
    all_errors.extend(test_services())
    all_errors.extend(test_database_schema())

    # Summary
    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)

    if not all_errors:
        print("✅ All tests passed!")
        return 0
    else:
        print(f"❌ Found {len(all_errors)} error(s):\n")
        for test_name, error in all_errors:
            print(f"  • {test_name}")
            print(f"    {error}\n")
        return 1

if __name__ == "__main__":
    sys.exit(main())
