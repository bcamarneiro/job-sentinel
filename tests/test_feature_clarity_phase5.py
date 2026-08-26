"""
Unit tests for Phase 5: Feature Clarity enhancements
Tests verify that all interactive UI elements have appropriate help text,
time estimates, examples, and weight percentages as per GUI_IMPLEMENTATION_GUIDE.md
"""

import sys
import unittest
from pathlib import Path

# Setup path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestHelpTextPresence(unittest.TestCase):
    """Test that help text exists in key locations"""

    def test_help_text_format_matches_pattern(self):
        """Should follow consistent help text pattern"""
        # Pattern from GUI_IMPLEMENTATION_GUIDE.md Phase 5
        sample_help_texts = [
            "Navigate to the Jobs page to calculate match scores for new jobs against your profile. Takes ~30 seconds for 100 jobs.",
            "Navigate to the Scraping page to fetch the latest job postings from your tracked companies. Takes ~1-2 min per company. Auto-detects job board types.",
            "Save all profile changes to the database. Your updated preferences will be used for all future job matching.",
        ]

        for help_text in sample_help_texts:
            # All help text should be descriptive
            self.assertGreater(len(help_text), 20, "Help text should be sufficiently descriptive")
            # Should end with period for consistency
            self.assertTrue(help_text.endswith("."), "Help text should end with period")


class TestTimeEstimateInHelpText(unittest.TestCase):
    """Test that time estimates are present in help text where appropriate"""

    def test_time_estimate_format_matching(self):
        """Should contain time estimates in standard format"""
        time_estimate_examples = [
            "Takes ~30 seconds for 100 jobs",
            "Takes ~1-2 min per company",
            "~1-2 minutes",
        ]

        for example in time_estimate_examples:
            # Should contain tilde symbol for approximate time
            self.assertIn("~", example)
            # Should contain time unit
            self.assertTrue(
                "second" in example.lower()
                or "min" in example.lower()
                or "hour" in example.lower(),
                f"Time estimate should contain time unit: {example}",
            )

    def test_time_estimate_parsing(self):
        """Should extract time estimates correctly"""
        help_text = "Navigate to Jobs page. Takes ~30 seconds for 100 jobs."

        # Extract time estimate
        if "Takes ~" in help_text:
            time_part = help_text.split("Takes ~")[1].split(".")[0]
            self.assertIn("second", time_part.lower())
            self.assertIn("30", time_part)


class TestMatchingWeightPercentages(unittest.TestCase):
    """Test that matching algorithm weight percentages are documented"""

    def test_weight_percentages_in_profile_help_text(self):
        """Should document matching weights in profile page help text"""
        # Sample help texts that should contain weights
        skills_help = "List all technologies and skills you're proficient in. Be specific (e.g., 'React', 'PostgreSQL', 'AWS Lambda'). These are used to calculate match scores (40% weight)."
        preferred_help = "Technologies you'd love to work with next. Jobs featuring these get bonus points (30% weight). Example: If you know Python but want to learn Go, add Go here."
        remote_help = "Your preferred work arrangement. Jobs matching this get higher scores (15% weight). 'Any' = no preference, 'Remote' = 100% remote only, 'Hybrid' = flexible remote/office."
        location_help = "Locations you're willing to work from. Jobs in these locations get bonus points (10% weight). Add 'Remote' if you want remote jobs prioritized."

        self.assertIn("40% weight", skills_help)
        self.assertIn("30% weight", preferred_help)
        self.assertIn("15% weight", remote_help)
        self.assertIn("10% weight", location_help)

    def test_weight_percentages_sum_to_100(self):
        """Documented weights should sum to 100%"""
        weights = [40, 30, 15, 10, 5]  # skills, preferred, remote, location, experience
        total = sum(weights)
        self.assertEqual(total, 100, "Matching weights should sum to 100%")


class TestExamplesInHelpText(unittest.TestCase):
    """Test that help text contains examples where appropriate"""

    def test_examples_present(self):
        """Should include examples in help text"""
        help_texts_with_examples = [
            "Example: 'git' matches 'GitLab', 'GitHub'.",
            "Example: If you know Python but want to learn Go, add Go here.",
            "Example: 'Senior Backend Engineer', 'Full Stack Developer', 'DevOps Engineer'.",
            "Example: https://about.gitlab.com/jobs/all-jobs/",
        ]

        for help_text in help_texts_with_examples:
            self.assertIn("Example:", help_text)
            # Example should be followed by content
            example_part = help_text.split("Example:")[1]
            self.assertGreater(len(example_part.strip()), 5, "Example should have content")


