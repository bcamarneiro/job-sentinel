"""Jobs page - Browse and filter scraped jobs with match scoring."""

import threading
from queue import Queue

import pandas as pd
import streamlit as st

from src.application.job.service import JobService
from src.application.matching.service import MatchingService
from src.config import settings
from src.infrastructure.database.session import get_session

st.set_page_config(page_title="Jobs", page_icon="📋", layout="wide")

st.title("📋 Job Listings")
st.markdown("Browse, filter, and match scraped jobs against your profile")

# Initialize matching progress state
if "matching_progress" not in st.session_state:
    st.session_state.matching_progress = None
if "matching_thread" not in st.session_state:
    st.session_state.matching_thread = None
if "progress_queue" not in st.session_state:
    st.session_state.progress_queue = None

# Get database session and services
with get_session() as db:
    job_service = JobService(db)
    matching_service = MatchingService(db)

    # Get job stats
    job_stats = job_service.get_job_stats()
    match_stats = matching_service.get_match_stats()

    # Display stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Jobs", job_stats["total_jobs"])
    with col2:
        st.metric("Active Jobs", job_stats["active_jobs"])
    with col3:
        st.metric("Matched Jobs", match_stats["total_matches"])
    with col4:
        st.metric("High Priority", match_stats["high_priority_matches"])

    st.markdown("---")

    # Sidebar filters
    st.sidebar.header("🔍 Filters")

    # Match score filter
    min_score = st.sidebar.slider(
        "Minimum Match Score",
        min_value=0,
        max_value=100,
        value=int(settings.min_match_score),
        step=5,
        help="Show only jobs scoring above this threshold. 80+ = excellent match, 60-79 = good match, 50-59 = fair match.",
    )

    # Company filter
    company_filter = st.sidebar.text_input(
        "Company Name",
        placeholder="Enter company name...",
        help="Filter by company name (partial match). Example: 'git' matches 'GitLab', 'GitHub'.",
    )

    # Limit results
    limit = st.sidebar.number_input(
        "Max Results",
        min_value=10,
        max_value=200,
        value=50,
        step=10,
        help="Maximum number of jobs to display in the table. Increase if you want to see more results at once.",
    )

    # Action buttons in sidebar
    st.sidebar.markdown("---")
    st.sidebar.subheader("⚡ Actions")

    # Show matching progress if active
    if st.session_state.matching_progress:
        progress = st.session_state.matching_progress
        st.sidebar.markdown("### 🎯 Matching in Progress")
        st.sidebar.progress(
            progress["current"] / progress["total"] if progress["total"] > 0 else 0.0
        )
        st.sidebar.caption(f"{progress['current']}/{progress['total']} jobs processed")
        st.sidebar.caption(f"✅ {progress['matched']} matched")
        st.sidebar.caption(f"Current: {progress['current_job'][:40]}...")

    matching_in_progress = bool(
        st.session_state.matching_thread and st.session_state.matching_thread.is_alive()
    )

    if st.sidebar.button(
        "🎯 Match Unmatched Jobs",
        width="stretch",
        disabled=matching_in_progress,
        help="Score new jobs against your profile (0-100 scale). Takes ~30 seconds for 100 jobs. Matches are based on your skills, experience, and preferences.",
    ):
        # Initialize progress and queue
        st.session_state.progress_queue = Queue()
        st.session_state.matching_progress = {
            "current": 0,
            "total": 100,
            "matched": 0,
            "current_job": "Starting...",
        }

        def run_matching():
            """Background thread for matching jobs."""
            import logging

            logger = logging.getLogger(__name__)

            try:
                logger.info("🚀 Background matching thread started")
                with get_session() as thread_db:
                    thread_matching_service = MatchingService(thread_db)

                    def progress_callback(current, total, job_title, matched, score):
                        """Update progress via queue."""
                        logger.info(
                            f"📊 Progress: {current}/{total} - {job_title} - matched={matched}, score={score}"
                        )
                        # Put progress update in queue for main thread to process
                        st.session_state.progress_queue.put(
                            {
                                "current": current,
                                "total": total,
                                "current_job": job_title,
                                "matched": matched,
                            }
                        )

                    logger.info("🎯 Calling match_unmatched_jobs...")
                    result = thread_matching_service.match_unmatched_jobs(
                        limit=100, progress_callback=progress_callback
                    )
                    logger.info(f"✅ Matching complete! Result: {result}")
                    # Signal completion
                    st.session_state.progress_queue.put({"done": True, "result": result})
                    # Commit handled automatically by context manager
            except Exception as e:
                logger.error(f"❌ Error in background matching thread: {e}", exc_info=True)
                st.session_state.progress_queue.put({"error": str(e)})

        # Start matching in background thread
        thread = threading.Thread(target=run_matching, daemon=True)
        st.session_state.matching_thread = thread
        thread.start()
        st.rerun()

    if st.sidebar.button(
        "🔄 Refresh",
        width="stretch",
        help="Reload the page to see the latest jobs and match scores. Use after matching or scraping new jobs.",
    ):
        st.rerun()

    # Process progress updates from queue
    if matching_in_progress and st.session_state.progress_queue:
        # Process all queued updates
        updates_processed = False
        while not st.session_state.progress_queue.empty():
            update = st.session_state.progress_queue.get()

            if "done" in update:
                # Matching completed
                st.session_state.matching_progress = None
                st.session_state.matching_thread = None
                st.session_state.progress_queue = None
                st.success(f"✅ Matching complete! Matched {update['result']} jobs")
                updates_processed = True
            elif "error" in update:
                # Error occurred
                st.session_state.matching_progress = None
                st.session_state.matching_thread = None
                st.session_state.progress_queue = None
                st.error(f"❌ Error during matching: {update['error']}")
                updates_processed = True
            else:
                # Progress update
                st.session_state.matching_progress["current"] = update["current"]
                st.session_state.matching_progress["total"] = update["total"]
                st.session_state.matching_progress["current_job"] = update["current_job"]
                if update["matched"]:
                    st.session_state.matching_progress["matched"] += 1
                updates_processed = True

        # Auto-refresh if updates were processed or thread still running
        if updates_processed or (
            st.session_state.matching_thread and st.session_state.matching_thread.is_alive()
        ):
            import time

            time.sleep(0.3)
            st.rerun()

    # Get matched jobs
    if match_stats["total_matches"] == 0:
        st.info(
            "ℹ️ No matched jobs yet. Use the '🎯 Match Unmatched Jobs' button in the sidebar to start matching jobs against your profile."
        )
        st.markdown(
            """
        ### Getting Started

        1. Click **'🎯 Match Unmatched Jobs'** in the sidebar
        2. The system will analyze up to 100 jobs and score them against your profile
        3. Jobs with scores above your threshold will appear here

        **Current threshold:** {threshold} (configured in settings)
        """.format(
                threshold=settings.min_match_score
            )
        )
        st.stop()

    # Fetch matched jobs
    results = job_service.get_matched_jobs(
        min_score=min_score, company_name=company_filter if company_filter else None, limit=limit
    )

    if not results:
        st.warning(
            f"No jobs found with score ≥ {min_score}"
            + (f" for company '{company_filter}'" if company_filter else "")
        )
        st.stop()

    st.success(f"✓ Found **{len(results)}** matching jobs")

    # Convert to DataFrame for display
    df_data = []
    for job, match, company in results:
        # Handle tech_stack which might be a list or dict
        tech_stack_display = "N/A"
        if job.tech_stack:
            if isinstance(job.tech_stack, list):
                tech_stack_display = ", ".join(job.tech_stack[:5])
            elif isinstance(job.tech_stack, dict):
                tech_list = list(job.tech_stack.keys()) if job.tech_stack else []
                tech_stack_display = ", ".join(tech_list[:5]) if tech_list else "N/A"

        df_data.append(
            {
                "Score": match.score,
                "Company": company.name,
                "Title": job.title,
                "Location": job.location or "N/A",
                "Remote": job.remote_policy or "unknown",
                "Tech Stack": tech_stack_display,
                "Posted": (
                    job.first_seen_at.strftime("%Y-%m-%d") if job.first_seen_at else "Unknown"
                ),
                "URL": job.url,
                "ID": job.id,
            }
        )

    df = pd.DataFrame(df_data)

    # Sort by score (highest first)
    df = df.sort_values("Score", ascending=False)

    # Display with color-coded scores
    def color_score(val):
        if val >= settings.high_priority_threshold:
            return "background-color: #90EE90"  # Light green
        elif val >= settings.min_match_score:
            return "background-color: #FFD700"  # Gold
        elif val >= 50:
            return "background-color: #FFA500"  # Orange
        else:
            return "background-color: #FFB6C1"  # Light red

    # Display table with selection
    event = st.dataframe(
        df.drop(columns=["URL", "ID"]).style.map(color_score, subset=["Score"]),
        width="stretch",
        height=600,
        on_select="rerun",
        selection_mode="single-row",
    )

    # Export functionality
    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 3])

    with col1:
        if st.button(
            "📥 Export to CSV",
            width="stretch",
            help="Download all filtered jobs as a spreadsheet for tracking applications offline. Includes all visible columns.",
        ):
            csv = df.drop(columns=["ID"]).to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"jobs_export_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
            )

    with col2:
        if st.button(
            "📊 Show Stats",
            width="stretch",
            help="View detailed statistics about filtered jobs: score distribution, top companies, and remote policy breakdown.",
        ):
            with st.expander("📈 Detailed Statistics", expanded=True):
                st.write("**Score Distribution:**")
                score_ranges = {
                    f"Excellent (≥{settings.high_priority_threshold})": len(
                        df[df["Score"] >= settings.high_priority_threshold]
                    ),
                    f"Good ({settings.min_match_score}-{settings.high_priority_threshold-1})": len(
                        df[
                            (df["Score"] >= settings.min_match_score)
                            & (df["Score"] < settings.high_priority_threshold)
                        ]
                    ),
                    f"Fair (50-{settings.min_match_score-1})": len(
                        df[(df["Score"] >= 50) & (df["Score"] < settings.min_match_score)]
                    ),
                    "Low (<50)": len(df[df["Score"] < 50]),
                }
                for range_name, count in score_ranges.items():
                    st.write(f"- {range_name}: {count} jobs")

                st.write("\n**Top Companies:**")
                top_companies = df["Company"].value_counts().head(10)
                for company, count in top_companies.items():
                    st.write(f"- {company}: {count} jobs")

                st.write("\n**Remote Policy:**")
                remote_counts = df["Remote"].value_counts()
                for policy, count in remote_counts.items():
                    st.write(f"- {policy}: {count} jobs")

    # Job details based on row selection
    st.markdown("---")
    st.subheader("📄 Job Details")

    # Get selected row from event
    selected_rows = event.selection.rows if hasattr(event, "selection") else []

    if len(selected_rows) > 0:
        selected_index = selected_rows[0]
        selected_job_data = df_data[selected_index]

        # Find the actual job object
        selected_job = None
        for job, match, company in results:
            if job.id == selected_job_data["ID"]:
                selected_job = job
                selected_match = match
                selected_company = company
                break

        if selected_job:
            col1, col2 = st.columns([2, 1])

            with col1:
                st.markdown(f"### {selected_job.title}")
                st.markdown(f"**Company:** {selected_company.name}")
                st.markdown(f"**Location:** {selected_job.location or 'Not specified'}")
                st.markdown(f"**Remote Policy:** {selected_job.remote_policy or 'unknown'}")

                if selected_job.description:
                    st.markdown("**Description:**")
                    st.write(
                        selected_job.description[:500] + "..."
                        if len(selected_job.description) > 500
                        else selected_job.description
                    )

                if selected_job.tech_stack:
                    st.markdown("**Tech Stack:**")
                    if isinstance(selected_job.tech_stack, list):
                        st.write(", ".join(selected_job.tech_stack))
                    elif isinstance(selected_job.tech_stack, dict):
                        tech_list = list(selected_job.tech_stack.keys())
                        st.write(", ".join(tech_list))

                if selected_match.reasons:
                    st.markdown("**Match Reasons:**")
                    if isinstance(selected_match.reasons, list):
                        for reason in selected_match.reasons:
                            st.write(f"- {reason}")
                    elif isinstance(selected_match.reasons, dict):
                        for key, value in selected_match.reasons.items():
                            st.write(f"- **{key}**: {value}")
                    else:
                        st.write(selected_match.reasons)

                if selected_match.missing_skills:
                    st.markdown("**Missing Skills:**")
                    if isinstance(selected_match.missing_skills, list):
                        st.write(", ".join(selected_match.missing_skills))
                    else:
                        st.write(selected_match.missing_skills)

            with col2:
                st.metric("Match Score", f"{selected_match.score:.0f}/100")
                st.markdown(
                    f"**Posted:** {selected_job.first_seen_at.strftime('%Y-%m-%d') if selected_job.first_seen_at else 'Unknown'}"
                )
                st.markdown(
                    f"**Scraped:** {selected_job.last_seen_at.strftime('%Y-%m-%d') if selected_job.last_seen_at else 'Unknown'}"
                )

                # Show scraper info
                if selected_job.source:
                    scraper_emoji = {
                        "greenhouse": "🌱",
                        "lever": "⚙️",
                        "workable": "💼",
                        "bamboohr": "🎋",
                    }.get(selected_job.source.lower(), "🔧")
                    st.markdown(f"**Scraper:** {scraper_emoji} {selected_job.source.title()}")

                if selected_job.salary_min or selected_job.salary_max:
                    salary_str = ""
                    if selected_job.salary_min:
                        salary_str += (
                            f"{selected_job.currency or '$'}{selected_job.salary_min:,.0f}"
                        )
                    if selected_job.salary_max:
                        salary_str += (
                            f" - {selected_job.currency or '$'}{selected_job.salary_max:,.0f}"
                        )
                    st.markdown(f"**Salary:** {salary_str}")

                st.link_button("🔗 View Job", selected_job.url, width="stretch")

                if selected_match.score >= settings.high_priority_threshold:
                    st.success("✓ Excellent match!")
                elif selected_match.score >= settings.min_match_score:
                    st.info("~ Good match")
                else:
                    st.warning("✗ Average match")
    else:
        st.info("👆 Click on a row in the table above to see job details")
