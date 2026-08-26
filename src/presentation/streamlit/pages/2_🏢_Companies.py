"""Companies page - Manage company list and fix failing URLs."""


import pandas as pd
import streamlit as st

from src.infrastructure.database.models import Company, JobPosting
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="Companies", page_icon="🏢", layout="wide")

st.title("🏢 Company Management")
st.markdown("View, edit, and test company career page URLs")

# Fetch companies and calculate stats
# Store company count before session closes
company_count = 0
no_url_count = 0

with get_session() as db:
    companies = db.query(Company).order_by(Company.name).all()

    if not companies:
        st.warning("⚠️ No companies found in database.")
        st.stop()

    company_count = len(companies)

    # Calculate stats for each company
    company_stats = []
    for company in companies:
        job_count = db.query(JobPosting).filter(JobPosting.company_id == company.id).count()
        last_job = (
            db.query(JobPosting)
            .filter(JobPosting.company_id == company.id)
            .order_by(JobPosting.last_seen_at.desc())
            .first()
        )

        # Determine status
        if not company.website:
            status = "⊘ No URL"
            status_color = "gray"
            no_url_count += 1
        elif company.status == "error":
            status = "🔴 Error"
            status_color = "red"
        elif job_count > 0:
            status = "✓ Working"
            status_color = "green"
        elif last_job:
            status = "⚠️ No recent jobs"
            status_color = "orange"
        else:
            status = "❌ Never scraped"
            status_color = "red"

        # Get scraper display
        scraper_display = "Not set"
        if company.board_type:
            scraper_emoji = {
                "greenhouse": "🌱",
                "lever": "⚙️",
                "workable": "💼",
                "bamboohr": "🎋",
            }.get(company.board_type, "🔧")
            scraper_display = f"{scraper_emoji} {company.board_type.title()}"

        company_stats.append(
            {
                "Status": status,
                "Company": company.name,
                "Scraper": scraper_display,
                "Website": company.website or "Not set",
                "Jobs": job_count,
                "Last Scrape": (
                    last_job.last_seen_at.strftime("%Y-%m-%d %H:%M") if last_job else "Never"
                ),
                "ID": company.id,
            }
        )

st.success(f"✓ **{company_count}** companies in database")
df = pd.DataFrame(company_stats)

# Filters in sidebar
st.sidebar.header("🔍 Filters")

status_filter = st.sidebar.multiselect(
    "Status",
    options=["✓ Working", "🔴 Error", "⚠️ No recent jobs", "❌ Never scraped", "⊘ No URL"],
    default=[],
    help="Filter companies by their current status. 'Working' = jobs found recently, 'Error' = scraping failed, 'No URL' = needs career page URL.",
)

max_jobs_value = df["Jobs"].max() if not df.empty and df["Jobs"].max() > 0 else 100
min_jobs = st.sidebar.slider(
    "Minimum Jobs",
    0,
    max_jobs_value,
    0,
    help="Show only companies with at least this many jobs. Useful for focusing on companies with active hiring.",
)

# Apply filters
filtered_df = df.copy()
if status_filter:
    filtered_df = filtered_df[filtered_df["Status"].isin(status_filter)]
if min_jobs > 0:
    filtered_df = filtered_df[filtered_df["Jobs"] >= min_jobs]

st.markdown(f"**Showing {len(filtered_df)} companies** (filtered from {len(df)})")

# Initialize session state for selected company
if "selected_company_id" not in st.session_state:
    st.session_state.selected_company_id = None

# Reset index to ensure clean indexing after filtering
filtered_df_reset = filtered_df.reset_index(drop=True)

# Display company table with selection
# Store the full dataframe for selection mapping, but display without ID/Website columns
display_df = filtered_df_reset.drop(columns=["ID", "Website"])

event = st.dataframe(
    display_df, width="stretch", height=500, on_select="rerun", selection_mode="single-row"
)