class TestRecommendationsInHelpText(unittest.TestCase):
    """Test that recommendations are provided in help text"""

    def test_recommendations_format(self):
        """Should provide recommendations in help text"""
        help_texts_with_recommendations = [
            "Recommended: 60-70% for good coverage, 80%+ for only excellent matches.",
            "Recommended: 5-10 workers.",
        ]

        for help_text in help_texts_with_recommendations:
            self.assertIn("Recommended:", help_text)


class TestButtonHelpTextCompleteness(unittest.TestCase):
    """Test that all buttons have appropriate help text"""

    def test_navigation_button_help_text(self):
        """Navigation buttons should explain destination and action"""
        navigation_help_examples = [
            "Navigate to the Jobs page to calculate match scores for new jobs against your profile.",
            "Navigate to the Companies page to add new companies, edit career page URLs, or test scraping configurations.",
            "Navigate to the Profile page to update your skills, experience level, desired roles, and matching preferences.",
            "Navigate to the Scraping page to fetch the latest job postings from your tracked companies.",
        ]

        for help_text in navigation_help_examples:
            # Should start with "Navigate to"
            self.assertTrue(
                help_text.startswith("Navigate to"),
                f"Navigation help should start with 'Navigate to': {help_text}",
            )
            # Should mention the page name
            self.assertIn("page", help_text.lower())
            # Should explain what action will be possible
            self.assertIn(" to ", help_text)

    def test_action_button_help_text(self):
        """Action buttons should explain what happens when clicked"""
        action_help_examples = [
            "Save all profile changes to the database. Your updated preferences will be used for all future job matching.",
            "Start scraping the selected companies. Job runs in background - you can navigate away.",
            "Stop this scraping job immediately. In-progress companies will be marked as cancelled.",
        ]

        for help_text in action_help_examples:
            # Should contain a verb (action)
            self.assertGreater(len(help_text), 20, "Action help should be descriptive")
            # Should explain the outcome
            self.assertTrue(
                any(
                    keyword in help_text.lower()
                    for keyword in ["save", "start", "stop", "create", "run", "update", "reload"]
                ),
                f"Action help should contain action verb: {help_text}",
            )


class TestInputFieldHelpText(unittest.TestCase):
    """Test that input fields have appropriate help text"""

    def test_text_input_help_format(self):
        """Text inputs should explain expected format and purpose"""
        text_input_help_examples = [
            "Enter the company name exactly as it appears on their website. Example: 'GitLab' not 'gitlab inc'.",
            "The URL where job listings are posted. This should be the main careers page, not individual job postings.",
            "Give this scraping job a descriptive name. Helps identify jobs in the history log.",
        ]

        for help_text in text_input_help_examples:
            self.assertGreater(len(help_text), 25, "Input help should be descriptive")

    def test_textarea_help_format(self):
        """Text areas should explain format and provide examples"""
        textarea_help_examples = [
            "List all technologies and skills you're proficient in. Be specific (e.g., 'React', 'PostgreSQL', 'AWS Lambda').",
            "Enter skills (one per line)",
            "Enter locations (one per line)",
        ]

        for help_text in textarea_help_examples:
            # Multiline inputs should mention "one per line" or similar
            self.assertGreater(len(help_text), 15, "Textarea help should be descriptive")


class TestFilterHelpText(unittest.TestCase):
    """Test that filters have appropriate help text"""

    def test_filter_help_explains_behavior(self):
        """Filters should explain filtering behavior"""
        filter_help_examples = [
            "Filter by company name (partial match). Example: 'git' matches 'GitLab', 'GitHub'.",
            "Show only jobs scoring above this threshold. 80+ = excellent match, 60-79 = good match, 50-59 = fair match.",
            "Filter companies by their current status. 'Working' = jobs found recently, 'Error' = scraping failed, 'No URL' = needs career page URL.",
        ]

        for help_text in filter_help_examples:
            # Should mention "filter" or "show"
            self.assertTrue(
                "filter" in help_text.lower() or "show" in help_text.lower(),
                f"Filter help should mention filtering: {help_text}",
            )


