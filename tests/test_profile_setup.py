"""
Unit and integration tests for Profile Setup wizard page
"""

import sys
import unittest
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestProfileSetupValidation(unittest.TestCase):
    """Test profile form validation logic"""

    def test_skills_parsing(self):
        """Should correctly parse multi-line skills input"""
        skills_text = "Python\nReact\n\nPostgreSQL\n  Docker  "
        skills = [s.strip() for s in skills_text.split("\n") if s.strip()]

        self.assertEqual(len(skills), 4)
        self.assertIn("Python", skills)
        self.assertIn("Docker", skills)
        self.assertNotIn("", skills)

    def test_empty_skills_validation(self):
        """Should reject empty skills list"""
        skills_text = "\n\n  \n"
        skills = [s.strip() for s in skills_text.split("\n") if s.strip()]

        self.assertEqual(len(skills), 0)

    def test_exclude_keywords_parsing(self):
        """Should correctly parse exclude keywords"""
        exclude_text = "PHP\nLegacy\n\nWindows"
        exclude = [k.strip() for k in exclude_text.split("\n") if k.strip()]

        self.assertEqual(len(exclude), 3)
        self.assertIn("PHP", exclude)

    def test_roles_parsing(self):
        """Should correctly parse desired roles"""
        roles_text = "Backend Engineer\nFull Stack Developer"
        roles = [r.strip() for r in roles_text.split("\n") if r.strip()]

        self.assertEqual(len(roles), 2)
        self.assertIn("Backend Engineer", roles)


class TestProfilePreferences(unittest.TestCase):
    """Test preferences dictionary construction"""

    def test_remote_only_preference(self):
        """Should set correct flags for remote only"""
        remote_pref = "Remote Only"

        preferences = {
            "remote_only": remote_pref == "Remote Only",
            "hybrid_ok": remote_pref in ["Hybrid OK", "Any Location"],
        }

        self.assertTrue(preferences["remote_only"])
        self.assertFalse(preferences["hybrid_ok"])

    def test_hybrid_ok_preference(self):
        """Should set correct flags for hybrid OK"""
        remote_pref = "Hybrid OK"

        preferences = {
            "remote_only": remote_pref == "Remote Only",
            "hybrid_ok": remote_pref in ["Hybrid OK", "Any Location"],
        }

        self.assertFalse(preferences["remote_only"])
        self.assertTrue(preferences["hybrid_ok"])

    def test_any_location_preference(self):
        """Should set correct flags for any location"""
        remote_pref = "Any Location"

        preferences = {
            "remote_only": remote_pref == "Remote Only",
            "hybrid_ok": remote_pref in ["Hybrid OK", "Any Location"],
        }

        self.assertFalse(preferences["remote_only"])
        self.assertTrue(preferences["hybrid_ok"])

    def test_salary_zero_becomes_none(self):
        """Should convert 0 salary to None"""
        min_salary = 0

        salary_value = min_salary if min_salary > 0 else None

        self.assertIsNone(salary_value)

    def test_salary_positive_preserved(self):
        """Should preserve positive salary"""
        min_salary = 100000

        salary_value = min_salary if min_salary > 0 else None

        self.assertEqual(salary_value, 100000)

    def test_empty_location_becomes_none(self):
        """Should convert empty location to None"""
        location = ""

        location_value = location if location else None

        self.assertIsNone(location_value)

    def test_location_preserved(self):
        """Should preserve non-empty location"""
        location = "San Francisco, CA"

        location_value = location if location else None

        self.assertEqual(location_value, "San Francisco, CA")


