#!/usr/bin/env python3
"""
Job Sentinel Desktop Launcher
Double-click this file to start the application
"""
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def check_environment():
    """Verify Python environment and dependencies"""
    print("🔍 Checking environment...")

    missing_deps = []

    try:
        import streamlit
    except ImportError:
        missing_deps.append("streamlit")

    try:
        import sqlalchemy
    except ImportError:
        missing_deps.append("sqlalchemy")

    try:
        import typer
    except ImportError:
        missing_deps.append("typer")

    if missing_deps:
        print(f"\n❌ Missing dependencies: {', '.join(missing_deps)}")
        print("\n📦 Please run: pip install -r requirements.txt")
        print("   Or if using venv: source venv/bin/activate && pip install -r requirements.txt")
        input("\nPress Enter to exit...")
        return False

    print("✅ All dependencies found")
    return True


def check_database():
    """Verify database exists, create if needed"""
    db_path = Path("data/jobs.db")

    if not db_path.exists():
        print("\n📊 Database not found. Creating...")

        # Ensure data directory exists
        db_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            result = subprocess.run(
                [sys.executable, "-m", "src.cli", "init"],
                capture_output=True,
                text=True,
                check=True,
            )
            print("✅ Database created successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to create database: {e.stderr}")
            input("\nPress Enter to exit...")
            return False

    print("✅ Database found")
    return True


def main():
    """Main launcher function"""
    print("=" * 60)
    print("🔍 JOB SENTINEL - Starting...")
    print("=" * 60)
    print()

    # Check environment
    if not check_environment():
        return 1

    # Check database
    if not check_database():
        return 1

    # Start Streamlit
    print("\n🚀 Launching web interface...")
    print("📍 URL: http://localhost:8501")
    print("\n💡 Tips:")
    print("   - The browser will open automatically")
    print("   - Press Ctrl+C in this window to stop the application")
    print("   - Bookmark the URL for quick access")
    print("\n" + "=" * 60)
    print()

    try:
        # Start Streamlit process
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.headless",
                "true",
                "--server.port",
                "8501",
                "--browser.gatherUsageStats",
                "false",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        # Wait for Streamlit to start
        print("⏳ Starting server...")
        time.sleep(3)

        # Open browser
        print("🌐 Opening browser...")
        webbrowser.open("http://localhost:8501")

        print("\n✅ Job Sentinel is running!")
        print("   (You can close this window after the browser opens)")
        print()

        # Wait for process
        process.wait()

    except KeyboardInterrupt:
        print("\n\n👋 Shutting down Job Sentinel...")
        process.terminate()

        # Give it time to shut down gracefully
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()

        print("✅ Application stopped")
        return 0

    except Exception as e:
        print(f"\n❌ Error: {e}")
        input("\nPress Enter to exit...")
        return 1

    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        input("\nPress Enter to exit...")
        sys.exit(1)
