"""Jobs page - Browse and filter scraped jobs with match scoring."""

import streamlit as st
import pandas as pd
from sqlalchemy.orm import Session
from src.database import get_db
from src.database.models import JobPosting, Company

st.set_page_config(page_title="Jobs", page_icon="📋", layout="wide")

st.title("📋 Job Listings")
st.markdown("Browse, filter, and match scraped jobs against your profile")

# Get database session
db = next(get_db())

# Fetch jobs with company information
jobs = db.query(JobPosting).join(Company).all()

if not jobs:
    st.warning("⚠️ No jobs found in database. Go to **Scraping** page to scrape companies.")
    st.stop()

st.success(f"✓ Found **{len(jobs)}** jobs from **{db.query(Company).filter(Company.id.in_([j.company_id for j in jobs])).distinct().count()}** companies")

# Sidebar filters
st.sidebar.header("🔍 Filters")

# Company filter
companies = sorted(set(job.company.name for job in jobs))
selected_companies = st.sidebar.multiselect(
    "Companies",
    options=companies,
    default=[]
)

# Remote policy filter
remote_options = ["remote", "hybrid", "onsite", "unknown"]
selected_remote = st.sidebar.multiselect(
    "Remote Policy",
    options=remote_options,
    default=[]
)

# Tech stack filter
all_tech = set()
for job in jobs:
    if job.tech_stack:
        all_tech.update(job.tech_stack)
tech_options = sorted(all_tech)
selected_tech = st.sidebar.multiselect(
    "Tech Stack",
    options=tech_options,
    default=[]
)

# Location filter
locations = sorted(set(job.location for job in jobs if job.location))
selected_locations = st.sidebar.multiselect(
    "Location",
    options=locations,
    default=[]
)

# Apply filters
filtered_jobs = jobs

if selected_companies:
    filtered_jobs = [j for j in filtered_jobs if j.company.name in selected_companies]

if selected_remote:
    filtered_jobs = [j for j in filtered_jobs if j.remote_policy in selected_remote]

if selected_tech:
    filtered_jobs = [j for j in filtered_jobs if j.tech_stack and any(tech in j.tech_stack for tech in selected_tech)]

if selected_locations:
    filtered_jobs = [j for j in filtered_jobs if j.location in selected_locations]

st.markdown(f"**Showing {len(filtered_jobs)} jobs** (filtered from {len(jobs)})")

# Convert to DataFrame for display
if filtered_jobs:
    df_data = []
    for job in filtered_jobs:
        # Get latest match score if available
        match_score = 0
        if job.match_scores:
            latest_score = sorted(job.match_scores, key=lambda x: x.created_at, reverse=True)[0]
            match_score = latest_score.score

        # Handle tech_stack which might be a list or dict
        tech_stack_display = "N/A"
        if job.tech_stack:
            if isinstance(job.tech_stack, list):
                tech_stack_display = ", ".join(job.tech_stack[:5])
            elif isinstance(job.tech_stack, dict):
                # If it's a dict, get the values or keys
                tech_list = list(job.tech_stack.keys()) if job.tech_stack else []
                tech_stack_display = ", ".join(tech_list[:5]) if tech_list else "N/A"

        df_data.append({
            "Company": job.company.name,
            "Title": job.title,
            "Location": job.location or "N/A",
            "Remote": job.remote_policy,
            "Tech Stack": tech_stack_display,
            "Score": match_score,
            "Posted": job.first_seen_at.strftime("%Y-%m-%d") if job.first_seen_at else "Unknown",
            "URL": job.url
        })

    df = pd.DataFrame(df_data)

    # Sort by score (highest first)
    df = df.sort_values("Score", ascending=False)

    # Display with color-coded scores
    def color_score(val):
        if val >= 80:
            return 'background-color: #90EE90'  # Light green
        elif val >= 60:
            return 'background-color: #FFD700'  # Gold
        elif val >= 40:
            return 'background-color: #FFA500'  # Orange
        else:
            return 'background-color: #FFB6C1'  # Light red

    # Display table
    st.dataframe(
        df.style.applymap(color_score, subset=['Score']),
        use_container_width=True,
        height=600
    )

    # Job details expander
    st.markdown("---")
    st.subheader("📄 Job Details")

    selected_job_title = st.selectbox(
        "Select a job to view details:",
        options=[f"{j['Company']} - {j['Title']}" for j in df_data],
        index=0
    )

    if selected_job_title:
        # Find the job
        company_name, title = selected_job_title.split(" - ", 1)
        selected_job = next((j for j in filtered_jobs if j.company.name == company_name and j.title == title), None)

        if selected_job:
            col1, col2 = st.columns([2, 1])

            with col1:
                st.markdown(f"### {selected_job.title}")
                st.markdown(f"**Company:** {selected_job.company.name}")
                st.markdown(f"**Location:** {selected_job.location or 'Not specified'}")
                st.markdown(f"**Remote Policy:** {selected_job.remote_policy}")

                if selected_job.description:
                    st.markdown("**Description:**")
                    st.write(selected_job.description)

                if selected_job.tech_stack:
                    st.markdown("**Tech Stack:**")
                    st.write(", ".join(selected_job.tech_stack))

            with col2:
                # Get match score
                job_match_score = 0
                if selected_job.match_scores:
                    latest_score = sorted(selected_job.match_scores, key=lambda x: x.created_at, reverse=True)[0]
                    job_match_score = latest_score.score

                st.metric("Match Score", f"{job_match_score}%")
                st.markdown(f"**Posted:** {selected_job.first_seen_at.strftime('%Y-%m-%d') if selected_job.first_seen_at else 'Unknown'}")
                st.markdown(f"**Scraped:** {selected_job.last_seen_at.strftime('%Y-%m-%d') if selected_job.last_seen_at else 'Unknown'}")
                st.link_button("🔗 View Job", selected_job.url, use_container_width=True)

                if job_match_score >= 70:
                    st.success("✓ Good match!")
                elif job_match_score >= 50:
                    st.warning("~ Average match")
                elif job_match_score > 0:
                    st.error("✗ Low match")

else:
    st.warning("No jobs match your filters. Try adjusting the filters in the sidebar.")

# Export functionality
if filtered_jobs:
    st.markdown("---")
    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("📥 Export to CSV", use_container_width=True):
            csv = df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name="jobs_export.csv",
                mime="text/csv"
            )
