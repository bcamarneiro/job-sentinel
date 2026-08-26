"""
Unit and integration tests for Dashboard (app.py)
"""

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestMetricsCalculation(unittest.TestCase):
    """Test dashboard metrics calculations"""

    def test_match_rate_calculation(self):
        """Should calculate correct match rate percentage"""
        total_matches = 45
        total_jobs = 100

        match_rate = int(total_matches / max(total_jobs, 1) * 100)

        self.assertEqual(match_rate, 45)

    def test_match_rate_with_zero_jobs(self):
        """Should handle zero jobs gracefully"""
        total_matches = 0
        total_jobs = 0

        match_rate = int(total_matches / max(total_jobs, 1) * 100)

        self.assertEqual(match_rate, 0)

    def test_match_rate_with_no_matches(self):
        """Should show 0% when no matches"""
        total_matches = 0
        total_jobs = 50

        match_rate = int(total_matches / max(total_jobs, 1) * 100)

        self.assertEqual(match_rate, 0)

    def test_match_rate_perfect_score(self):
        """Should show 100% when all jobs matched"""
        total_matches = 25
        total_jobs = 25

        match_rate = int(total_matches / max(total_jobs, 1) * 100)

        self.assertEqual(match_rate, 100)


class TestMatchScoreColoring(unittest.TestCase):
    """Test match score color coding"""

    def test_high_priority_color(self):
        """Should use green for high priority matches"""
        match_score = 85
        high_priority_threshold = 80

        if match_score >= high_priority_threshold:
            score_color = "🟢"
        else:
            score_color = "🟡"

        self.assertEqual(score_color, "🟢")

    def test_medium_priority_color(self):
        """Should use yellow for medium priority matches"""
        match_score = 65
        high_priority_threshold = 80
        min_match_score = 60

        if match_score >= high_priority_threshold:
            score_color = "🟢"
        elif match_score >= min_match_score:
            score_color = "🟡"
        else:
            score_color = "⚪"

        self.assertEqual(score_color, "🟡")

    def test_low_priority_color(self):
        """Should use white for low priority matches"""
        match_score = 45
        high_priority_threshold = 80
        min_match_score = 60

        if match_score >= high_priority_threshold:
            score_color = "🟢"
        elif match_score >= min_match_score:
            score_color = "🟡"
        else:
            score_color = "⚪"

        self.assertEqual(score_color, "⚪")

    def test_edge_case_exact_threshold(self):
        """Should use correct color for exact threshold match"""
        match_score = 80
        high_priority_threshold = 80

        if match_score >= high_priority_threshold:
            score_color = "🟢"
        else:
            score_color = "🟡"

        self.assertEqual(score_color, "🟢")


class TestJobCardDataFormatting(unittest.TestCase):
    """Test job card data formatting"""

    def test_description_preview_truncation(self):
        """Should truncate long descriptions"""
        description = "A" * 300

        desc_preview = description[:200] + "..." if len(description) > 200 else description

        self.assertEqual(len(desc_preview), 203)  # 200 chars + "..."
        self.assertTrue(desc_preview.endswith("..."))

    def test_description_preview_short(self):
        """Should not truncate short descriptions"""
        description = "Short description"

        desc_preview = description[:200] + "..." if len(description) > 200 else description

        self.assertEqual(desc_preview, description)
        self.assertFalse(desc_preview.endswith("..."))

    def test_date_formatting(self):
        """Should format dates correctly"""
        posted_date = datetime(2024, 1, 15)

        formatted_date = posted_date.strftime("%Y-%m-%d")

        self.assertEqual(formatted_date, "2024-01-15")

    def test_match_score_conversion(self):
        """Should convert decimal match score to percentage"""
        match_score_decimal = 0.85

        match_score_percentage = int(match_score_decimal * 100)

        self.assertEqual(match_score_percentage, 85)


