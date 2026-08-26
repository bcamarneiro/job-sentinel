#!/usr/bin/env python3
"""Job Sentinel - Streamlit GUI for managing job scraping and matching."""

from datetime import datetime, timedelta

import streamlit as st

from src.application.company.service import CompanyService
from src.application.job.service import JobService
from src.application.matching.service import MatchingService
from src.config import settings
from src.infrastructure.database.models import Company, JobPosting, MatchScore, UserProfile
from src.infrastructure.database.session import get_session

st.set_page_config(
    page_title="Home", page_icon="🏠", layout="wide", initial_sidebar_state="expanded"
)

# Check if first-time setup is needed
if not st.session_state.get("setup_complete"):
    with get_session() as db:
        profile = db.query(UserProfile).first()
        companies = db.query(Company).all()

        # Redirect to setup wizard if no profile or companies
        if not profile:
            st.info("👋 Welcome to Job Sentinel! Let's get you set up.")
            st.markdown("### First-Time Setup")
            st.markdown("We'll guide you through:")
            st.markdown("1. **Your Profile** - Skills and job preferences")
            st.markdown("2. **Companies** - Which companies to track")
            st.markdown("3. **First Scrape** - Get your first batch of jobs")

            if st.button("🚀 Start Setup", type="primary", width="stretch"):
                st.switch_page("pages/setup/1_Profile_Setup.py")
            st.stop()

        elif len(companies) == 0:
            st.info("✅ Profile complete! Now let's add some companies to track.")

            if st.button("➡️ Add Companies", type="primary", width="stretch"):
                st.switch_page("pages/setup/2_Companies_Setup.py")
            st.stop()

        else:
            # Setup is complete
            st.session_state.setup_complete = True

# Main Dashboard
st.title("🏠 Job Sentinel Dashboard")
st.markdown("AI-powered job tracking and matching")

