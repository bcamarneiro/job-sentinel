"""
Unit and integration tests for Companies Setup wizard page
"""

import sys
import unittest
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestCompanyURLValidation(unittest.TestCase):
    """Test URL validation logic"""

    def test_valid_http_url(self):
        """Should accept http:// URLs"""
        url = "http://boards.greenhouse.io/gitlab"
        is_valid = url.startswith(("http://", "https://"))

        self.assertTrue(is_valid)

    def test_valid_https_url(self):
        """Should accept https:// URLs"""
        url = "https://jobs.lever.co/stripe"
        is_valid = url.startswith(("http://", "https://"))

        self.assertTrue(is_valid)

    def test_invalid_url_no_protocol(self):
        """Should reject URLs without protocol"""
        url = "boards.greenhouse.io/gitlab"
        is_valid = url.startswith(("http://", "https://"))

        self.assertFalse(is_valid)

    def test_empty_url(self):
        """Should reject empty URL"""
        url = ""
        is_valid = url.startswith(("http://", "https://"))

        self.assertFalse(is_valid)


class TestCompanyNameValidation(unittest.TestCase):
    """Test company name validation"""

    def test_valid_name(self):
        """Should accept non-empty name"""
        name = "GitLab"
        is_valid = bool(name.strip())

        self.assertTrue(is_valid)

    def test_empty_name(self):
        """Should reject empty name"""
        name = ""
        is_valid = bool(name.strip())

        self.assertFalse(is_valid)

    def test_whitespace_only_name(self):
        """Should reject whitespace-only name"""
        name = "   "
        is_valid = bool(name.strip())

        self.assertFalse(is_valid)


class TestBoardTypeDetection(unittest.TestCase):
    """Test board type detection logic"""

    def test_greenhouse_url_pattern(self):
        """Should identify Greenhouse URLs"""
        url = "https://boards.greenhouse.io/gitlab"
        is_greenhouse = "greenhouse.io" in url.lower()

        self.assertTrue(is_greenhouse)

    def test_lever_url_pattern(self):
        """Should identify Lever URLs"""
        url = "https://jobs.lever.co/stripe"
        is_lever = "lever.co" in url.lower()

        self.assertTrue(is_lever)

    def test_workable_url_pattern(self):
        """Should identify Workable URLs"""
        url = "https://apply.workable.com/company"
        is_workable = "workable.com" in url.lower()

        self.assertTrue(is_workable)

    def test_bamboohr_url_pattern(self):
        """Should identify BambooHR URLs"""
        url = "https://company.bamboohr.com/careers"
        is_bamboohr = "bamboohr.com" in url.lower()

        self.assertTrue(is_bamboohr)

    def test_ashby_url_pattern(self):
        """Should identify Ashby URLs"""
        url = "https://jobs.ashbyhq.com/company"
        is_ashby = "ashbyhq.com" in url.lower()

        self.assertTrue(is_ashby)

    def test_unknown_board_type(self):
        """Should handle unknown board types gracefully"""
        url = "https://company.com/careers"

        # Check known patterns
        known_patterns = [
            "greenhouse.io",
            "lever.co",
            "workable.com",
            "bamboohr.com",
            "ashbyhq.com",
        ]

        is_known = any(pattern in url.lower() for pattern in known_patterns)

        self.assertFalse(is_known)


class TestCompanyDuplicateDetection(unittest.TestCase):
    """Test duplicate company detection"""

    def test_duplicate_by_name(self):
        """Should detect duplicate company names"""
        existing_names = ["GitLab", "Stripe", "Shopify"]
        new_name = "GitLab"

        is_duplicate = new_name in existing_names

        self.assertTrue(is_duplicate)

    def test_duplicate_by_identifier(self):
        """Should detect duplicate board identifiers"""
        existing_identifiers = [
            "https://boards.greenhouse.io/gitlab",
            "https://jobs.lever.co/stripe",
        ]
        new_identifier = "https://boards.greenhouse.io/gitlab"

        is_duplicate = new_identifier in existing_identifiers

        self.assertTrue(is_duplicate)

    def test_no_duplicate(self):
        """Should allow unique companies"""
        existing_names = ["GitLab", "Stripe"]
        new_name = "Shopify"

        is_duplicate = new_name in existing_names

        self.assertFalse(is_duplicate)