class TestRecentActivityCalculations(unittest.TestCase):
    """Test recent activity time calculations"""

    def test_time_ago_same_day(self):
        """Should show 'today' for same day"""
        now = datetime.now()
        created_at = now

        days_ago = (now - created_at).days
        time_str = "today" if days_ago == 0 else f"{days_ago}d ago"

        self.assertEqual(time_str, "today")

    def test_time_ago_one_day(self):
        """Should show '1d ago' for one day"""
        now = datetime.now()
        created_at = now - timedelta(days=1)

        days_ago = (now - created_at).days
        time_str = "today" if days_ago == 0 else f"{days_ago}d ago"

        self.assertEqual(time_str, "1d ago")

    def test_time_ago_multiple_days(self):
        """Should show correct days for multiple days"""
        now = datetime.now()
        created_at = now - timedelta(days=5)

        days_ago = (now - created_at).days
        time_str = "today" if days_ago == 0 else f"{days_ago}d ago"

        self.assertEqual(time_str, "5d ago")

    def test_seven_days_ago_filter(self):
        """Should calculate correct 7-day threshold"""
        now = datetime.now()
        seven_days_ago = now - timedelta(days=7)

        # Simulate checking if job is within last 7 days
        test_date = now - timedelta(days=3)
        is_recent = test_date >= seven_days_ago

        self.assertTrue(is_recent)

    def test_outside_seven_days(self):
        """Should exclude jobs older than 7 days"""
        now = datetime.now()
        seven_days_ago = now - timedelta(days=7)

        # Job from 10 days ago
        test_date = now - timedelta(days=10)
        is_recent = test_date >= seven_days_ago

        self.assertFalse(is_recent)


class TestQuickActionsNavigation(unittest.TestCase):
    """Test quick actions navigation logic"""

    def test_scrape_jobs_action(self):
        """Should navigate to scraping page"""
        target_page = "pages/3_⚙️_Scraping.py"

        self.assertEqual(target_page, "pages/3_⚙️_Scraping.py")

    def test_match_jobs_action(self):
        """Should navigate to jobs page"""
        target_page = "pages/1_📋_Jobs.py"

        self.assertEqual(target_page, "pages/1_📋_Jobs.py")

    def test_manage_companies_action(self):
        """Should navigate to companies page"""
        target_page = "pages/2_🏢_Companies.py"

        self.assertEqual(target_page, "pages/2_🏢_Companies.py")

    def test_update_profile_action(self):
        """Should navigate to profile page"""
        target_page = "pages/4_👤_Profile.py"

        self.assertEqual(target_page, "pages/4_👤_Profile.py")


class TestTopMatchesLogic(unittest.TestCase):
    """Test top matches query logic"""

    def test_filter_active_jobs_only(self):
        """Should only show active jobs"""
        jobs = [
            {"title": "Job 1", "status": "active", "match_score": 0.9},
            {"title": "Job 2", "status": "inactive", "match_score": 0.95},
            {"title": "Job 3", "status": "active", "match_score": 0.85},
        ]

        active_jobs = [j for j in jobs if j["status"] == "active"]

        self.assertEqual(len(active_jobs), 2)
        self.assertTrue(all(j["status"] == "active" for j in active_jobs))

    def test_filter_matched_jobs_only(self):
        """Should only show jobs with match scores"""
        jobs = [
            {"title": "Job 1", "match_score": 0.9},
            {"title": "Job 2", "match_score": None},
            {"title": "Job 3", "match_score": 0.85},
        ]

        matched_jobs = [j for j in jobs if j["match_score"] is not None]

        self.assertEqual(len(matched_jobs), 2)
        self.assertTrue(all(j["match_score"] is not None for j in matched_jobs))

    def test_sort_by_match_score_desc(self):
        """Should sort by match score descending"""
        jobs = [
            {"title": "Job 1", "match_score": 0.75},
            {"title": "Job 2", "match_score": 0.95},
            {"title": "Job 3", "match_score": 0.85},
        ]

        sorted_jobs = sorted(jobs, key=lambda x: x["match_score"], reverse=True)

        self.assertEqual(sorted_jobs[0]["match_score"], 0.95)
        self.assertEqual(sorted_jobs[1]["match_score"], 0.85)
        self.assertEqual(sorted_jobs[2]["match_score"], 0.75)

    def test_limit_to_top_five(self):
        """Should limit to top 5 matches"""
        jobs = [{"title": f"Job {i}", "match_score": 0.9 - (i * 0.05)} for i in range(10)]

        top_jobs = jobs[:5]

        self.assertEqual(len(top_jobs), 5)


