#!/usr/bin/env python3
"""Test the matching system with the updated SimpleMatcher."""

from src.database.session import get_session
from src.database.models import JobPosting, UserProfile
from src.services.matching import MatchingService

print("Testing SimpleMatcher with UserProfile database object...")
print("=" * 60)

with get_session() as db:
    # Get user profile
    profile = db.query(UserProfile).first()
    if not profile:
        print("❌ No user profile found in database!")
        exit(1)

    print(f"✅ Found user profile (ID: {profile.id})")
    print(f"   Experience: {profile.experience_years} years")
    print(f"   Skills: {profile.skills.get('technical', [])}")
    print(f"   Desired roles: {profile.desired_roles.get('primary', [])}")
    print()

    # Get a few test jobs
    jobs = db.query(JobPosting).filter(JobPosting.status == "active").limit(5).all()
    print(f"✅ Found {len(jobs)} test jobs")
    print()

    # Test matching
    matching_service = MatchingService(db)

    print("Testing matching on sample jobs...")
    print("-" * 60)

    for i, job in enumerate(jobs, 1):
        print(f"\n{i}. {job.title}")
        print(f"   Company: {job.company.name if job.company else 'Unknown'}")
        print(f"   Location: {job.location}")
        print(f"   Remote: {job.remote_policy}")

        try:
            match_score = matching_service.match_job(job, profile)

            if match_score:
                print(f"   ✅ Match Score: {match_score.score}%")
                if match_score.reasons:
                    print(f"   Reasons: {match_score.reasons.get('skills_detail', 'N/A')}")
                if match_score.missing_skills:
                    matched = match_score.missing_skills.get('matched', [])
                    print(f"   Matched skills: {', '.join(matched[:3]) if matched else 'None'}")
            else:
                print(f"   ❌ Score below threshold ({profile.preferences.get('min_match_score', 60)}%)")

        except Exception as e:
            print(f"   ❌ Error: {e}")
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 60)
    print("Test complete!")
