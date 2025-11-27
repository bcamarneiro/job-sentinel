"""Scraping page - Run scraping jobs and monitor progress with enhanced logging."""

import streamlit as st
import threading
import queue
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from src.infrastructure.database.session import get_session
from src.application.company.service import CompanyService
from src.application.job.service import JobService
from src.application.scraping.orchestrator import ScraperService
from src.application.scraping.job_service import ScrapingJob, ScrapingJobManager, JobStatus
from src.infrastructure.database.models import Company
from src.config import settings
from src.utils.caching import should_skip_company_scrape, mark_company_scrape_success, mark_company_scrape_failure

st.set_page_config(page_title="Scraping", page_icon="⚙️", layout="wide")

st.title("⚙️ Job Scraping")
st.markdown("Configure and run concurrent scraping jobs with detailed progress tracking")

# Initialize job manager in session state
if "job_manager" not in st.session_state:
    st.session_state.job_manager = ScrapingJobManager()

job_manager: ScrapingJobManager = st.session_state.job_manager

# Get database session and services
with get_session() as db:
    company_service = CompanyService(db)
    job_service = JobService(db)
    scraper_service = ScraperService(db)

    # Get stats
    company_stats = company_service.get_company_stats()
    job_stats = job_service.get_job_stats()

    # Display stats
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Companies", company_stats['total_companies'])

    with col2:
        st.metric("Configured", company_stats['companies_with_board_info'],
                 help="Companies with board configuration already detected")

    with col3:
        st.metric("Total Jobs", job_stats['total_jobs'])

    with col4:
        active_jobs_count = len(job_manager.get_active_jobs())
        st.metric("Active Scraping Jobs", active_jobs_count)

    st.markdown("---")

    # Active Jobs Section
    active_jobs = job_manager.get_active_jobs()
    if active_jobs:
        st.subheader("🔄 Active Scraping Jobs")

        for job in active_jobs:
            with st.expander(f"📊 {job.name} - {job.status.value.upper()} ({job.get_progress_percentage():.0f}%) - {job.max_workers} workers", expanded=True):
                # Job stats
                col1, col2, col3, col4, col5, col6 = st.columns(6)

                with col1:
                    st.metric("Progress", f"{job.current_company_index}/{job.total_companies}")

                with col2:
                    st.metric("Completed", job.companies_completed)

                with col3:
                    st.metric("Skipped", job.companies_skipped, help="Companies skipped due to recent scraping")

                with col4:
                    st.metric("Failed", job.companies_failed)

                with col5:
                    st.metric("Jobs Found", job.total_jobs_scraped)

                with col6:
                    if st.button("🛑 Cancel", key=f"cancel_{job.job_id}"):
                        job_manager.cancel_job(job.job_id)
                        st.rerun()

                # Progress bar
                st.progress(job.get_progress_percentage() / 100)

                # Per-worker logs
                st.markdown("#### 👷 Worker Activity")

                # Determine how many worker columns to show
                # For 1-5 workers: show all in single row
                # For 6-10 workers: show 5 per row (2 rows)
                # For 11-20 workers: show 5 per row (up to 4 rows)
                workers_to_show = min(job.max_workers, 20)
                workers_per_row = min(5, workers_to_show)
                num_rows = (workers_to_show + workers_per_row - 1) // workers_per_row

                # Group all progress items by status
                all_progress_items = list(job.progress.items())

                # Create rows of worker columns
                for row_idx in range(num_rows):
                    start_worker = row_idx * workers_per_row
                    end_worker = min(start_worker + workers_per_row, workers_to_show)

                    # Create columns for this row
                    worker_cols = st.columns(end_worker - start_worker)

                    # Populate each worker column in this row
                    for col_idx, worker_idx in enumerate(range(start_worker, end_worker)):
                        with worker_cols[col_idx]:
                            # Get current assignment for this worker
                            current_company = job.worker_assignments.get(worker_idx)

                            if current_company:
                                st.markdown(f"**Worker {worker_idx + 1}** 🔄")
                            else:
                                st.markdown(f"**Worker {worker_idx + 1}**")

                            # Build log for this worker
                            active_log = []
                            completed_log = []

                            # Show current assignment
                            if current_company and current_company in job.progress:
                                progress = job.progress[current_company]
                                status_emoji = {
                                    "pending": "⏳",
                                    "config": "🔍",
                                    "fetch": "🌐",
                                    "parse": "📄",
                                    "save": "💾",
                                    "complete": "✅",
                                    "error": "❌",
                                    "skip": "⏭️"
                                }.get(progress.status, "⏺️")

                                phase_prefix = ""
                                if progress.status == "config":
                                    phase_prefix = "[Discovery] "
                                elif progress.status in ("fetch", "parse", "save"):
                                    phase_prefix = "[Scraping] "

                                log_line = f"{status_emoji} {phase_prefix}{current_company}"
                                if progress.current_stage:
                                    log_line += f"\n  ↳ {progress.current_stage}"
                                active_log.append(log_line)

                            # Show recently completed items for this worker (last 3)
                            # Only show items completed by THIS worker
                            for company_name, progress in all_progress_items:
                                if (progress.status in ("complete", "error", "skip") and
                                    progress.completed_at and
                                    progress.worker_id == worker_idx):  # Filter by worker
                                    status_emoji = {
                                        "complete": "✅",
                                        "error": "❌",
                                        "skip": "⏭️"
                                    }.get(progress.status, "⏺️")

                                    log_line = f"{status_emoji} {company_name}"
                                    if progress.status == "skip" and progress.error_message:
                                        log_line += f"\n  {progress.error_message[:35]}..."
                                    elif progress.jobs_found > 0:
                                        log_line += f" ({progress.jobs_found} jobs)"
                                    elif progress.error_message:
                                        error_short = progress.error_message[:40]
                                        log_line += f"\n  ⚠️ {error_short}..."

                                    completed_log.append((progress.completed_at, log_line))

                            # Sort by completion time and take last 3
                            completed_log.sort(key=lambda x: x[0], reverse=True)
                            recent_completed = [log for _, log in completed_log[:3]]

                            # Show active work first, then recent completions
                            display_log = active_log + recent_completed

                            if display_log:
                                log_text = "\n".join(display_log)
                                st.code(log_text, language=None)
                            else:
                                st.caption("🟢 Idle - waiting for work")

                # Show summary stats with phase breakdown
                completed_count = sum(1 for _, p in all_progress_items if p.status == "complete")
                error_count = sum(1 for _, p in all_progress_items if p.status == "error")
                skipped_count = sum(1 for _, p in all_progress_items if p.status == "skip")
                discovery_count = sum(1 for _, p in all_progress_items if p.status == "config")
                scraping_count = sum(1 for _, p in all_progress_items if p.status in ("fetch", "parse", "save"))
                pending_count = sum(1 for _, p in all_progress_items if p.status == "pending")

                status_parts = []
                if discovery_count > 0:
                    status_parts.append(f"🔍 {discovery_count} discovering")
                if scraping_count > 0:
                    status_parts.append(f"🌐 {scraping_count} scraping")
                if pending_count > 0:
                    status_parts.append(f"⏳ {pending_count} pending")
                if completed_count > 0:
                    status_parts.append(f"✅ {completed_count} completed")
                if skipped_count > 0:
                    status_parts.append(f"⏭️ {skipped_count} skipped")
                if error_count > 0:
                    status_parts.append(f"❌ {error_count} failed")

                st.markdown(f"**Status:** {' • '.join(status_parts)}")

        st.markdown("---")

    # New Scraping Job Configuration
    st.subheader("➕ Create New Scraping Job")

    col1, col2, col3 = st.columns(3)

    with col1:
        job_name = st.text_input(
            "Job Name",
            value=f"Scrape {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            help="Give this scraping job a descriptive name"
        )

    with col2:
        scrape_mode = st.selectbox(
            "Scraping Mode",
            options=["Selected Companies", "Batch (Top 10)", "All Companies"],
            help="Choose which companies to scrape"
        )

    with col3:
        max_workers = st.number_input(
            "Concurrent Workers",
            min_value=1,
            max_value=20,
            value=5,
            help="Number of companies to scrape simultaneously (recommended: 5-10)"
        )

    # Add skip control toggle
    force_scrape = st.checkbox(
        "🔄 Force Scrape (Bypass Cache)",
        value=False,
        help="Bypass recently scraped check and scrape all companies regardless of last scrape time"
    )

    # Company selection based on mode
    if scrape_mode == "Selected Companies":
        all_companies = db.query(Company).filter(Company.status == "active").all()

        if all_companies:
            company_options = {c.name: c for c in all_companies}
            selected_company_names = st.multiselect(
                "Select companies to scrape:",
                options=list(company_options.keys()),
                help="Select one or more companies - board configuration will be detected automatically if needed"
            )
            companies_to_scrape = [company_options[name] for name in selected_company_names]
        else:
            st.warning("⚠️ No companies found. Please add companies first.")
            companies_to_scrape = []

    elif scrape_mode == "Batch (Top 10)":
        st.info("Will scrape the first 10 active companies")
        companies_to_scrape = db.query(Company).filter(Company.status == "active").limit(10).all()

    else:  # All Companies
        st.warning("⚠️ This will scrape ALL active companies. This may take a long time!")
        companies_to_scrape = db.query(Company).filter(Company.status == "active").all()

    # Show selected companies
    if companies_to_scrape:
        st.info(f"📋 {len(companies_to_scrape)} companies selected • {int(max_workers)} concurrent workers • Estimated time: ~{len(companies_to_scrape) / max_workers:.0f}min")

        # Display company list in compact format
        company_chips = ", ".join([c.name for c in companies_to_scrape[:10]])
        if len(companies_to_scrape) > 10:
            company_chips += f" ... and {len(companies_to_scrape) - 10} more"
        st.caption(company_chips)

    st.markdown("---")

    # Start Scraping Button
    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        can_start = len(companies_to_scrape) > 0 and len(active_jobs) < 5  # Limit to 5 concurrent jobs

        if not can_start and len(active_jobs) >= 5:
            st.warning("⚠️ Maximum 5 concurrent jobs allowed. Cancel or wait for existing jobs to complete.")

        if st.button("▶️ Start Scraping Job", use_container_width=True, type="primary", disabled=not can_start):
            # Create the scraping job
            company_ids = [c.id for c in companies_to_scrape]
            company_names = [c.name for c in companies_to_scrape]

            scraping_job = job_manager.create_job(job_name, company_ids, company_names, int(max_workers))

            # Define function to scrape a single company
            def scrape_single_company(company_id: int, company_name: str, job: ScrapingJob, worker_id: int, force: bool = False):
                """Scrape a single company (runs in thread pool)."""
                if job.cancel_requested:
                    return

                # Assign this company to the worker
                job.assign_worker(worker_id, company_name)

                # Get fresh database session for this thread
                with get_session() as worker_db:
                    worker_scraper_service = ScraperService(worker_db)
                    worker_job_service = JobService(worker_db)

                    # Get company object
                    company = worker_db.query(Company).filter(Company.id == company_id).first()
                    if not company:
                        job.complete_company(company_name, False, "Company not found")
                        return

                    # Check if should skip (Phase 1 cache logic)
                    should_skip, skip_reason = should_skip_company_scrape(company, force_scrape=force)
                    if should_skip:
                        job.update_company_progress(company_name, "skip", f"Skipped: {skip_reason}", {
                            "skipped": True,
                            "reason": skip_reason
                        })
                        job.complete_company(company_name, True, skip_reason, skipped=True)
                        return

                    # Create progress callback
                    def progress_callback(stage, message, data, name=company_name):
                        job.update_company_progress(name, stage, message, data)

                    try:
                        # Auto-configure and scrape
                        jobs_data, auto_configured = worker_scraper_service.auto_configure_and_scrape_company(
                            company,
                            progress_callback=progress_callback
                        )

                        if auto_configured:
                            job.update_company_progress(company_name, "config", "Auto-configured", {
                                "auto_configured": True,
                                "board_type": company.board_type
                            })

                        if jobs_data:
                            # Save jobs with hash-based change detection
                            saved_jobs = worker_job_service.save_scraped_jobs(company.id, jobs_data)

                            # Get save stats for UI display
                            save_stats = worker_job_service.get_last_save_stats()

                            stats_msg = f"Saved: {save_stats['new']} new, {save_stats['updated']} updated, {save_stats['unchanged']} unchanged"

                            job.update_company_progress(company_name, "save", stats_msg, {
                                "job_count": len(saved_jobs),
                                "new": save_stats['new'],
                                "updated": save_stats['updated'],
                                "unchanged": save_stats['unchanged']
                            })

                            # Mark successful scrape
                            mark_company_scrape_success(company)
                            job.complete_company(company_name, True)
                        else:
                            error_msg = company.last_error or "No jobs found"
                            mark_company_scrape_failure(company, error_msg)
                            job.complete_company(company_name, False, error_msg)

                    except Exception as e:
                        mark_company_scrape_failure(company, str(e))
                        job.complete_company(company_name, False, str(e))

                    worker_db.commit()

                # Unassign worker (mark as idle)
                job.unassign_worker(worker_id)

            # Define scraping worker function that uses a pull-based queue
            def scrape_worker(job: ScrapingJob):
                """Background worker that performs parallel scraping using a pull-based queue."""
                job.start()

                # Create a queue with all companies to scrape
                work_queue = queue.Queue()
                for company_id, company_name in zip(job.company_ids, job.company_names):
                    work_queue.put((company_id, company_name))

                # Worker function that pulls from queue
                def worker_thread(worker_id: int):
                    """Worker thread that pulls jobs from the queue."""
                    while not job.cancel_requested:
                        try:
                            # Get next company from queue (with timeout to check cancellation)
                            company_id, company_name = work_queue.get(timeout=0.5)
                        except queue.Empty:
                            # Queue is empty, worker is done
                            break

                        try:
                            # Scrape this company
                            scrape_single_company(company_id, company_name, job, worker_id, force_scrape)
                        finally:
                            # Mark task as done
                            work_queue.task_done()

                # Start worker threads
                workers = []
                for worker_id in range(job.max_workers):
                    worker = threading.Thread(target=worker_thread, args=(worker_id,), daemon=True)
                    worker.start()
                    workers.append(worker)

                # Wait for all workers to complete
                for worker in workers:
                    worker.join()

                # Mark job as complete
                if job.cancel_requested:
                    job.cancel()
                else:
                    job.complete()

            # Start scraping in background thread
            thread = threading.Thread(target=scrape_worker, args=(scraping_job,), daemon=True)
            scraping_job.thread = thread
            thread.start()

            st.success(f"✓ Started scraping job: {job_name}")
            st.rerun()

    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            job_manager.cleanup_old_jobs(keep_count=10)
            st.rerun()

    with col3:
        if st.button("📋 View Jobs", use_container_width=True):
            st.switch_page("pages/1_📋_Jobs.py")

    # Auto-refresh for active jobs
    if active_jobs:
        st.info("💡 Page auto-refreshes every 2 seconds while jobs are running")
        import time
        time.sleep(2)
        st.rerun()

    st.markdown("---")

    # Completed Jobs History
    st.subheader("📜 Recent Job History")

    all_jobs = job_manager.get_all_jobs()
    completed_jobs = [j for j in all_jobs if j.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)]

    if completed_jobs:
        for job in completed_jobs[:5]:  # Show last 5 completed jobs
            status_emoji = {
                JobStatus.COMPLETED: "✅",
                JobStatus.FAILED: "❌",
                JobStatus.CANCELLED: "🛑"
            }.get(job.status, "⏺️")

            with st.expander(f"{status_emoji} {job.name} - {job.status.value}", expanded=False):
                summary = job.get_summary()

                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    st.metric("Companies", f"{summary['completed']}/{summary['total']}")

                with col2:
                    st.metric("Failed", summary['failed'])

                with col3:
                    st.metric("Jobs Scraped", summary['jobs_scraped'])

                with col4:
                    st.metric("Auto-Configured", summary['auto_configured'])

                # Show timing
                if job.started_at and job.completed_at:
                    duration = (job.completed_at - job.started_at).total_seconds()
                    st.caption(f"Duration: {duration:.1f}s | Started: {job.started_at.strftime('%H:%M:%S')} | Ended: {job.completed_at.strftime('%H:%M:%S')}")

                # Show detailed log
                if st.checkbox("Show detailed log", key=f"show_log_{job.job_id}"):
                    log_text = "\n".join(job.get_detailed_log())
                    st.text_area("Detailed Log", log_text, height=200, key=f"hist_log_{job.job_id}")
    else:
        st.info("No completed jobs yet")

    st.markdown("---")

    # Quick actions
    st.subheader("⚡ Quick Actions")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🏢 Manage Companies", use_container_width=True):
            st.switch_page("pages/2_🏢_Companies.py")

    with col2:
        if st.button("🎯 Match All Jobs", use_container_width=True):
            st.switch_page("pages/1_📋_Jobs.py")

    with col3:
        if st.button("📊 View Dashboard", use_container_width=True):
            st.switch_page("app.py")
