"""Scraping page - Run scraping jobs and monitor progress."""

import streamlit as st
import subprocess
import time
from pathlib import Path
from datetime import datetime
from src.database import get_db
from src.database.models import Company, JobPosting

st.set_page_config(page_title="Scraping", page_icon="⚙️", layout="wide")

st.title("⚙️ Job Scraping")
st.markdown("Run LLM-powered scraping across all companies and monitor progress")

# Initialize session state for scraping
if 'scraping_active' not in st.session_state:
    st.session_state.scraping_active = False
if 'scraping_log' not in st.session_state:
    st.session_state.scraping_log = []

# Get database session
db = next(get_db())

# Company stats
total_companies = db.query(Company).count()
companies_with_urls = db.query(Company).filter(Company.website.isnot(None)).count()
total_jobs = db.query(JobPosting).count()

# Display stats
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total Companies", total_companies)

with col2:
    st.metric("With URLs", companies_with_urls)

with col3:
    st.metric("Total Jobs", total_jobs)

with col4:
    success_rate = (total_jobs / companies_with_urls * 100) if companies_with_urls > 0 else 0
    st.metric("Success Rate", f"{success_rate:.1f}%")

st.markdown("---")

# Scraping configuration
st.subheader("🎯 Scraping Configuration")

col1, col2 = st.columns(2)

with col1:
    scrape_mode = st.radio(
        "Scraping Mode",
        options=["All Companies", "Selected Companies", "Failed Only", "Single Company"],
        index=0
    )

with col2:
    model = st.selectbox(
        "LLM Model",
        options=["llama3.2:3b (Fast)", "qwen2.5-coder:14b (Accurate)", "llama3:latest"],
        index=0
    )

# Additional options based on mode
if scrape_mode == "Selected Companies":
    companies = db.query(Company).filter(Company.website.isnot(None)).order_by(Company.name).all()
    selected_companies = st.multiselect(
        "Select companies to scrape:",
        options=[c.name for c in companies],
        default=[]
    )
elif scrape_mode == "Single Company":
    companies = db.query(Company).filter(Company.website.isnot(None)).order_by(Company.name).all()
    single_company = st.selectbox(
        "Select company to scrape:",
        options=[c.name for c in companies]
    )
elif scrape_mode == "Failed Only":
    st.info("This will only scrape companies that failed in the previous run or have no jobs.")

# Advanced options
with st.expander("⚙️ Advanced Options"):
    max_concurrent = st.slider("Max concurrent scrapers", 1, 5, 1)
    retry_failed = st.checkbox("Retry failed companies", value=False)
    save_logs = st.checkbox("Save detailed logs", value=True)

st.markdown("---")

# Scraping controls
st.subheader("🚀 Scraping Controls")

col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    if not st.session_state.scraping_active:
        if st.button("▶️ Start Scraping", use_container_width=True, type="primary"):
            st.session_state.scraping_active = True
            st.session_state.scraping_log = ["🚀 Starting scraping job..."]
            st.rerun()
    else:
        if st.button("⏸️ Stop Scraping", use_container_width=True):
            st.session_state.scraping_active = False
            st.session_state.scraping_log.append("⏸️ Scraping stopped by user")
            st.rerun()

with col2:
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()

with col3:
    if st.button("🗑️ Clear Logs", use_container_width=True):
        st.session_state.scraping_log = []
        st.rerun()

# Progress tracking
if st.session_state.scraping_active:
    st.markdown("---")
    st.subheader("📊 Scraping Progress")

    # Progress bar
    progress_bar = st.progress(0)
    status_text = st.empty()

    # Stats
    col1, col2, col3, col4 = st.columns(4)
    processed_metric = col1.empty()
    success_metric = col2.empty()
    failed_metric = col3.empty()
    jobs_metric = col4.empty()

    # Log viewer
    log_container = st.container()

    # Simulate scraping (in real implementation, this would monitor the background process)
    # For now, let's create a placeholder that checks the log file
    log_file = Path("llm_scraping_output.txt")

    if log_file.exists():
        with st.expander("📄 Live Scraping Log", expanded=True):
            log_area = st.empty()

            # Read and display log
            try:
                with open(log_file, 'r') as f:
                    log_content = f.read()
                    # Get last 50 lines
                    lines = log_content.split('\n')
                    recent_lines = lines[-50:] if len(lines) > 50 else lines
                    log_area.text('\n'.join(recent_lines))
            except Exception as e:
                st.error(f"Error reading log: {e}")

            # Auto-refresh every 5 seconds
            time.sleep(5)
            st.rerun()
    else:
        st.info("Waiting for scraping to start...")

        # Start the actual scraping process
        if scrape_mode == "All Companies":
            st.info("Starting batch scraping...")
            # In a real implementation, you would start the background process here
            # For example: subprocess.Popen(['python', 'scrape_all_companies_llm.py'])