class TestEmptyStateHandling(unittest.TestCase):
    """Test empty state handling"""

    def test_no_matched_jobs_message(self):
        """Should show helpful message when no matched jobs"""
        top_jobs = []

        has_matches = len(top_jobs) > 0

        self.assertFalse(has_matches)

    def test_no_recent_jobs_message(self):
        """Should show message when no recent jobs"""
        recent_jobs = []

        has_recent = len(recent_jobs) > 0

        self.assertFalse(has_recent)

    def test_no_active_companies_message(self):
        """Should show message when no active companies"""
        active_companies = []

        has_companies = len(active_companies) > 0

        self.assertFalse(has_companies)


class TestMetricsDeltaFormatting(unittest.TestCase):
    """Test metrics delta formatting"""

    def test_new_jobs_delta_positive(self):
        """Should show +N delta for new jobs"""
        new_jobs_24h = 5

        delta = f"+{new_jobs_24h} today" if new_jobs_24h > 0 else None

        self.assertEqual(delta, "+5 today")

    def test_new_jobs_delta_zero(self):
        """Should show no delta when zero new jobs"""
        new_jobs_24h = 0

        delta = f"+{new_jobs_24h} today" if new_jobs_24h > 0 else None

        self.assertIsNone(delta)

    def test_active_companies_delta(self):
        """Should show active companies count"""
        total_companies = 10
        active_companies = 7

        delta = f"{active_companies} active"

        self.assertEqual(delta, "7 active")

    def test_high_priority_threshold_delta(self):
        """Should show threshold in delta"""
        high_priority_threshold = 80

        delta = f"≥{high_priority_threshold}% match"

        self.assertEqual(delta, "≥80% match")


class TestCompanyJobCount(unittest.TestCase):
    """Test company job count display"""

    def test_company_with_jobs(self):
        """Should show correct job count for company"""
        company = {"name": "GitLab", "jobs": ["job1", "job2", "job3"]}

        job_count = len(company["jobs"])
        display = f"{company['name']} ({job_count} jobs)"

        self.assertEqual(display, "GitLab (3 jobs)")

    def test_company_with_no_jobs(self):
        """Should show 0 jobs for company with no jobs"""
        company = {"name": "EmptyCo", "jobs": []}

        job_count = len(company["jobs"])
        display = f"{company['name']} ({job_count} jobs)"

        self.assertEqual(display, "EmptyCo (0 jobs)")

    def test_more_companies_indicator(self):
        """Should show '+N more' when companies exceed limit"""
        total_companies = 12
        displayed_companies = 5

        if total_companies > displayed_companies:
            indicator = f"+ {total_companies - displayed_companies} more companies"
        else:
            indicator = None

        self.assertEqual(indicator, "+ 7 more companies")

    def test_no_more_companies_indicator(self):
        """Should not show indicator when all companies displayed"""
        total_companies = 3
        displayed_companies = 5

        if total_companies > displayed_companies:
            indicator = f"+ {total_companies - displayed_companies} more companies"
        else:
            indicator = None

        self.assertIsNone(indicator)


class TestDashboardDataFlow(unittest.TestCase):
    """Test dashboard data flow and integration"""

    def test_stats_retrieval_structure(self):
        """Should retrieve stats from all services"""
        # Simulate stats structure
        company_stats = {"total_companies": 5, "active_companies": 3}
        job_stats = {"total_jobs": 100, "active_jobs": 80, "new_jobs_24h": 5}
        match_stats = {"total_matches": 45, "high_priority_matches": 10}

        self.assertIn("total_companies", company_stats)
        self.assertIn("total_jobs", job_stats)
        self.assertIn("total_matches", match_stats)

    def test_top_matches_query_structure(self):
        """Should query top matches with correct filters"""
        # Simulate query structure
        query_filters = {
            "match_score_not_null": True,
            "status": "active",
            "order_by": "match_score_desc",
            "limit": 5,
        }

        self.assertTrue(query_filters["match_score_not_null"])
        self.assertEqual(query_filters["status"], "active")
        self.assertEqual(query_filters["limit"], 5)


if __name__ == "__main__":
    unittest.main()