# Handle selection
selected_rows = event.selection.rows if hasattr(event, "selection") else []

if len(selected_rows) > 0:
    selected_index = selected_rows[0]
    # Get company ID from the filtered dataframe
    company_id = filtered_df_reset.iloc[selected_index]["ID"]
    st.session_state.selected_company_id = company_id

# Company details and editing
st.markdown("---")
st.subheader("🔧 Company Details & Editing")

# Get selected company from session state
selected_company = None

if st.session_state.selected_company_id:
    # Check if selected company is still in the filtered view
    filtered_ids = filtered_df_reset["ID"].tolist()

    if st.session_state.selected_company_id not in filtered_ids:
        # Company is filtered out - clear selection
        st.info(
            f"ℹ️ Selected company (ID {st.session_state.selected_company_id}) is now filtered out. Clear filters to see it again."
        )
        st.session_state.selected_company_id = None
    else:
        # Reload the company from database with a fresh session and extract all attributes
        with get_session() as reload_db:
            selected_company = (
                reload_db.query(Company)
                .filter(Company.id == st.session_state.selected_company_id)
                .first()
            )

            if selected_company:
                # Extract company attributes while session is still active
                company_id = selected_company.id
                company_name = selected_company.name
                company_website = selected_company.website
                company_status = selected_company.status
                company_last_error = selected_company.last_error
                company_updated_at = selected_company.updated_at
                company_board_type = selected_company.board_type
                company_board_identifier = selected_company.board_identifier
            else:
                company_id = None

# Only show company details if we successfully loaded the data
if st.session_state.selected_company_id and company_id:

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown(f"### {company_name}")

        # Edit form
        with st.form(key=f"edit_company_{company_id}"):
            new_url = st.text_input(
                "Career Page URL",
                value=company_website or "",
                placeholder="https://company.com/careers",
                help="The careers/jobs page URL. Example: https://about.gitlab.com/jobs/all-jobs/ - This is where the scraper will look for job postings.",
            )

            col_a, col_b = st.columns(2)
            with col_a:
                submitted = st.form_submit_button(
                    "💾 Save Changes",
                    width="stretch",
                    help="Save the updated URL. Changes take effect on next scraping run.",
                )
            with col_b:
                test_scrape = st.form_submit_button(
                    "🧪 Test Scrape",
                    width="stretch",
                    help="Test if the URL works by attempting to scrape jobs immediately. Takes ~1-2 minutes.",
                )

            if submitted:
                # Update company with new database session
                with get_session() as update_db:
                    company_to_update = (
                        update_db.query(Company).filter(Company.id == company_id).first()
                    )
                    if company_to_update:
                        company_to_update.website = new_url
                        # Commit handled by context manager
                st.success("✓ Company updated successfully!")
                st.rerun()

            if test_scrape:
                if not new_url:
                    st.error("❌ Please provide a URL to test")
                else:
                    st.info(f"🔄 Testing scrape for {company_name}...")
                    try:
                        from src.infrastructure.scrapers import LLMPlaywrightScraper

                        with st.spinner("Scraping..."):
                            with LLMPlaywrightScraper() as scraper:
                                jobs = scraper.scrape_company(company_name, new_url)

                        if jobs:
                            st.success(f"✓ Found {len(jobs)} jobs!")
                            st.markdown("**Sample jobs:**")
                            for i, job in enumerate(jobs[:3], 1):
                                st.write(f"{i}. {job.title} - {job.location or 'Remote'}")
                        else:
                            st.warning(
                                "⚠️ No jobs found. The URL might be incorrect or the page structure is unusual."
                            )
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")

    with col2:
        # Stats for this company - use new database session
        with get_session() as stats_db:
            job_count = (
                stats_db.query(JobPosting).filter(JobPosting.company_id == company_id).count()
            )
            st.metric("Total Jobs", job_count)

            last_job = (
                stats_db.query(JobPosting)
                .filter(JobPosting.company_id == company_id)
                .order_by(JobPosting.last_seen_at.desc())
                .first()
            )
            if last_job:
                st.metric("Last Scrape", last_job.last_seen_at.strftime("%Y-%m-%d"))
            else:
                st.metric("Last Scrape", "Never")

        # Show scraper info
        if company_board_type:
            scraper_emoji = {
                "greenhouse": "🌱",
                "lever": "⚙️",
                "workable": "💼",
                "bamboohr": "🎋",
            }.get(company_board_type, "🔧")

            st.metric("Scraper", f"{scraper_emoji} {company_board_type.title()}")
            if company_board_identifier:
                st.caption(f"ID: {company_board_identifier}")
        else:
            st.metric("Scraper", "Not configured")

        # Show error message if company has error status
        if company_status == "error" and company_last_error:
            st.markdown("---")
            st.error(f"**Error:** {company_last_error}")
            st.caption(
                f"Last error at: {company_updated_at.strftime('%Y-%m-%d %H:%M') if company_updated_at else 'Unknown'}"
            )

        # Show recent jobs
        if job_count > 0:
            st.markdown("**Recent Jobs:**")
            with get_session() as jobs_db:
                recent_jobs = (
                    jobs_db.query(JobPosting)
                    .filter(JobPosting.company_id == company_id)
                    .order_by(JobPosting.last_seen_at.desc())
                    .limit(5)
                    .all()
                )

                for job in recent_jobs:
                    st.write(f"• {job.title}")
