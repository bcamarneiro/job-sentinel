"""
Unit tests for the desktop launcher (run_job_sentinel.py)
"""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Import the launcher module
sys.path.insert(0, str(Path(__file__).parent.parent))
import run_job_sentinel as launcher


class TestLauncherEnvironmentCheck(unittest.TestCase):
    """Test environment checking functionality"""

    @patch("builtins.print")
    @patch("builtins.input")
    def test_missing_streamlit(self, mock_input, mock_print):
        """Should detect missing streamlit dependency"""
        with patch.dict("sys.modules", {"streamlit": None}):
            # Force import to fail
            with patch(
                "builtins.__import__", side_effect=ImportError("No module named 'streamlit'")
            ):
                result = launcher.check_environment()

        self.assertFalse(result)
        # Verify error message was printed
        print_calls = [str(call) for call in mock_print.call_args_list]
        self.assertTrue(any("streamlit" in str(call).lower() for call in print_calls))

    @patch("builtins.print")
    def test_all_dependencies_present(self, mock_print):
        """Should pass when all dependencies are available"""
        with patch("builtins.__import__") as mock_import:
            # Mock successful imports
            mock_import.return_value = MagicMock()
            result = launcher.check_environment()

        self.assertTrue(result)


class TestLauncherDatabaseCheck(unittest.TestCase):
    """Test database checking and creation"""

    @patch("builtins.print")
    @patch("pathlib.Path.exists")
    def test_database_exists(self, mock_exists, mock_print):
        """Should pass when database already exists"""
        mock_exists.return_value = True

        result = launcher.check_database()

        self.assertTrue(result)
        # Should print success message
        print_calls = [str(call) for call in mock_print.call_args_list]
        self.assertTrue(any("database found" in str(call).lower() for call in print_calls))

    @patch("builtins.print")
    @patch("builtins.input")
    @patch("pathlib.Path.exists")
    @patch("pathlib.Path.mkdir")
    @patch("subprocess.run")
    def test_database_creation_success(
        self, mock_run, mock_mkdir, mock_exists, mock_input, mock_print
    ):
        """Should create database successfully if missing"""
        mock_exists.return_value = False
        mock_run.return_value = MagicMock(returncode=0)

        result = launcher.check_database()

        self.assertTrue(result)
        # Verify subprocess was called to create database
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        self.assertIn("init", args)

    @patch("builtins.print")
    @patch("builtins.input")
    @patch("pathlib.Path.exists")
    @patch("pathlib.Path.mkdir")
    @patch("subprocess.run")
    def test_database_creation_failure(
        self, mock_run, mock_mkdir, mock_exists, mock_input, mock_print
    ):
        """Should handle database creation failure gracefully"""
        mock_exists.return_value = False
        mock_run.side_effect = subprocess.CalledProcessError(1, "cmd", stderr="Error")

        result = launcher.check_database()

        self.assertFalse(result)


class TestLauncherIntegration(unittest.TestCase):
    """Integration tests for the launcher"""

    @patch("time.sleep")  # Skip sleep delays
    @patch("webbrowser.open")
    @patch("subprocess.Popen")
    @patch("builtins.print")
    @patch.object(launcher, "check_environment", return_value=True)
    @patch.object(launcher, "check_database", return_value=True)
    def test_successful_launch_flow(
        self, mock_db, mock_env, mock_print, mock_popen, mock_browser, mock_sleep
    ):
        """Should successfully start Streamlit and open browser"""
        # Mock process
        mock_process = MagicMock()
        mock_process.wait.side_effect = KeyboardInterrupt  # Simulate user stopping
        mock_popen.return_value = mock_process

        result = launcher.main()

        # Verify Streamlit was started
        self.assertEqual(mock_popen.call_count, 1)
        args = mock_popen.call_args[0][0]
        self.assertIn("streamlit", args)
        self.assertIn("run", args)
        self.assertIn("app.py", args)

        # Verify browser was opened
        mock_browser.assert_called_once_with("http://localhost:8501")

        # Verify process was terminated on Ctrl+C
        mock_process.terminate.assert_called_once()

        # Should exit cleanly
        self.assertEqual(result, 0)

    @patch("builtins.print")
    @patch("builtins.input")
    @patch.object(launcher, "check_environment", return_value=False)
    def test_fails_on_missing_dependencies(self, mock_env, mock_input, mock_print):
        """Should exit early if dependencies missing"""
        result = launcher.main()

        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
