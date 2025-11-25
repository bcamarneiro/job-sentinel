#!/usr/bin/env python3
"""Job Sentinel - Streamlit GUI for managing job scraping and matching."""

import streamlit as st

st.set_page_config(
    page_title="Job Sentinel",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Main page - Landing/Dashboard
st.title("🔍 Job Sentinel")
st.markdown("### AI-Powered Job Scraping and Matching Platform")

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

**Model**: llama3.2:3b (fast and accurate)
""")

# Quick stats in columns
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Companies", "135", delta=None)

with col2:
    st.metric("Total Jobs", "-", delta=None)

with col3:
    st.metric("Last Scrape", "Never", delta=None)

with col4:
    st.metric("Success Rate", "-", delta=None)

st.info("👈 Use the sidebar to navigate to different sections")