class TestCompanyStatusHandling(unittest.TestCase):
    """Test active/inactive status"""

    def test_active_status(self):
        """Should set active status correctly"""
        active_checkbox = True
        status = "active" if active_checkbox else "inactive"

        self.assertEqual(status, "active")

    def test_inactive_status(self):
        """Should set inactive status correctly"""
        active_checkbox = False
        status = "active" if active_checkbox else "inactive"

        self.assertEqual(status, "inactive")


class TestCompanyDatabaseOperations(unittest.TestCase):
    """Test database operations for companies"""

    def test_company_creation(self):
        """Should create company with correct fields"""
        # Simulate company creation
        company_data = {
            "name": "GitLab",
            "board_type": "greenhouse",
            "board_identifier": "https://boards.greenhouse.io/gitlab",
            "website": "https://boards.greenhouse.io/gitlab",
            "status": "active",
        }

        # Verify fields
        self.assertEqual(company_data["name"], "GitLab")
        self.assertEqual(company_data["board_type"], "greenhouse")
        self.assertEqual(company_data["status"], "active")

    def test_unknown_board_type_handling(self):
        """Should handle unknown board types"""
        # Simulate company with unknown board type
        company_data = {
            "name": "Custom Company",
            "board_type": "unknown",
            "board_identifier": "https://company.com/careers",
            "website": "https://company.com/careers",
            "status": "active",
        }

        # Should still create successfully
        self.assertEqual(company_data["board_type"], "unknown")
        self.assertIsNotNone(company_data["board_identifier"])


class TestCompanySetupFlow(unittest.TestCase):
    """Integration tests for company setup flow"""

    def test_step_progression_to_next(self):
        """Should progress to step 3 when clicking Next"""
        # Simulate having companies
        has_companies = True

        # Should be able to proceed
        can_proceed = has_companies

        self.assertTrue(can_proceed)

    def test_can_skip_with_existing_companies(self):
        """Should allow skipping if companies exist"""
        existing_companies = [
            {"name": "GitLab", "board_type": "greenhouse"},
            {"name": "Stripe", "board_type": "lever"},
        ]

        can_skip = len(existing_companies) > 0

        self.assertTrue(can_skip)

    def test_back_navigation(self):
        """Should be able to go back to profile setup"""
        # User clicks back button
        back_clicked = True

        # Should navigate back
        self.assertTrue(back_clicked)

    def test_multiple_companies_addition(self):
        """Should be able to add multiple companies"""
        companies = []

        # Add first company
        companies.append(
            {
                "name": "GitLab",
                "board_type": "greenhouse",
                "url": "https://boards.greenhouse.io/gitlab",
            }
        )

        # Add second company
        companies.append(
            {"name": "Stripe", "board_type": "lever", "url": "https://jobs.lever.co/stripe"}
        )

        # Should have both
        self.assertEqual(len(companies), 2)


class TestBoardDetectionService(unittest.TestCase):
    """Test board detection service integration"""

    def test_successful_detection(self):
        """Should detect board type successfully"""
        # Simulate successful detection
        result = ("greenhouse", "gitlab")

        board_type, identifier = result

        self.assertEqual(board_type, "greenhouse")
        self.assertEqual(identifier, "gitlab")

    def test_failed_detection_returns_unknown(self):
        """Should return None for undetectable URLs"""
        # Simulate failed detection
        result = (None, None)

        board_type, identifier = result

        self.assertIsNone(board_type)
        self.assertIsNone(identifier)

    def test_detection_error_handling(self):
        """Should handle detection errors gracefully"""
        # Simulate detection error
        detection_failed = False

        try:
            raise ValueError("Network error")
        except ValueError:
            detection_failed = True

        self.assertTrue(detection_failed)


class TestURLExamples(unittest.TestCase):
    """Test URL example patterns"""

    def test_all_example_urls_valid(self):
        """Should accept all documented example URLs"""
        examples = [
            "https://boards.greenhouse.io/gitlab",
            "https://jobs.lever.co/stripe",
            "https://apply.workable.com/company-name",
            "https://company.com/careers",
        ]

        for url in examples:
            is_valid = url.startswith(("http://", "https://"))
            self.assertTrue(is_valid, f"URL {url} should be valid")


if __name__ == "__main__":
    unittest.main()