else:
    # Show last scraping results if available
    st.markdown("---")
    st.subheader("📈 Last Scraping Results")

    log_dir = Path("data/logs")
    if log_dir.exists():
        log_files = sorted(log_dir.glob("llm_scraping_*.log"), reverse=True)

        if log_files:
            latest_log = log_files[0]
            log_time = datetime.fromtimestamp(latest_log.stat().st_mtime)

            st.info(f"📅 Last scraping run: {log_time.strftime('%Y-%m-%d %H:%M:%S')}")

            # Parse final report from log
            try:
                with open(latest_log, 'r') as f:
                    content = f.read()

                    # Extract key metrics (this is a simplified parser)
                    if "FINAL REPORT" in content:
                        report_section = content.split("FINAL REPORT")[1]

                        col1, col2, col3, col4 = st.columns(4)

                        # Parse metrics (simplified)
                        lines = report_section.split('\n')
                        for line in lines:
                            if "Successful:" in line:
                                parts = line.split("Successful:")[1].strip()
                                success_count = parts.split()[0]
                                col1.metric("Successful", success_count)
                            elif "Failed:" in line:
                                parts = line.split("Failed:")[1].strip()
                                failed_count = parts.split()[0]
                                col2.metric("Failed", failed_count)
                            elif "Total jobs found:" in line:
                                parts = line.split("Total jobs found:")[1].strip()
                                jobs_found = parts.split()[0]
                                col3.metric("Jobs Found", jobs_found)
                            elif "Total time:" in line:
                                parts = line.split("Total time:")[1].strip()
                                total_time = parts.split()[0]
                                col4.metric("Duration", f"{total_time} min")

                        # Show log excerpt
                        with st.expander("📄 View Full Log"):
                            st.text(content[-3000:])  # Last 3000 chars

            except Exception as e:
                st.error(f"Error parsing log: {e}")
        else:
            st.warning("⚠️ No previous scraping logs found")
    else:
        st.warning("⚠️ Logs directory not found")

# Quick actions
st.markdown("---")
st.subheader("⚡ Quick Actions")

col1, col2, col3 = st.columns(3)

with col1:
    if st.button("🧪 Test Single Company", use_container_width=True):
        st.info("Go to Companies page to test scraping for individual companies")

with col2:
    if st.button("📊 View Statistics", use_container_width=True):
        # Show detailed stats
        with st.expander("Detailed Statistics", expanded=True):
            st.write("**Company Stats:**")
            st.write(f"- Total companies: {total_companies}")
            st.write(f"- Companies with URLs: {companies_with_urls}")
            st.write(f"- Companies without URLs: {total_companies - companies_with_urls}")

            st.write("\n**Job Stats:**")
            st.write(f"- Total jobs scraped: {total_jobs}")
            st.write(f"- Average jobs per company: {total_jobs / companies_with_urls:.1f}" if companies_with_urls > 0 else "N/A")

            # Top companies by job count
            top_companies = db.query(
                Company.name,
                db.func.count(JobPosting.id).label('job_count')
            ).join(JobPosting).group_by(Company.id).order_by(db.text('job_count DESC')).limit(10).all()

            if top_companies:
                st.write("\n**Top 10 Companies by Jobs:**")
                for i, (name, count) in enumerate(top_companies, 1):
                    st.write(f"{i}. {name}: {count} jobs")

with col3:
    if st.button("🗄️ View Logs Directory", use_container_width=True):
        log_dir = Path("data/logs")
        if log_dir.exists():
            st.write("**Available Log Files:**")
            log_files = sorted(log_dir.glob("*.log"), reverse=True)[:10]
            for log_file in log_files:
                st.write(f"- {log_file.name}")
        else:
            st.warning("Logs directory not found")
