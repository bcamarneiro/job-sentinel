"""
First-Time Setup - Step 2: Companies to Track
Add companies through GUI instead of manual configuration
"""

import time

import streamlit as st

from src.application.scraping.board_detection import BoardDetectionService
from src.infrastructure.database.models import Company
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="Companies Setup", page_icon="🏢", layout="wide")

st.title("🏢 Step 2: Companies to Track")
st.markdown("Add companies you want to monitor for job openings.")

# Progress indicator
st.progress(0.66, text="Step 2 of 3: Add Companies")

st.divider()

session = get_session()

# Show existing companies if any
existing = session.query(Company).all()
if existing:
    st.success(f"✅ You have {len(existing)} companies configured")

    with st.expander("📋 View Companies", expanded=False):
        for company in existing:
            col1, col2, col3 = st.columns([3, 2, 1])
            with col1:
                st.markdown(f"**{company.name}**")
            with col2:
                board_type = company.board_type or "Unknown"
                st.caption(f"Type: {board_type}")
            with col3:
                if company.status == "active":
                    st.caption("✅ Active")
                else:
                    st.caption("⚠️ Inactive")

st.divider()

# Add new companies section
st.subheader("➕ Add Companies")

st.markdown(
    """
**How to find the career page URL:**
1. Go to the company's website
2. Look for "Careers", "Jobs", or "We're Hiring" page
3. Copy the full URL from your browser

**Examples of valid URLs:**
- `https://boards.greenhouse.io/gitlab`
- `https://jobs.lever.co/stripe`
- `https://apply.workable.com/company-name`
- `https://company.com/careers`
"""
)

with st.form("add_companies_form", clear_on_submit=True):
    col1, col2 = st.columns([2, 1])

    with col1:
        company_name = st.text_input(
            "Company Name",
            placeholder="GitLab",
            help="The company's display name (e.g., 'GitLab', 'Stripe', 'Shopify')",
        )

    with col2:
        active = st.checkbox(
            "Active", value=True, help="Whether to include this company in scraping runs"
        )

    company_url = st.text_input(
        "Career Page URL",
        placeholder="https://boards.greenhouse.io/gitlab",
        help="The full URL to the company's career/jobs page",
    )

    st.caption(
        "💡 **Tip:** We'll automatically detect the job board type (Greenhouse, Lever, etc.)"
    )

    st.divider()

    col_btn1, col_btn2 = st.columns([1, 1])

    with col_btn1:
        add_more = st.form_submit_button("➕ Add Another Company", width="stretch")

    with col_btn2:
        finish = st.form_submit_button("➡️ Next: First Scrape", type="primary", width="stretch")

    if add_more or finish:
        # Validate inputs
        if not company_name or not company_url:
            st.error("⚠️ Please fill in both company name and URL")
            st.stop()

        # Validate URL format
        if not company_url.startswith(("http://", "https://")):
            st.error("⚠️ URL must start with http:// or https://")
            st.stop()

        # Detect board type
        with st.spinner(f"🔍 Detecting job board type for {company_name}..."):
            try:
                detection_service = BoardDetectionService(session)
                board_type, board_identifier = detection_service.detect_from_url(company_url)

                if not board_type:
                    st.warning(f"⚠️ Could not auto-detect board type for {company_url}")
                    st.info(
                        "💡 The URL will be saved, but you may need to update it later if scraping fails"
                    )
                    board_type = "unknown"
                    board_identifier = company_url

            except Exception as e:
                st.warning(f"⚠️ Error detecting board type: {str(e)}")
                board_type = "unknown"
                board_identifier = company_url

        # Check for duplicate
        existing_company = (
            session.query(Company)
            .filter((Company.name == company_name) | (Company.board_identifier == board_identifier))
            .first()
        )

        if existing_company:
            st.warning(f"⚠️ Company '{company_name}' already exists!")
            st.stop()

        # Save company
        try:
            company = Company(
                name=company_name,
                board_type=board_type,
                board_identifier=board_identifier,
                website=company_url,
                status="active" if active else "inactive",
            )
            session.add(company)
            session.commit()

            if board_type and board_type != "unknown":
                st.success(f"✅ Added **{company_name}** ({board_type})")
            else:
                st.success(f"✅ Added **{company_name}** (will attempt scraping)")

            time.sleep(0.5)

            if finish:
                st.switch_page("pages/setup/3_First_Scrape.py")
            else:
                st.rerun()

        except Exception as e:
            st.error(f"❌ Error saving company: {str(e)}")
            session.rollback()

# Navigation buttons
st.divider()

col_nav1, col_nav2, col_nav3 = st.columns([1, 1, 1])

with col_nav1:
    if st.button("⬅️ Back to Profile", width="stretch"):
        st.switch_page("pages/setup/1_Profile_Setup.py")

with col_nav2:
    if existing:
        if st.button("⏭️ Skip to Next Step", width="stretch"):
            st.switch_page("pages/setup/3_First_Scrape.py")

with col_nav3:
    if st.button("❌ Cancel Setup", width="stretch"):
        st.session_state.setup_complete = True
        st.switch_page("app.py")

# Help section
st.divider()

with st.expander("❓ Help: Finding Career Pages"):
    st.markdown(
        """
    ### Common Career Page Patterns

    **Greenhouse:**
    - `https://boards.greenhouse.io/[company-name]`
    - Example: `https://boards.greenhouse.io/gitlab`

    **Lever:**
    - `https://jobs.lever.co/[company-name]`
    - Example: `https://jobs.lever.co/stripe`

    **Workable:**
    - `https://apply.workable.com/[company-name]`
    - Example: `https://apply.workable.com/acme`

    **BambooHR:**
    - `https://[company-name].bamboohr.com/careers`
    - Example: `https://company.bamboohr.com/careers`

    **Ashby:**
    - `https://jobs.ashbyhq.com/[company-name]`
    - Example: `https://jobs.ashbyhq.com/company`

    **Custom/Other:**
    - Any URL that lists job openings
    - We'll attempt to detect the format automatically

    ### What if detection fails?

    Don't worry! You can still add the company. Our scraper will:
    1. Try common patterns first
    2. Use AI-powered generic scraping as fallback
    3. You can fix the URL later in Settings if needed
    """
    )

session.close()
