"""Cache Debug page - View cache status and force scrapes."""

from datetime import UTC, datetime, timedelta

import streamlit as st

from src.infrastructure.database.models import Company, JobPosting
from src.infrastructure.database.session import get_session
from src.utils.caching import mark_company_scrape_success, should_skip_company_scrape

st.set_page_config(page_title="Cache Debug", page_icon="🔍", layout="wide")

st.title("🔍 Cache Debug & Management")
st.markdown("View cache status, skip logic, and force scrape settings for companies")

# Wrap entire page in database session context
with get_session() as db:
    # Get all active companies
    companies = db.query(Company).filter(Company.status == "active").order_by(Company.name).all()

    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["📊 Cache Status", "🔧 Company Details", "⚙️ Settings"])

    with tab1:
        st.header("Cache Status Overview")

        if not companies:
            st.warning("No active companies found")
        else:
            # Summary metrics
            col1, col2, col3, col4 = st.columns(4)

            never_scraped = sum(1 for c in companies if not c.last_successful_scrape)
            recently_scraped = sum(
                1
                for c in companies
                if c.last_successful_scrape
                and (datetime.now(UTC) - c.last_successful_scrape.replace(tzinfo=UTC)).days < 7
            )
            would_skip = sum(1 for c in companies if should_skip_company_scrape(c)[0])
            very_stable = sum(1 for c in companies if c.consecutive_success_count >= 10)

            with col1:
                st.metric("Total Active Companies", len(companies))

            with col2:
                st.metric("Never Scraped", never_scraped)

            with col3:
                st.metric(
                    "Would Skip Now",
                    would_skip,
                    help="Companies that would be skipped if scraped now (based on cache)",
                )

            with col4:
                st.metric(
                    "Very Stable (≥10)",
                    very_stable,
                    help="Companies with 10+ consecutive successful scrapes (2x frequency)",
                )

            st.markdown("---")

            # Detailed company table
            st.subheader("Company Cache Details")

            # Build table data
            table_data = []
            for company in companies:
                should_skip, skip_reason = should_skip_company_scrape(company)

                # Calculate time since last scrape
                if company.last_successful_scrape:
                    time_since = datetime.now(UTC) - company.last_successful_scrape.replace(
                        tzinfo=UTC
                    )
                    hours_since = time_since.total_seconds() / 3600
                    time_str = f"{hours_since:.1f}h ago"
                else:
                    time_str = "Never"

                # Calculate next scrape time
                if company.last_successful_scrape:
                    base_freq = company.scrape_frequency_days * 24

                    # Apply multiplier based on stability
                    if company.consecutive_success_count >= 10:
                        freq_hours = base_freq * 2
                        stability = "Very Stable (2x)"
                    elif company.consecutive_success_count >= 5:
                        freq_hours = base_freq
                        stability = "Stable (1x)"
                    elif company.consecutive_success_count >= 2:
                        freq_hours = base_freq * 0.75
                        stability = "Recently Stable (0.75x)"
                    else:
                        freq_hours = base_freq * 0.5
                        stability = "Unstable (0.5x)"

                    next_scrape = company.last_successful_scrape.replace(tzinfo=UTC) + timedelta(
                        hours=freq_hours
                    )
                    time_until = next_scrape - datetime.now(UTC)

                    if time_until.total_seconds() > 0:
                        hours_until = time_until.total_seconds() / 3600
                        next_str = f"In {hours_until:.1f}h"
                    else:
                        next_str = "Now (overdue)"
                else:
                    next_str = "Now (never scraped)"
                    stability = "Unknown"

                # Get job count
                job_count = (
                    db.query(JobPosting)
                    .filter(JobPosting.company_id == company.id, JobPosting.status == "active")
                    .count()
                )

                table_data.append(
                    {
                        "Company": company.name,
                        "Last Scrape": time_str,
                        "Next Scrape": next_str,
                        "Success Count": company.consecutive_success_count,
                        "Stability": stability,
                        "Would Skip": "✅ Yes" if should_skip else "❌ No",
                        "Active Jobs": job_count,
                        "Board Type": company.board_type or "N/A",
                    }
                )

            # Display as dataframe with sorting
            st.dataframe(
                table_data,
                width="stretch",
                height=600,
            )

    with tab2:
        st.header("Company Details & Actions")

        if not companies:
            st.warning("No active companies found")
        else:
            # Company selector
            company_names = [c.name for c in companies]
            selected_company_name = st.selectbox("Select a company:", company_names)

            if selected_company_name:
                company = next(c for c in companies if c.name == selected_company_name)

                # Company info
                col1, col2 = st.columns(2)

                with col1:
                    st.subheader("General Info")
                    st.write(f"**Name:** {company.name}")
                    st.write(f"**Website:** {company.website or 'N/A'}")
                    st.write(f"**Board Type:** {company.board_type or 'Not configured'}")
                    st.write(f"**Status:** {company.status}")

                    # Job counts
                    total_jobs = (
                        db.query(JobPosting).filter(JobPosting.company_id == company.id).count()
                    )
                    active_jobs = (
                        db.query(JobPosting)
                        .filter(JobPosting.company_id == company.id, JobPosting.status == "active")
                        .count()
                    )

                    st.write(f"**Total Jobs:** {total_jobs}")
                    st.write(f"**Active Jobs:** {active_jobs}")

                with col2:
                    st.subheader("Cache Status")

                    if company.last_successful_scrape:
                        st.write(
                            f"**Last Successful Scrape:** {company.last_successful_scrape.strftime('%Y-%m-%d %H:%M:%S')}"
                        )
                        time_since = datetime.now(UTC) - company.last_successful_scrape.replace(
                            tzinfo=UTC
                        )
                        st.write(
                            f"**Time Since:** {time_since.days}d {time_since.seconds // 3600}h"
                        )
                    else:
                        st.write("**Last Successful Scrape:** Never")

                    st.write(f"**Consecutive Successes:** {company.consecutive_success_count}")
                    st.write(f"**Consecutive Failures:** {company.scrape_fail_count}")
                    st.write(f"**Base Frequency:** {company.scrape_frequency_days} days")

                    # Calculate effective frequency
                    base_freq = company.scrape_frequency_days
                    if company.consecutive_success_count >= 10:
                        effective_freq = base_freq * 2
                    elif company.consecutive_success_count >= 5:
                        effective_freq = base_freq
                    elif company.consecutive_success_count >= 2:
                        effective_freq = base_freq * 0.75
                    else:
                        effective_freq = base_freq * 0.5

                    st.write(f"**Effective Frequency:** {effective_freq:.1f} days")

                    # Skip check
                    should_skip, skip_reason = should_skip_company_scrape(company)

                    if should_skip:
                        st.warning(f"🔒 **Would Skip:** {skip_reason}")
                    else:
                        st.success(f"✅ **Would Scrape:** {skip_reason}")

                st.markdown("---")

                # Error info
                if company.last_error:
                    st.subheader("Last Error")
                    st.error(f"**Error:** {company.last_error}")
                    if company.last_error_at:
                        st.write(
                            f"**Occurred:** {company.last_error_at.strftime('%Y-%m-%d %H:%M:%S')}"
                        )

                # Actions
                st.markdown("---")
                st.subheader("Actions")

                col1, col2, col3 = st.columns(3)

                with col1:
                    if st.button("✅ Mark as Successful Scrape", key=f"mark_success_{company.id}"):
                        mark_company_scrape_success(company)
                        db.commit()
                        st.success("Marked as successful!")
                        st.rerun()

                with col2:
                    if st.button("🔄 Reset Success Count", key=f"reset_{company.id}"):
                        company.consecutive_success_count = 0
                        db.commit()
                        st.success("Success count reset!")
                        st.rerun()

                with col3:
                    if st.button("🗑️ Clear Last Scrape", key=f"clear_{company.id}"):
                        company.last_successful_scrape = None
                        company.consecutive_success_count = 0
                        db.commit()
                        st.success("Last scrape cleared!")
                        st.rerun()

    with tab3:
        st.header("Global Cache Settings")

        st.info(
            """
        These settings control the caching behavior across all companies.
        Changes here will affect how frequently companies are scraped.
        """
        )

        if not companies:
            st.warning("No active companies found")
        else:
            # Default frequency
            st.subheader("Default Scrape Frequency")
            st.write(
                """
            The base frequency determines how often companies are scraped by default.
            This is automatically adjusted based on stability:
            - **Very Stable (≥10 successes):** 2x base frequency
            - **Stable (5-9 successes):** 1x base frequency
            - **Recently Stable (2-4 successes):** 0.75x base frequency
            - **Unstable (0-1 successes):** 0.5x base frequency
            """
            )

            default_freq = st.number_input(
                "Default frequency (days):",
                min_value=1,
                max_value=30,
                value=7,
                help="Base frequency in days (default: 7)",
            )

            if st.button("Apply to All Companies"):
                for company in companies:
                    company.scrape_frequency_days = default_freq
                db.commit()
                st.success(f"Updated all companies to {default_freq} day frequency!")
                st.rerun()

            st.markdown("---")

            # Bulk actions
            st.subheader("Bulk Cache Actions")

            col1, col2 = st.columns(2)

            with col1:
                if st.button("🗑️ Clear All Last Scrape Times", type="secondary"):
                    for company in companies:
                        company.last_successful_scrape = None
                        company.consecutive_success_count = 0
                    db.commit()
                    st.success("Cleared all last scrape times!")
                    st.rerun()

            with col2:
                if st.button("🔄 Reset All Success Counts", type="secondary"):
                    for company in companies:
                        company.consecutive_success_count = 0
                    db.commit()
                    st.success("Reset all success counts!")
                    st.rerun()

            st.markdown("---")

            # Cache statistics
            st.subheader("Cache Statistics")

            # Calculate average frequency
            avg_freq = sum(c.scrape_frequency_days for c in companies) / len(companies)

            # Calculate average success count
            avg_success = sum(c.consecutive_success_count for c in companies) / len(companies)

            # Calculate cache hit rate (companies that would be skipped)
            total_companies = len(companies)
            would_skip_count = sum(1 for c in companies if should_skip_company_scrape(c)[0])
            cache_hit_rate = (
                (would_skip_count / total_companies * 100) if total_companies > 0 else 0
            )

            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric("Avg Base Frequency", f"{avg_freq:.1f} days")

            with col2:
                st.metric("Avg Success Count", f"{avg_success:.1f}")

            with col3:
                st.metric(
                    "Cache Hit Rate",
                    f"{cache_hit_rate:.1f}%",
                    help="Percentage of companies that would be skipped if scraped now",
                )