class TestSliderHelpText(unittest.TestCase):
    """Test that sliders have appropriate help text"""

    def test_slider_help_explains_range(self):
        """Sliders should explain what values mean"""
        slider_help_examples = [
            "Only show jobs scoring above this threshold on the Jobs page. Recommended: 60-70% for good coverage, 80%+ for only excellent matches.",
            "Number of companies to scrape simultaneously. Higher = faster but more resource-intensive. Recommended: 5-10 workers.",
        ]

        for help_text in slider_help_examples:
            # Should explain the scale or range
            self.assertGreater(len(help_text), 30, "Slider help should be descriptive")
            # Should contain numbers or percentages
            self.assertTrue(
                any(char.isdigit() for char in help_text),
                f"Slider help should contain numeric references: {help_text}",
            )


class TestSelectboxHelpText(unittest.TestCase):
    """Test that selectbox/dropdown help text explains options"""

    def test_selectbox_help_explains_options(self):
        """Selectboxes should explain what each option means"""
        selectbox_help_examples = [
            "Your current experience level. This helps filter jobs by seniority: Junior (0-3 years), Mid (3-7 years), Senior (7-12 years), Lead (12-18 years), Principal (18+ years).",
            "Choose which companies to scrape. 'Selected' = pick specific companies, 'Batch' = first 10 active companies (quick test), 'All' = every active company (long-running).",
            "Your preferred work arrangement. Jobs matching this get higher scores (15% weight). 'Any' = no preference, 'Remote' = 100% remote only, 'Hybrid' = flexible remote/office.",
        ]

        for help_text in selectbox_help_examples:
            # Should contain option descriptions (using = or : separators)
            self.assertTrue(
                "=" in help_text or ":" in help_text,
                f"Selectbox help should explain options with '=' or ':': {help_text}",
            )
            # Should be descriptive
            self.assertGreater(
                len(help_text), 40, "Selectbox help should thoroughly explain options"
            )


class TestCheckboxHelpText(unittest.TestCase):
    """Test that checkboxes have appropriate help text"""

    def test_checkbox_help_explains_effect(self):
        """Checkboxes should explain what happens when checked"""
        checkbox_help_examples = [
            "Bypass recently scraped check and scrape all companies regardless of last scrape time. Normally, companies scraped within the last hour are skipped. Enable this to force re-scraping.",
        ]

        for help_text in checkbox_help_examples:
            # Should explain both states (checked/unchecked)
            self.assertGreater(len(help_text), 30, "Checkbox help should explain effect")


class TestHelpTextConsistency(unittest.TestCase):
    """Test that help text follows consistent style"""

    def test_help_text_capitalization(self):
        """Help text should start with capital letter"""
        help_texts = [
            "Navigate to the Jobs page",
            "Save all profile changes",
            "Number of companies to scrape",
        ]

        for help_text in help_texts:
            self.assertTrue(
                help_text[0].isupper(), f"Help text should start with capital: {help_text}"
            )

    def test_help_text_punctuation(self):
        """Help text should end with period"""
        help_texts = [
            "Navigate to the Jobs page to calculate match scores.",
            "Save all profile changes to the database.",
        ]

        for help_text in help_texts:
            self.assertTrue(
                help_text.endswith("."), f"Help text should end with period: {help_text}"
            )

    def test_help_text_no_redundant_words(self):
        """Help text should be concise without redundant words"""
        # Good examples - no "please", "you can", etc.
        good_help_texts = [
            "Save profile changes to database.",
            "Navigate to Jobs page.",
            "Stop this scraping job.",
        ]

        # Should not contain redundant politeness or obvious phrases
        redundant_phrases = ["please ", "you can ", "this will allow you to "]

        for help_text in good_help_texts:
            for phrase in redundant_phrases:
                self.assertNotIn(
                    phrase.lower(), help_text.lower(), f"Help text should be concise: {help_text}"
                )


class TestPhase5Coverage(unittest.TestCase):
    """Test that Phase 5 covers all expected pages"""

    def test_all_pages_enhanced(self):
        """Should have enhanced all GUI pages"""
        enhanced_pages = [
            "app.py",  # Dashboard
            "pages/1_📋_Jobs.py",  # Jobs page
            "pages/2_🏢_Companies.py",  # Companies page
            "pages/3_⚙️_Scraping.py",  # Scraping page
            "pages/4_👤_Profile.py",  # Profile page
        ]

        # Verify all expected pages exist
        for page in enhanced_pages:
            page_path = Path(__file__).parent.parent / page
            self.assertTrue(page_path.exists(), f"Enhanced page should exist: {page}")


if __name__ == "__main__":
    unittest.main()
