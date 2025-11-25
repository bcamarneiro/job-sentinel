"""Test script to compare Phase 1 vs Phase 2 matching with real job data.

This script:
1. Creates test job postings with realistic data
2. Runs Phase 1 matcher on all jobs
3. Runs Phase 2 matcher on all jobs
4. Compares results and shows differences
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import Company, JobPosting, get_db, init_db
from src.matchers.matcher_service import MatcherService

# Test job postings with various characteristics
TEST_JOBS = [
    {
        "title": "Senior Frontend Engineer",
        "description": """
        We're looking for an experienced frontend developer to join our team.
        You'll work with React, TypeScript, and modern build tools to create
        amazing user experiences. This is a fully remote position.

        Key responsibilities:
        - Build scalable React applications
        - Write clean, maintainable TypeScript code
        - Collaborate with designers and backend engineers
        - Mentor junior developers

        Tech stack: React, TypeScript, Next.js, GraphQL, Webpack
        """,
        "requirements": """
        - 5+ years of frontend development experience
        - Expert in React and TypeScript
        - Experience with GraphQL and REST APIs
        - Strong communication skills
        """,
        "location": "Remote (Europe)",
        "remote_policy": "remote",
        "salary_min": 80000,
        "salary_max": 120000,
        "currency": "EUR",
    },
    {
        "title": "Frontend Developer (React)",
        "description": """
        Join our startup as a frontend developer! We're building the next generation
        of web applications using React and TypeScript.

        You'll work on our main product, implementing new features and improving
        performance. We use modern tools like Vite and testing with Playwright.
        """,
        "requirements": """
        - 3+ years with React
        - TypeScript experience
        - Familiar with modern build tools
        """,
        "location": "Lisbon, Portugal",
        "remote_policy": "hybrid",
        "salary_min": 50000,
        "salary_max": 70000,
        "currency": "EUR",
    },
    {
        "title": "Senior Backend Engineer (Java)",
        "description": """
        We need an experienced backend engineer to work with our Java stack.
        You'll be building microservices using Spring Boot, working with MySQL
        and Kubernetes.

        This role requires strong Java skills and experience with distributed systems.
        Onsite work in our San Francisco office required 5 days/week.
        """,
        "requirements": """
        - 8+ years of Java backend development
        - Spring Boot, Hibernate
        - MySQL, Redis
        - Kubernetes, Docker
        """,
        "location": "San Francisco, CA",
        "remote_policy": "onsite",
        "salary_min": 150000,
        "salary_max": 200000,
        "currency": "USD",
    },
    {
        "title": "Lead Frontend Architect",
        "description": """
        Exceptional opportunity for a frontend technical leader. You'll define
        architecture for our micro-frontend platform using React, TypeScript,
        and Web Components.

        We're looking for someone with deep expertise in frontend architecture,
        performance optimization, and team leadership. Remote-first company with
        competitive compensation.

        Technologies: React, TypeScript, Lit, Web Components, Module Federation
        """,
        "requirements": """
        - 10+ years frontend experience
        - Deep React and TypeScript expertise
        - Micro-frontend architecture experience
        - Strong leadership and mentoring skills
        """,
        "location": "Remote (Worldwide)",
        "remote_policy": "remote",
        "salary_min": 120000,
        "salary_max": 160000,
        "currency": "EUR",
    },
    {
        "title": "Full Stack Developer",
        "description": """
        We're looking for a full stack developer to work on both frontend (React)
        and backend (Node.js). You'll build features end-to-end.

        About 60% frontend, 40% backend work.
        """,
        "requirements": """
        - 4+ years full stack experience
        - React and Node.js
        - PostgreSQL
        - REST APIs
        """,
        "location": "Berlin, Germany",
        "remote_policy": "hybrid",
        "salary_min": 60000,
        "salary_max": 80000,
        "currency": "EUR",
    },
]


async def create_test_jobs():
    """Create test job postings in database."""
    print("Creating test company and jobs...")

    with next(get_db()) as db:
        # Get or create test company
        company = db.query(Company).filter(Company.domain == "testcompany.com").first()
        if not company:
            company = Company(
                name="Test Company",
                domain="testcompany.com",
            )
            db.add(company)
            db.commit()
            db.refresh(company)
        else:
            print("Using existing test company...")
            # Delete existing test jobs for this company
            existing_jobs = db.query(JobPosting).filter(JobPosting.company_id == company.id).all()
            if existing_jobs:
                print(f"Deleting {len(existing_jobs)} existing test jobs...")
                for job in existing_jobs:
                    db.delete(job)
                db.commit()

        # Create test jobs
        jobs = []
        for i, job_data in enumerate(TEST_JOBS):
            job = JobPosting(
                company_id=company.id,
                url=f"https://testcompany.com/job/{i+1}",
                source="test",
                status="active",
                **job_data,
            )
            db.add(job)
            jobs.append(job)

        db.commit()
        for job in jobs:
            db.refresh(job)
            # Eagerly load company relationship to avoid DetachedInstanceError
            _ = job.company

        print(f"✅ Created {len(jobs)} test jobs")
        return jobs


async def test_phase1(jobs):
    """Test Phase 1 matcher on all jobs."""
    print("\n" + "="*80)
    print("PHASE 1: Keyword-Based Matcher")
    print("="*80)

    # Force Phase 1 by temporarily modifying profile.yaml
    import yaml
    from pathlib import Path

    profile_path = Path("config/profile.yaml")
    with open(profile_path) as f:
        profile = yaml.safe_load(f)

    # Save original setting
    original_setting = profile.get("features", {}).get("use_llm_matching", False)

    # Temporarily disable LLM matching in profile
    if "features" not in profile:
        profile["features"] = {}
    profile["features"]["use_llm_matching"] = False

    with open(profile_path, "w") as f:
        yaml.safe_dump(profile, f)

    # Create Phase 1 service
    service = MatcherService()
    assert service.use_llm_matching is False, "Phase 1 should be disabled"

    results = []
    for job in jobs:
        result = service.match_job(job)
        results.append({
            "job": job,
            "result": result,
        })

        print(f"\n📋 Job: {job.title}")
        print(f"   Score: {result.score:.0f}/100")
        print(f"   Skills: {result.skills_match:.0f} | Role: {result.role_match:.0f} | Location: {result.location_match:.0f}")
        print(f"   Reasoning: {result.reasoning}")
        if result.details.get("matched_skills"):
            print(f"   Matched: {', '.join(result.details['matched_skills'][:5])}")

    # Restore original setting in profile
    profile["features"]["use_llm_matching"] = original_setting
    with open(profile_path, "w") as f:
        yaml.safe_dump(profile, f)

    return results


async def test_phase2(jobs):
    """Test Phase 2 matcher on all jobs."""
    print("\n" + "="*80)
    print("PHASE 2: LLM-Powered Matcher")
    print("="*80)

    # Force Phase 2 by temporarily modifying profile.yaml
    import yaml
    from pathlib import Path

    profile_path = Path("config/profile.yaml")
    with open(profile_path) as f:
        profile = yaml.safe_load(f)

    # Save original setting
    original_setting = profile.get("features", {}).get("use_llm_matching", False)

    # Temporarily enable LLM matching in profile
    if "features" not in profile:
        profile["features"] = {}
    profile["features"]["use_llm_matching"] = True

    with open(profile_path, "w") as f:
        yaml.safe_dump(profile, f)

    service = MatcherService()
    if not service.use_llm_matching:
        print("⚠️  Failed to enable Phase 2. Ollama may not be running.")
        print("   Please start Ollama: ollama serve")
        # Restore original setting
        profile["features"]["use_llm_matching"] = original_setting
        with open(profile_path, "w") as f:
            yaml.safe_dump(profile, f)
        return None

    print(f"✨ Using models: {service.get_matcher_info()['matcher_model']}")

    results = []
    for i, job in enumerate(jobs):
        print(f"\n🤖 Processing job {i+1}/{len(jobs)}: {job.title[:50]}...")
        result = await service.match_job_async(job)
        results.append({
            "job": job,
            "result": result,
        })

        print(f"   Score: {result.score:.0f}/100")
        print(f"   Skills: {result.skills_match:.0f} | Role: {result.role_match:.0f} | Location: {result.location_match:.0f}")
        print(f"   Reasoning: {result.reasoning[:100]}...")
        if result.details.get("matched_skills"):
            print(f"   Matched: {', '.join(result.details['matched_skills'][:5])}")
        if result.details.get("recommendation"):
            print(f"   Recommendation: {result.details['recommendation']}")

    # Restore original setting in profile
    profile["features"]["use_llm_matching"] = original_setting
    with open(profile_path, "w") as f:
        yaml.safe_dump(profile, f)

    return results


def compare_results(phase1_results, phase2_results):
    """Compare Phase 1 and Phase 2 results."""
    print("\n" + "="*80)
    print("COMPARISON SUMMARY")
    print("="*80)

    if not phase2_results:
        print("⚠️  Phase 2 results not available")
        return

    print(f"\n{'Job Title':<40} | {'Phase 1':<10} | {'Phase 2':<10} | {'Diff':<8}")
    print("-" * 80)

    total_diff = 0
    for p1, p2 in zip(phase1_results, phase2_results):
        job = p1["job"]
        score1 = p1["result"].score
        score2 = p2["result"].score
        diff = score2 - score1
        total_diff += abs(diff)

        diff_str = f"{diff:+.0f}"
        print(f"{job.title[:40]:<40} | {score1:>8.0f} | {score2:>8.0f} | {diff_str:>6}")

    avg_diff = total_diff / len(phase1_results)

    print("-" * 80)
    print(f"\nAverage absolute difference: {avg_diff:.1f} points")

    # Find biggest differences
    print("\n📊 Biggest Differences:")
    sorted_results = sorted(
        zip(phase1_results, phase2_results),
        key=lambda x: abs(x[1]["result"].score - x[0]["result"].score),
        reverse=True,
    )

    for i, (p1, p2) in enumerate(sorted_results[:3], 1):
        job = p1["job"]
        score1 = p1["result"].score
        score2 = p2["result"].score
        diff = score2 - score1

        print(f"\n{i}. {job.title}")
        print(f"   Phase 1: {score1:.0f}/100 - {p1['result'].reasoning[:60]}...")
        print(f"   Phase 2: {score2:.0f}/100 - {p2['result'].reasoning[:60]}...")
        print(f"   Difference: {diff:+.0f} points")


async def main():
    """Run the comparison test."""
    print("🧪 Phase 1 vs Phase 2 Matcher Comparison Test")
    print("=" * 80)

    # Initialize database
    init_db()

    # Create test jobs
    jobs = await create_test_jobs()

    # Test Phase 1
    phase1_results = await test_phase1(jobs)

    # Test Phase 2
    phase2_results = await test_phase2(jobs)

    # Compare results
    compare_results(phase1_results, phase2_results)

    print("\n✅ Test completed!")


if __name__ == "__main__":
    asyncio.run(main())