# Get real stats from database
with get_session() as db:
    company_service = CompanyService(db)
    job_service = JobService(db)
    matching_service = MatchingService(db)

    company_stats = company_service.get_company_stats()
    job_stats = job_service.get_job_stats()
    match_stats = matching_service.get_match_stats()

    # Key metrics at the top
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Companies Tracked",
            company_stats["total_companies"],
            delta=f"{company_stats['companies_with_jobs']} with jobs",
        )

    with col2:
        st.metric(
            "Total Jobs",
            job_stats["total_jobs"],
            delta=(
                f"+{job_stats.get('new_jobs_24h', 0)} today"
                if job_stats.get("new_jobs_24h", 0) > 0
                else None
            ),
        )

    with col3:
        st.metric(
            "Matched Jobs",
            match_stats["total_matches"],
            delta=f"{int(match_stats['total_matches'] / max(job_stats['total_jobs'], 1) * 100)}% match rate",
        )

    with col4:
        high_priority = match_stats["high_priority_matches"]
        st.metric(
            "High Priority",
            high_priority,
            delta=f"≥{settings.high_priority_threshold}% match",
            delta_color="off",
        )

    st.divider()

    # Quick Actions Section
    st.subheader("⚡ Quick Actions")
    st.caption("Common workflows to get you started")

    action_col1, action_col2, action_col3, action_col4 = st.columns(4)

    with action_col1:
        if st.button(
            "🔍 **Scrape Jobs**",
            width="stretch",
            type="primary",
            help="Navigate to the Scraping page to fetch the latest job postings from your tracked companies. Takes ~1-2 min per company. Auto-detects job board types.",
        ):
            st.switch_page("pages/3_⚙️_Scraping.py")
        st.caption("Fetch latest jobs from tracked companies")

    with action_col2:
        if st.button(
            "🎯 **Match Jobs**",
            width="stretch",
            help="Navigate to the Jobs page to calculate match scores for new jobs against your profile. Takes ~30 seconds for 100 jobs.",
        ):
            st.switch_page("pages/1_📋_Jobs.py")
        st.caption("Calculate match scores for new jobs")

    with action_col3:
        if st.button(
            "🏢 **Manage Companies**",
            width="stretch",
            help="Navigate to the Companies page to add new companies, edit career page URLs, or test scraping configurations.",
        ):
            st.switch_page("pages/2_🏢_Companies.py")
        st.caption("Add or update company URLs")

    with action_col4:
        if st.button(
            "👤 **Update Profile**",
            width="stretch",
            help="Navigate to the Profile page to update your skills, experience level, desired roles, and matching preferences.",
        ):
            st.switch_page("pages/4_👤_Profile.py")
        st.caption("Refine your skills & preferences")

    st.divider()

    # Top Matches Section
    st.subheader("⭐ Top Matches")
    st.caption("Your best job opportunities based on profile match")

    # Get top 5 matched jobs
    top_jobs = (
        db.query(JobPosting)
        .join(MatchScore)
        .filter(MatchScore.score != None, JobPosting.status == "active")
        .order_by(MatchScore.score.desc())
        .limit(5)
        .all()
    )

    if top_jobs:
        for job in top_jobs:
            # Create expandable job card
            # Get the latest match score for this job
            latest_match = job.match_scores[0] if job.match_scores else None
            match_score = int(latest_match.score) if latest_match else 0

            # Color-code based on match score
            if match_score >= settings.high_priority_threshold:
                score_color = "🟢"
            elif match_score >= settings.min_match_score:
                score_color = "🟡"
            else:
                score_color = "⚪"

            with st.expander(
                f"{score_color} **{job.title}** at {job.company.name} — {match_score}% match"
            ):
                job_col1, job_col2 = st.columns([3, 1])

                with job_col1:
                    st.markdown(f"**Location:** {job.location or 'Not specified'}")
                    if job.employment_type:
                        st.markdown(f"**Type:** {job.employment_type}")
                    if job.seniority_level:
                        st.markdown(f"**Level:** {job.seniority_level}")
                    if job.first_seen_at:
                        st.markdown(f"**First Seen:** {job.first_seen_at.strftime('%Y-%m-%d')}")

                    # Show first 200 chars of description
                    if job.description:
                        desc_preview = (
                            job.description[:200] + "..."
                            if len(job.description) > 200
                            else job.description
                        )
                        st.markdown(f"*{desc_preview}*")

                with job_col2:
                    st.markdown(f"### {match_score}%")
                    st.markdown("Match Score")
                    if st.button("🔗 View Job", key=f"view_{job.id}", width="stretch"):
                        st.link_button("Open in Browser", job.url, width="stretch")
    else:
        st.info(
            "📭 No matched jobs yet. Run matching on the Jobs page to see your best opportunities!"
        )
        if st.button(
            "Go to Jobs Page",
            width="stretch",
            help="Navigate to the Jobs page where you can run matching on scraped jobs to calculate match scores against your profile.",
        ):
            st.switch_page("pages/1_📋_Jobs.py")

    st.divider()

    # Recent Activity Section
    st.subheader("📊 Recent Activity")

    activity_col1, activity_col2 = st.columns(2)

    with activity_col1:
        st.markdown("#### 🆕 Recently Added Jobs")

        # Get jobs added in last 7 days
        seven_days_ago = datetime.now() - timedelta(days=7)
        recent_jobs = (
            db.query(JobPosting)
            .filter(JobPosting.created_at >= seven_days_ago)
            .order_by(JobPosting.created_at.desc())
            .limit(5)
            .all()
        )

        if recent_jobs:
            for job in recent_jobs:
                days_ago = (datetime.now() - job.created_at).days
                time_str = "today" if days_ago == 0 else f"{days_ago}d ago"
                st.markdown(f"- **{job.title}** at {job.company.name} *({time_str})*")
        else:
            st.caption("No jobs added in the last 7 days")

    with activity_col2:
        st.markdown("#### 🏢 Active Companies")

        # Show active companies
        active_companies = (
            db.query(Company)
            .filter(Company.status == "active")
            .order_by(Company.name)
            .limit(5)
            .all()
        )

        if active_companies:
            for company in active_companies:
                job_count = len(company.job_postings)
                st.markdown(f"- **{company.name}** ({job_count} jobs)")
        else:
            st.caption("No active companies")

        if company_stats["total_companies"] > 5:
            st.caption(f"+ {company_stats['total_companies'] - 5} more companies")

st.divider()

# Help section
with st.expander("ℹ️ **Need Help?**"):
    st.markdown(
        """
    ### Getting Started

    1. **Add Companies** - Go to the Companies page to add career pages to track
    2. **Run Scraping** - Visit the Scraping page to fetch jobs from your companies
    3. **Match Jobs** - Use the Jobs page to calculate how well positions match your profile
    4. **Update Profile** - Keep your skills and preferences up to date for better matching

    ### About Job Sentinel

    Job Sentinel uses local LLMs (via Ollama) to intelligently extract job postings from any career page layout,
    eliminating the need for custom scrapers for each company.

    - **Parser Model:** `{settings.ollama_model_parser}`
    - **Matcher Model:** `{settings.ollama_model_coordinator}`

    ### Need Support?

    - Check the sidebar for quick navigation
    - All data is stored locally in SQLite
    - Your privacy is protected - no data leaves your machine
    """
    )
