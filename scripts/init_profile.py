#!/usr/bin/env python3
"""Initialize user profile in database from YAML config."""

import sys
from pathlib import Path

import yaml

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import UserProfile
from src.database.session import get_session


def init_profile(profile_path: str = "config/profile.yaml") -> None:
    """Initialize user profile from YAML file.

    Args:
        profile_path: Path to profile YAML file
    """
    # Load profile
    with open(profile_path, "r") as f:
        profile_data = yaml.safe_load(f)

    # Extract data
    skills = profile_data.get("skills", [])
    experience_years = profile_data.get("experience_years", 5)
    desired_roles = profile_data.get("desired_roles", [])
    preferences = profile_data.get("preferences", {})

    # Save to database
    with get_session() as db:
        # Check if profile exists
        existing = db.query(UserProfile).first()

        if existing:
            print(f"Updating existing profile (version {existing.version})...")
            existing.skills = {"skills": skills}
            existing.experience_years = experience_years
            existing.desired_roles = {"roles": desired_roles}
            existing.preferences = preferences
            existing.version += 1
        else:
            print("Creating new profile...")
            profile = UserProfile(
                skills={"skills": skills},
                experience_years=experience_years,
                desired_roles={"roles": desired_roles},
                preferences=preferences,
            )
            db.add(profile)

        print("✓ Profile initialized successfully")


if __name__ == "__main__":
    from src.database import init_db

    init_db()
    init_profile()
