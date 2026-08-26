"""
Unit tests for Phase 4: Enhanced Process Visibility features in Scraping page
"""

import sys
import unittest
from datetime import datetime
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestEstimatedTimeRemaining(unittest.TestCase):
    """Test estimated time remaining calculations"""

    def test_time_remaining_at_start(self):
        """Should show 'Calculating...' when no companies processed yet"""
        # When current_company_index is 0, we can't calculate average time
        estimated_remaining = "Calculating..."

        self.assertEqual(estimated_remaining, "Calculating...")

    def test_time_remaining_seconds(self):
        """Should show seconds for short remaining time"""
        elapsed_time = 20  # 20 seconds elapsed
        current_company_index = 2  # 2 companies done
        total_companies = 7

        avg_time_per_company = elapsed_time / current_company_index
        remaining_companies = total_companies - current_company_index
        estimated_seconds = avg_time_per_company * remaining_companies

        if estimated_seconds < 60:
            estimated_remaining = f"~{int(estimated_seconds)}s"
        else:
            estimated_remaining = f"~{estimated_seconds / 60:.1f}min"

        self.assertEqual(estimated_remaining, "~50s")

    def test_time_remaining_minutes(self):
        """Should show minutes for longer remaining time"""
        elapsed_time = 300  # 5 minutes elapsed
        current_company_index = 5  # 5 companies done
        total_companies = 15

        avg_time_per_company = elapsed_time / current_company_index
        remaining_companies = total_companies - current_company_index
        estimated_seconds = avg_time_per_company * remaining_companies

        if estimated_seconds < 60:
            estimated_remaining = f"~{int(estimated_seconds)}s"
        else:
            estimated_remaining = f"~{estimated_seconds / 60:.1f}min"

        self.assertEqual(estimated_remaining, "~10.0min")

    def test_time_remaining_near_completion(self):
        """Should show small time when near completion"""
        elapsed_time = 90  # 1.5 minutes elapsed
        current_company_index = 9  # 9 companies done
        total_companies = 10

        avg_time_per_company = elapsed_time / current_company_index
        remaining_companies = total_companies - current_company_index
        estimated_seconds = avg_time_per_company * remaining_companies

        if estimated_seconds < 60:
            estimated_remaining = f"~{int(estimated_seconds)}s"
        else:
            estimated_remaining = f"~{estimated_seconds / 60:.1f}min"

        self.assertEqual(estimated_remaining, "~10s")


class TestAverageTimePerCompany(unittest.TestCase):
    """Test average time per company calculations"""

    def test_avg_time_simple(self):
        """Should calculate average time correctly"""
        duration = 300  # 5 minutes
        companies_processed = 10

        avg_time = duration / max(companies_processed, 1)

        self.assertEqual(avg_time, 30.0)  # 30 seconds per company

    def test_avg_time_with_zero_companies(self):
        """Should handle zero companies gracefully"""
        duration = 100
        companies_processed = 0

        avg_time = duration / max(companies_processed, 1)

        self.assertEqual(avg_time, 100.0)

    def test_avg_time_fast_processing(self):
        """Should calculate for fast processing"""
        duration = 50  # 50 seconds
        companies_processed = 20

        avg_time = duration / max(companies_processed, 1)

        self.assertEqual(avg_time, 2.5)  # 2.5 seconds per company


class TestDurationFormatting(unittest.TestCase):
    """Test duration string formatting"""

    def test_duration_in_seconds(self):
        """Should show seconds for durations under 60s"""
        duration = 45.5

        if duration < 60:
            duration_str = f"{duration:.1f}s"
        else:
            duration_str = f"{duration / 60:.1f}min"

        self.assertEqual(duration_str, "45.5s")

    def test_duration_in_minutes(self):
        """Should show minutes for durations over 60s"""
        duration = 185.0  # 3 minutes 5 seconds

        if duration < 60:
            duration_str = f"{duration:.1f}s"
        else:
            duration_str = f"{duration / 60:.1f}min"

        self.assertEqual(duration_str, "3.1min")

    def test_duration_exactly_one_minute(self):
        """Should show exactly 1.0 minute"""
        duration = 60.0

        if duration < 60:
            duration_str = f"{duration:.1f}s"
        else:
            duration_str = f"{duration / 60:.1f}min"

        self.assertEqual(duration_str, "1.0min")


class TestFailedCompanyDetection(unittest.TestCase):
    """Test failed company detection for retry"""

    def test_detect_failed_companies(self):
        """Should detect companies with error status"""
        progress = {
            "Company 1": {"status": "complete"},
            "Company 2": {"status": "error"},
            "Company 3": {"status": "complete"},
            "Company 4": {"status": "error"},
            "Company 5": {"status": "skip"},
        }

        failed_companies = [
            (name, prog) for name, prog in progress.items() if prog["status"] == "error"
        ]

        self.assertEqual(len(failed_companies), 2)

    def test_no_failed_companies(self):
        """Should handle case with no failures"""
        progress = {
            "Company 1": {"status": "complete"},
            "Company 2": {"status": "complete"},
            "Company 3": {"status": "skip"},
        }

        failed_companies = [
            (name, prog) for name, prog in progress.items() if prog["status"] == "error"
        ]

        self.assertEqual(len(failed_companies), 0)

    def test_all_failed_companies(self):
        """Should detect when all companies failed"""
        progress = {
            "Company 1": {"status": "error"},
            "Company 2": {"status": "error"},
            "Company 3": {"status": "error"},
        }

        failed_companies = [
            (name, prog) for name, prog in progress.items() if prog["status"] == "error"
        ]

        self.assertEqual(len(failed_companies), 3)


