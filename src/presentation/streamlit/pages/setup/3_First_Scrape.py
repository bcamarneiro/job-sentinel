"""
First-Time Setup - Step 3: First Scrape
Run initial job scraping with visual progress feedback
"""

import streamlit as st

from src.application.matching.service import MatchingService
from src.application.scraping.orchestrator import ScraperService
from src.infrastructure.database.models import Company, JobPosting
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="First Scrape", page_icon="🔍", layout="wide")

# Check if already completed
session = get_session()
companies = session.query(Company).all()

if not companies:
    st.warning("⚠️ No companies configured. Please go back and add at least one company.")

    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("⬅️ Back to Companies Setup", width="stretch"):
            st.switch_page("pages/setup/2_Companies_Setup.py")
    session.close()
    st.stop()

st.title("🔍 Step 3: First Scrape")
st.markdown("Let's fetch your first batch of jobs from the companies you've added.")

# Progress indicator
st.progress(1.0, text="Step 3 of 3: Initial Scrape")

st.divider()

# Show companies to be scraped
st.subheader("📋 Companies Ready to Scrape")
st.caption(
    f"We'll scrape jobs from {len(companies)} {'company' if len(companies) == 1 else 'companies'}"
)

# Display companies in a nice table
company_data = []
for company in companies:
    company_data.append(
        {
            "Company": company.name,
            "Board Type": company.board_type or "Unknown",
            "Status": "✅ Active" if company.status == "active" else "⏸️ Inactive",
        }
    )

st.dataframe(company_data, width="stretch", hide_index=True)

st.divider()

# Scraping options
st.subheader("⚙️ Scraping Options")

col1, col2 = st.columns(2)

with col1:
    max_pages = st.number_input(
        "Maximum Pages per Company",
        min_value=1,
        max_value=50,
        value=5,
        step=1,
        help="Limit how many pages to scrape from each company (helps with initial setup speed)",
    )

with col2:
    run_matching = st.checkbox(
        "Run Job Matching After Scrape",
        value=True,
        help="Calculate match scores for all scraped jobs based on your profile",
    )

st.divider()

# Start scraping button
col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])

with col_btn2:
    start_scrape = st.button("🚀 Start Scraping", type="primary", width="stretch")

if start_scrape:
    st.divider()

    # Progress tracking
    progress_bar = st.progress(0, text="Initializing...")
    status_text = st.empty()

    # Results summary
    total_jobs = 0
    total_errors = 0
    company_results = []

    scraper_service = ScraperService(session)

    # Scrape each company
    for idx, company in enumerate(companies):
        # Update progress
        progress = (idx) / len(companies)
        progress_bar.progress(progress, text=f"Scraping {company.name}...")
        status_text.info(f"📡 Fetching jobs from {company.name}...")

        try:
            # Progress callback for detailed updates
            def progress_callback(stage: str, message: str, data: dict = None):
                status_text.info(f"📡 {company.name}: {message}")

            # Scrape with auto-configuration
            jobs, auto_configured = scraper_service.auto_configure_and_scrape_company(
                company, progress_callback=progress_callback
            )

            if jobs:
                # Import jobs to database
                from src.application.jobs.service import JobService

                job_service = JobService(session)

                imported = 0
                for job_data in jobs[: max_pages * 20]:  # Rough limit based on max_pages
                    try:
                        job_service.add_or_update_job(
                            company=company,
                            title=job_data.title,
                            location=job_data.location or "Remote",
                            url=job_data.url,
                            description=job_data.description or "",
                            external_id=job_data.external_id,
                            posted_date=job_data.posted_date,
                            employment_type=job_data.employment_type,
                            experience_level=job_data.experience_level,
                        )
                        imported += 1
                    except Exception:
                        pass  # Skip individual job errors

                session.commit()

                company_results.append(
                    {
                        "company": company.name,
                        "jobs": imported,
                        "status": "success",
                        "auto_configured": auto_configured,
                    }
                )
                total_jobs += imported
                status_text.success(f"✅ {company.name}: Found {imported} jobs")
            else:
                company_results.append(
                    {
                        "company": company.name,
                        "jobs": 0,
                        "status": "no_jobs",
                        "auto_configured": auto_configured,
                    }
                )
                status_text.warning(f"⚠️ {company.name}: No jobs found")

        except Exception as e:
            company_results.append(
                {"company": company.name, "jobs": 0, "status": "error", "error": str(e)}
            )
            total_errors += 1
            status_text.error(f"❌ {company.name}: Error - {str(e)[:100]}")

    # Complete progress
    progress_bar.progress(1.0, text="Scraping complete!")
    status_text.empty()

    st.divider()

    # Show results summary
    st.subheader("📊 Scraping Results")

    col_res1, col_res2, col_res3 = st.columns(3)

    with col_res1:
        st.metric("Total Jobs Found", total_jobs)

    with col_res2:
        successful = sum(1 for r in company_results if r["status"] == "success")
        st.metric("Successful Companies", f"{successful}/{len(companies)}")

    with col_res3:
        st.metric("Errors", total_errors)

    # Detailed results
    with st.expander("📋 Detailed Results", expanded=True):
        for result in company_results:
            if result["status"] == "success":
                auto_note = " (auto-configured)" if result.get("auto_configured") else ""
                st.success(f"✅ **{result['company']}**: {result['jobs']} jobs{auto_note}")
            elif result["status"] == "no_jobs":
                st.warning(f"⚠️ **{result['company']}**: No jobs found")
            else:
                st.error(f"❌ **{result['company']}**: {result.get('error', 'Unknown error')}")

    # Run matching if requested
    if run_matching and total_jobs > 0:
        st.divider()
        st.subheader("🎯 Running Job Matching")

        match_progress = st.progress(0, text="Calculating match scores...")
        match_status = st.empty()

        try:
            matching_service = MatchingService(session)

            # Get all unscored jobs
            unscored_jobs = session.query(JobPosting).filter(JobPosting.match_score == None).all()

            matched = 0
            for idx, job in enumerate(unscored_jobs):
                progress = (idx + 1) / len(unscored_jobs)
                match_progress.progress(
                    progress, text=f"Matching job {idx + 1}/{len(unscored_jobs)}..."
                )

                try:
                    matching_service.calculate_match_score(job)
                    matched += 1
                except Exception:
                    pass  # Skip individual matching errors

            session.commit()

            match_progress.progress(1.0, text="Matching complete!")
            match_status.success(f"✅ Calculated match scores for {matched} jobs")

        except Exception as e:
            match_status.error(f"❌ Error during matching: {str(e)}")

    # Complete setup
    st.divider()
    st.success("🎉 **Setup Complete!** You're ready to start using Job Sentinel.")

    st.session_state.setup_complete = True

    # Navigate to dashboard button
    col_dash1, col_dash2, col_dash3 = st.columns([1, 2, 1])

    with col_dash2:
        if st.button("🏠 Go to Dashboard", type="primary", width="stretch"):
            st.switch_page("app.py")

# Bottom navigation (before scraping)
if not start_scrape:
    st.divider()

    col_nav1, col_nav2, col_nav3 = st.columns([1, 1, 1])

    with col_nav1:
        if st.button("⬅️ Back to Companies", width="stretch"):
            st.switch_page("pages/setup/2_Companies_Setup.py")

    with col_nav3:
        if st.button("⏭️ Skip to Dashboard", width="stretch"):
            st.session_state.setup_complete = True
            st.switch_page("app.py")

session.close()