else:
    st.info("👆 Click on a row in the table above to view/edit company details")

# Add new company
st.markdown("---")
st.subheader("➕ Add New Company")

with st.form(key="add_company"):
    col1, col2 = st.columns(2)

    with col1:
        new_company_name = st.text_input(
            "Company Name",
            placeholder="Acme Corp",
            help="Enter the company name exactly as it appears on their website. Example: 'GitLab' not 'gitlab inc'.",
        )
    with col2:
        new_company_url = st.text_input(
            "Career Page URL",
            placeholder="https://acme.com/careers",
            help="The URL where job listings are posted. This should be the main careers page, not individual job postings.",
        )

    new_company_desc = st.text_area(
        "Description (optional)",
        placeholder="Brief description",
        help="Optional notes about this company. Useful for tracking why you're interested or special considerations.",
    )

    add_button = st.form_submit_button(
        "➕ Add Company",
        width="content",
        help="Add this company to your tracking list. You can scrape it later from the Scraping page.",
    )

    if add_button:
        if not new_company_name:
            st.error("❌ Company name is required")
        else:
            # Check if company exists and add with new database session
            with get_session() as add_db:
                existing = add_db.query(Company).filter(Company.name == new_company_name).first()
                if existing:
                    st.error(f"❌ Company '{new_company_name}' already exists")
                else:
                    new_company = Company(
                        name=new_company_name,
                        website=new_company_url or None,
                        description=new_company_desc or None,
                    )
                    add_db.add(new_company)
                    # Commit handled by context manager
            st.success(f"✓ Added '{new_company_name}' successfully!")
            st.rerun()

# Bulk operations
st.markdown("---")
st.subheader("⚙️ Bulk Operations")

col1, col2, col3 = st.columns(3)

with col1:
    if st.button(
        "🔄 Refresh Stats",
        width="stretch",
        help="Reload the page to see the latest company statistics and scraping status.",
    ):
        st.rerun()

with col2:
    if st.button(
        "📊 Export Companies",
        width="stretch",
        help="Download the full company list as a CSV file. Includes all companies, URLs, and statistics.",
    ):
        csv = df.to_csv(index=False)
        st.download_button(
            label="Download CSV", data=csv, file_name="companies_export.csv", mime="text/csv"
        )

with col3:
    # Show companies with no URL (count already calculated earlier)
    if no_url_count > 0:
        st.warning(f"⚠️ {no_url_count} companies have no URL")