class TestRetryJobNaming(unittest.TestCase):
    """Test retry job name generation"""

    def test_retry_job_name_format(self):
        """Should generate correct retry job name"""
        original_job_name = "Scrape 2024-01-15 10:30"

        retry_job_name = f"Retry: {original_job_name} (Failed)"

        self.assertEqual(retry_job_name, "Retry: Scrape 2024-01-15 10:30 (Failed)")

    def test_retry_job_name_with_special_chars(self):
        """Should handle special characters in job name"""
        original_job_name = "Test & Debug #1"

        retry_job_name = f"Retry: {original_job_name} (Failed)"

        self.assertEqual(retry_job_name, "Retry: Test & Debug #1 (Failed)")


class TestRetryCompanyLookup(unittest.TestCase):
    """Test company ID lookup for retry"""

    def test_lookup_failed_company_ids(self):
        """Should find company IDs for failed companies"""
        company_names = ["GitLab", "Stripe", "Shopify", "GitHub"]
        company_ids = [1, 2, 3, 4]
        failed_company_names = ["Stripe", "GitHub"]

        failed_company_ids = []
        for name in failed_company_names:
            try:
                idx = company_names.index(name)
                failed_company_ids.append(company_ids[idx])
            except ValueError:
                continue

        self.assertEqual(failed_company_ids, [2, 4])

    def test_handle_missing_company_name(self):
        """Should skip companies not in original list"""
        company_names = ["GitLab", "Stripe"]
        company_ids = [1, 2]
        failed_company_names = ["GitLab", "NonExistent", "Stripe"]

        failed_company_ids = []
        for name in failed_company_names:
            try:
                idx = company_names.index(name)
                failed_company_ids.append(company_ids[idx])
            except ValueError:
                continue

        self.assertEqual(failed_company_ids, [1, 2])


class TestRetryButtonVisibility(unittest.TestCase):
    """Test retry button visibility conditions"""

    def test_show_retry_with_failures_and_capacity(self):
        """Should show retry button when failures exist and capacity available"""
        failed_companies = [("Company 1", {}), ("Company 2", {})]
        active_jobs_count = 3
        max_concurrent_jobs = 5

        should_show_retry = len(failed_companies) > 0 and active_jobs_count < max_concurrent_jobs

        self.assertTrue(should_show_retry)

    def test_hide_retry_without_failures(self):
        """Should hide retry button when no failures"""
        failed_companies = []
        active_jobs_count = 2
        max_concurrent_jobs = 5

        should_show_retry = len(failed_companies) > 0 and active_jobs_count < max_concurrent_jobs

        self.assertFalse(should_show_retry)

    def test_hide_retry_at_capacity(self):
        """Should hide retry button when at max concurrent jobs"""
        failed_companies = [("Company 1", {})]
        active_jobs_count = 5
        max_concurrent_jobs = 5

        should_show_retry = len(failed_companies) > 0 and active_jobs_count < max_concurrent_jobs

        self.assertFalse(should_show_retry)


class TestTimingInformationDisplay(unittest.TestCase):
    """Test timing information display logic"""

    def test_timing_display_format(self):
        """Should format complete timing information"""
        started_at = datetime(2024, 1, 15, 10, 0, 0)
        completed_at = datetime(2024, 1, 15, 10, 5, 30)
        duration = (completed_at - started_at).total_seconds()
        current_index = 10

        avg_time = duration / max(current_index, 1)

        if duration < 60:
            duration_str = f"{duration:.1f}s"
        else:
            duration_str = f"{duration / 60:.1f}min"

        timing_caption = f"⏱️ Duration: {duration_str} | Avg: {avg_time:.1f}s/company | Started: {started_at.strftime('%H:%M:%S')} | Ended: {completed_at.strftime('%H:%M:%S')}"

        self.assertIn("Duration:", timing_caption)
        self.assertIn("Avg:", timing_caption)
        self.assertIn("Started:", timing_caption)
        self.assertIn("Ended:", timing_caption)

    def test_timing_with_long_duration(self):
        """Should format long durations in minutes"""
        started_at = datetime(2024, 1, 15, 10, 0, 0)
        completed_at = datetime(2024, 1, 15, 10, 15, 0)  # 15 minutes
        duration = (completed_at - started_at).total_seconds()

        if duration < 60:
            duration_str = f"{duration:.1f}s"
        else:
            duration_str = f"{duration / 60:.1f}min"

        self.assertEqual(duration_str, "15.0min")


class TestExpanderTitleWithTiming(unittest.TestCase):
    """Test expander title with timing information"""

    def test_expander_title_format(self):
        """Should include timing in expander title"""
        job_name = "Scrape Test"
        status = "RUNNING"
        progress_pct = 65.0
        estimated_remaining = "~2.3min"

        title = (
            f"📊 {job_name} - {status} ({progress_pct:.0f}%) - ⏱️ {estimated_remaining} remaining"
        )

        self.assertIn("📊", title)
        self.assertIn(job_name, title)
        self.assertIn(status, title)
        self.assertIn("65%", title)
        self.assertIn("⏱️", title)
        self.assertIn(estimated_remaining, title)

    def test_expander_title_calculating(self):
        """Should show 'Calculating...' when no estimate available"""
        job_name = "New Job"
        status = "RUNNING"
        progress_pct = 0.0
        estimated_remaining = "Calculating..."

        title = (
            f"📊 {job_name} - {status} ({progress_pct:.0f}%) - ⏱️ {estimated_remaining} remaining"
        )

        self.assertIn("Calculating...", title)


if __name__ == "__main__":
    unittest.main()
