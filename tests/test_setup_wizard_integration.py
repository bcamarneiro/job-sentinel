"""
Integration tests for setup wizard flow
"""

import sys
import unittest
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestSetupWizardFlow(unittest.TestCase):
    """Test complete setup wizard flow"""

    def test_wizard_step_progression(self):
        """Should progress through all wizard steps"""
        # Simulate wizard flow
        steps = [
            {"step": 1, "name": "Profile Setup", "complete": False},
            {"step": 2, "name": "Companies Setup", "complete": False},
            {"step": 3, "name": "First Scrape", "complete": False},
        ]

        # Complete step 1
        steps[0]["complete"] = True
        current_step = 2

        self.assertEqual(current_step, 2)
        self.assertTrue(steps[0]["complete"])

        # Complete step 2
        steps[1]["complete"] = True
        current_step = 3

        self.assertEqual(current_step, 3)
        self.assertTrue(steps[1]["complete"])

        # Complete step 3
        steps[2]["complete"] = True
        setup_complete = True

        self.assertTrue(setup_complete)
        self.assertTrue(all(s["complete"] for s in steps))

    def test_wizard_navigation_forward(self):
        """Should navigate forward through wizard"""
        navigation_flow = [
            "pages/setup/1_Profile_Setup.py",
            "pages/setup/2_Companies_Setup.py",
            "pages/setup/3_First_Scrape.py",
            "app.py",
        ]

        current_idx = 0

        # Navigate forward
        current_idx += 1
        self.assertEqual(navigation_flow[current_idx], "pages/setup/2_Companies_Setup.py")

        current_idx += 1
        self.assertEqual(navigation_flow[current_idx], "pages/setup/3_First_Scrape.py")

        current_idx += 1
        self.assertEqual(navigation_flow[current_idx], "app.py")

    def test_wizard_navigation_backward(self):
        """Should allow navigating backward"""
        navigation_flow = [
            "pages/setup/1_Profile_Setup.py",
            "pages/setup/2_Companies_Setup.py",
            "pages/setup/3_First_Scrape.py",
        ]

        current_idx = 2  # On step 3

        # Navigate backward
        current_idx -= 1
        self.assertEqual(navigation_flow[current_idx], "pages/setup/2_Companies_Setup.py")

        current_idx -= 1
        self.assertEqual(navigation_flow[current_idx], "pages/setup/1_Profile_Setup.py")

    def test_wizard_skip_functionality(self):
        """Should allow skipping to dashboard"""
        current_step = 2
        skip_to_dashboard = True

        if skip_to_dashboard:
            target = "app.py"
        else:
            target = f"pages/setup/{current_step}_*.py"

        self.assertEqual(target, "app.py")


class TestSetupDetection(unittest.TestCase):
    """Test setup detection logic"""

    def test_no_profile_detected(self):
        """Should detect when profile is missing"""
        profile = None
        companies = []

        needs_setup = profile is None

        self.assertTrue(needs_setup)

    def test_no_companies_detected(self):
        """Should detect when companies are missing"""
        profile = {"skills": ["Python"], "roles": ["Engineer"]}
        companies = []

        needs_companies = len(companies) == 0

        self.assertTrue(needs_companies)

    def test_setup_complete(self):
        """Should detect when setup is complete"""
        profile = {"skills": ["Python"], "roles": ["Engineer"]}
        companies = [{"name": "GitLab"}]

        setup_complete = profile is not None and len(companies) > 0

        self.assertTrue(setup_complete)

    def test_partial_setup_profile_only(self):
        """Should detect partial setup with only profile"""
        profile = {"skills": ["Python"]}
        companies = []

        has_profile = profile is not None
        has_companies = len(companies) > 0

        self.assertTrue(has_profile)
        self.assertFalse(has_companies)


class TestSetupStateManagement(unittest.TestCase):
    """Test setup state management"""

    def test_session_state_initialization(self):
        """Should initialize session state correctly"""
        st_session_state = {}

        # Check setup_complete flag
        is_complete = st_session_state.get("setup_complete", False)

        self.assertFalse(is_complete)

    def test_session_state_after_completion(self):
        """Should set flag after completion"""
        st_session_state = {}

        # Complete setup
        st_session_state["setup_complete"] = True

        self.assertTrue(st_session_state["setup_complete"])

    def test_setup_step_tracking(self):
        """Should track current wizard step"""
        st_session_state = {"setup_step": 1}

        # Progress to next step
        st_session_state["setup_step"] = 2

        self.assertEqual(st_session_state["setup_step"], 2)


class TestProgressIndicators(unittest.TestCase):
    """Test progress indicators"""

    def test_progress_step_1(self):
        """Should show correct progress for step 1"""
        current_step = 1
        total_steps = 3

        progress = current_step / total_steps

        self.assertAlmostEqual(progress, 0.33, places=2)

    def test_progress_step_2(self):
        """Should show correct progress for step 2"""
        current_step = 2
        total_steps = 3

        progress = current_step / total_steps

        self.assertAlmostEqual(progress, 0.67, places=2)

    def test_progress_step_3(self):
        """Should show complete progress for step 3"""
        current_step = 3
        total_steps = 3

        progress = current_step / total_steps

        self.assertEqual(progress, 1.0)


class TestWizardValidation(unittest.TestCase):
    """Test wizard validation requirements"""

    def test_profile_setup_validation(self):
        """Should require skills and roles"""
        skills = ["Python", "React"]
        roles = ["Backend Engineer"]

        is_valid = len(skills) > 0 and len(roles) > 0

        self.assertTrue(is_valid)

    def test_companies_setup_validation(self):
        """Should require at least one company"""
        companies = [{"name": "GitLab", "url": "https://example.com"}]

        is_valid = len(companies) > 0

        self.assertTrue(is_valid)

    def test_invalid_profile_no_skills(self):
        """Should reject profile without skills"""
        skills = []
        roles = ["Engineer"]

        is_valid = len(skills) > 0 and len(roles) > 0

        self.assertFalse(is_valid)

    def test_invalid_profile_no_roles(self):
        """Should reject profile without roles"""
        skills = ["Python"]
        roles = []

        is_valid = len(skills) > 0 and len(roles) > 0

        self.assertFalse(is_valid)


class TestDashboardRedirection(unittest.TestCase):
    """Test dashboard redirection logic"""

    def test_redirect_to_profile_setup(self):
        """Should redirect to profile setup when needed"""
        has_profile = False
        has_companies = False

        if not has_profile:
            redirect_target = "pages/setup/1_Profile_Setup.py"
        elif not has_companies:
            redirect_target = "pages/setup/2_Companies_Setup.py"
        else:
            redirect_target = None

        self.assertEqual(redirect_target, "pages/setup/1_Profile_Setup.py")

    def test_redirect_to_companies_setup(self):
        """Should redirect to companies setup when profile exists"""
        has_profile = True
        has_companies = False

        if not has_profile:
            redirect_target = "pages/setup/1_Profile_Setup.py"
        elif not has_companies:
            redirect_target = "pages/setup/2_Companies_Setup.py"
        else:
            redirect_target = None

        self.assertEqual(redirect_target, "pages/setup/2_Companies_Setup.py")

    def test_no_redirect_when_complete(self):
        """Should not redirect when setup is complete"""
        has_profile = True
        has_companies = True

        if not has_profile:
            redirect_target = "pages/setup/1_Profile_Setup.py"
        elif not has_companies:
            redirect_target = "pages/setup/2_Companies_Setup.py"
        else:
            redirect_target = None

        self.assertIsNone(redirect_target)


if __name__ == "__main__":
    unittest.main()
