#!/usr/bin/env python3
"""Job Sentinel - Streamlit GUI for managing job scraping and matching."""

import streamlit as st
from src.infrastructure.database.session import get_session
from src.application.company.service import CompanyService
from src.application.job.service import JobService
from src.application.matching.service import MatchingService
from src.config import settings

st.set_page_config(
    page_title="Home",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Main page - Landing/Dashboard
st.title("🏠 Home")
st.markdown("### AI-Powered Job Scraping and Matching Platform")

# Get real stats from database and display at top
with get_session() as db:
    company_service = CompanyService(db)
    job_service = JobService(db)
    matching_service = MatchingService(db)

    company_stats = company_service.get_company_stats()
    job_stats = job_service.get_job_stats()
    match_stats = matching_service.get_match_stats()

# Quick stats in columns
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Companies", company_stats['total_companies'])

with col2:
    st.metric("Total Jobs", job_stats['total_jobs'])

with col3:
    st.metric("Matched Jobs", match_stats['total_matches'])

with col4:
    high_priority = match_stats['high_priority_matches']
    st.metric("High Priority", high_priority, delta=f"≥{settings.high_priority_threshold}")

st.markdown("---")

st.markdown("""
Welcome to **Job Sentinel**! This tool helps you:
- 🎯 **Find Jobs**: Scrape job postings from company career pages using AI
- 🏢 **Manage Companies**: Track and fix company URLs that fail to scrape
- 📊 **Track Progress**: Monitor scraping progress in real-time
- ⭐ **Match Jobs**: See how well jobs match your profile

---

### 📚 Navigation

Use the sidebar to navigate between:
- **📋 Jobs** - Browse and filter scraped jobs
- **🏢 Companies** - Manage company list and URLs
- **⚙️ Scraping** - Run scraping jobs and monitor progress
- **👤 Profile** - Configure your skills and preferences for matching

---

### 🚀 Quick Start

1. Go to **Companies** to add or verify company URLs
2. Visit **Scraping** to start scraping jobs
3. Check **Jobs** to see results and match scores
4. Update your **Profile** to get better job matches

---

### ℹ️ About

**Job Sentinel** uses local LLMs (via Ollama) to intelligently extract job postings from any career page layout, eliminating the need for custom scrapers for each company.

**Parser Model**: {settings.ollama_model_parser}
**Matcher Model**: {settings.ollama_model_coordinator}
""")

st.info("👈 Use the sidebar to navigate to different sections")