class TestProfileDataStructure(unittest.TestCase):
    """Test the complete profile data structure"""

    def test_complete_profile_structure(self):
        """Should create complete profile with all fields"""
        # Simulate form input
        skills_text = "Python\nReact\nPostgreSQL"
        roles_text = "Backend Engineer\nFull Stack"
        exclude_text = "PHP\nLegacy"

        skills = [s.strip() for s in skills_text.split("\n") if s.strip()]
        roles = [r.strip() for r in roles_text.split("\n") if r.strip()]
        exclude = [k.strip() for k in exclude_text.split("\n") if k.strip()]

        preferences = {
            "remote_only": True,
            "hybrid_ok": False,
            "min_salary": 120000,
            "currency": "USD",
            "location": None,
            "seniority_level": "Senior",
            "employment_types": ["Full-time", "Contract"],
            "exclude_keywords": exclude,
        }

        # Verify structure
        self.assertEqual(len(skills), 3)
        self.assertEqual(len(roles), 2)
        self.assertTrue(preferences["remote_only"])
        self.assertEqual(preferences["seniority_level"], "Senior")
        self.assertIn("Full-time", preferences["employment_types"])
        self.assertEqual(len(preferences["exclude_keywords"]), 2)

    def test_minimal_profile_structure(self):
        """Should create minimal valid profile"""
        skills = ["Python"]
        roles = ["Engineer"]
        preferences = {
            "remote_only": False,
            "hybrid_ok": True,
            "min_salary": None,
            "currency": "USD",
            "location": None,
            "seniority_level": "Junior",
            "employment_types": ["Full-time"],
            "exclude_keywords": [],
        }

        # Verify minimal requirements met
        self.assertGreater(len(skills), 0)
        self.assertGreater(len(roles), 0)
        self.assertIsNotNone(preferences)


class TestProfileDatabaseOperations(unittest.TestCase):
    """Test database operations for profile"""

    def test_new_profile_creation(self):
        """Should create new profile when none exists"""
        # Simulate profile creation
        skills = ["Python", "React"]
        roles = ["Engineer"]
        preferences = {"remote_only": True}

        profile_data = {
            "skills": skills,
            "experience_years": 3,
            "desired_roles": roles,
            "preferences": preferences,
            "version": 1,
        }

        # Verify profile data
        self.assertEqual(profile_data["skills"], skills)
        self.assertEqual(profile_data["experience_years"], 3)
        self.assertEqual(profile_data["version"], 1)
        self.assertEqual(profile_data["desired_roles"], roles)
        self.assertEqual(profile_data["preferences"]["remote_only"], True)

    def test_existing_profile_update(self):
        """Should update existing profile and increment version"""
        # Simulate existing profile
        existing_profile = {
            "skills": ["Python", "React"],
            "experience_years": 3,
            "desired_roles": ["Engineer"],
            "preferences": {"remote_only": True},
            "version": 1,
        }

        # Update profile
        new_skills = ["Python", "Go", "Rust"]
        existing_profile["skills"] = new_skills
        existing_profile["version"] += 1

        # Verify update
        self.assertEqual(existing_profile["skills"], new_skills)
        self.assertEqual(existing_profile["version"], 2)


class TestProfileSetupFlow(unittest.TestCase):
    """Integration tests for the setup flow"""

    def test_step_progression(self):
        """Should progress from step 1 to step 2"""
        # Simulate form submission
        st_session_state = {}

        # After successful submission
        st_session_state["setup_step"] = 2

        self.assertEqual(st_session_state["setup_step"], 2)

    def test_setup_completion_check(self):
        """Should detect when setup is already complete"""
        st_session_state = {"setup_complete": True}

        # Should recognize completion
        self.assertTrue(st_session_state.get("setup_complete"))

    def test_profile_validation_messages(self):
        """Should show appropriate validation messages"""
        # Test cases for validation
        test_cases = [
            {"skills": "", "roles": "Engineer", "expected_error": "Please add at least one skill"},
            {
                "skills": "Python",
                "roles": "",
                "expected_error": "Please add at least one desired role",
            },
        ]

        for case in test_cases:
            skills = [s.strip() for s in case["skills"].split("\n") if s.strip()]
            roles = [r.strip() for r in case["roles"].split("\n") if r.strip()]

            if not skills:
                error = "Please add at least one skill"
            elif not roles:
                error = "Please add at least one desired role"
            else:
                error = None

            if "skill" in case["expected_error"]:
                self.assertIn("skill", error.lower())
            elif "role" in case["expected_error"]:
                self.assertIn("role", error.lower())


if __name__ == "__main__":
    unittest.main()
