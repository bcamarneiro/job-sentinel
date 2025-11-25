"""CLI commands for Job Intelligence System."""

import asyncio
import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.config import settings
from src.database import Company, JobPosting, MatchScore, get_db, init_db
from src.matchers import MatcherService, SimpleMatcher
from src.scrapers import (
    BambooHRScraper,
    GenericPlaywrightScraper,
    GreenhouseScraper,
    LeverScraper,
    RemoteOKScraper,
    WeWorkRemotelyScraper,
    WorkableScraper,
)

app = typer.Typer(help="Job Intelligence System - Find and match job opportunities")
console = Console()

# Setup logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@app.command()
def init(
    force: bool = typer.Option(False, "--force", help="Force recreate database tables")
):
    """Initialize the database."""
    if force:
        from src.database.session import engine
        from src.database.models import Base

        console.print("[yellow]Dropping all tables...[/yellow]")
        Base.metadata.drop_all(bind=engine)

    console.print("[green]Initializing database...[/green]")
    init_db()
    console.print("[green]✓ Database initialized successfully[/green]")


@app.command()
def scrape(
    company_name: str = typer.Argument(..., help="Company name to scrape"),
    company_domain: str = typer.Argument(..., help="Company domain or Greenhouse board ID"),
    source: str = typer.Option("greenhouse", "--source", "-s", help="Job board source"),
):
    """Scrape jobs for a specific company."""
    console.print(f"[cyan]Scraping jobs for {company_name} from {source}...[/cyan]")

    # Get or create company
    with next(get_db()) as db:
        company = db.query(Company).filter(Company.name == company_name).first()
        if not company:
            company = Company(name=company_name, domain=company_domain)
            db.add(company)
            db.commit()
            db.refresh(company)

        # Scrape jobs
        if source == "greenhouse":
            with GreenhouseScraper() as scraper:
                jobs = scraper.scrape_company(company_name, company_domain)

                console.print(f"[green]Found {len(jobs)} jobs[/green]")

                # Save to database
                saved_count = 0
                for job_data in jobs:
                    # Check if job already exists
                    existing = db.query(JobPosting).filter(JobPosting.url == job_data.url).first()
                    if existing:
                        console.print(f"[yellow]Skipping duplicate: {job_data.title}[/yellow]")
                        continue

                    # Create job posting
                    job = JobPosting(
                        company_id=company.id,
                        **job_data.to_dict(),
                    )
                    db.add(job)
                    saved_count += 1

                db.commit()
                console.print(f"[green]✓ Saved {saved_count} new jobs to database[/green]")
        else:
            console.print(f"[red]Source '{source}' not implemented yet[/red]")
            raise typer.Exit(1)


@app.command()
def discover(
    text: Optional[str] = typer.Option(None, "--text", "-t", help="Text containing company names"),
    file: Optional[Path] = typer.Option(None, "--file", "-f", help="File containing text to analyze"),
    scrape: bool = typer.Option(True, "--scrape/--no-scrape", help="Scrape jobs immediately"),
    match_jobs: bool = typer.Option(True, "--match/--no-match", help="Match scraped jobs"),
):
    """Discover companies from text and optionally scrape their jobs.

    Example:
        job-sentinel discover --text "Check out Stripe, Vercel, and Figma!"
        job-sentinel discover --file companies.txt

    This command:
    1. Extracts company names from text using LLM
    2. Finds their careers page URLs
    3. Adds them to database (if not already present)
    4. Optionally scrapes jobs if check_frequency_days has passed
    5. Optionally matches jobs against your profile
    """
    import asyncio
    from datetime import datetime, timedelta

    # Get input text
    if file:
        with open(file) as f:
            input_text = f.read()
    elif text:
        input_text = text
    else:
        console.print("[yellow]Please provide text via --text or --file[/yellow]")
        raise typer.Exit(1)

    console.print("[cyan]Discovering companies from text...[/cyan]")
    console.print(f"[dim]{input_text[:200]}...[/dim]\n")

    async def run_discovery():
        from src.agents.discovery import CompanyDiscoveryAgent
        from src.agents.finder import CompanyFinderAgent
        from src.agents.state import AgentState


        try:
            # Step 1: Extract company names
            console.print("[cyan]Step 1: Extracting company names...[/cyan]")
            discovery_agent = CompanyDiscoveryAgent()
            state: AgentState = {
                "input_text": input_text,
                "discovered_companies": None,
                "discovery_error": None,
                "enriched_companies": None,
                "finder_error": None,
            }

            state = await discovery_agent.run(state)

            if state.get("discovery_error"):
                error_msg = state['discovery_error']
                console.print(f"[red]Discovery failed: {error_msg}[/red]")
                raise typer.Exit(1)

            companies = state.get("discovered_companies", [])
            console.print(f"[green]✓ Found {len(companies)} companies[/green]")
            for comp in companies:
                console.print(f"  • {comp['name']} ({comp['confidence']} confidence)")

            if not companies:
                console.print("[yellow]No companies found in text[/yellow]")
                return

            # Send progress update with company list

            # Step 2: Find careers page URLs
            console.print("\n[cyan]Step 2: Finding careers pages...[/cyan]")

            finder_agent = CompanyFinderAgent()
            state = await finder_agent.run(state)

            if state.get("finder_error"):
                console.print(f"[yellow]Warning: {state['finder_error']}[/yellow]")

            enriched = state.get("enriched_companies", [])
            console.print(f"[green]✓ Enriched {len(enriched)} companies[/green]")

            # Step 3: Add to database and optionally scrape
            console.print("\n[cyan]Step 3: Adding to database...[/cyan]")

            # Send progress update for database insertion

            with next(get_db()) as db:
                added_count = 0
                updated_count = 0
                scrape_count = 0

            for comp_data in enriched:
                company_name = comp_data.get("name")
                domain = comp_data.get("domain")
                careers_url = comp_data.get("careers_url")

                if not company_name:
                    continue

                # Check if company exists
                existing = db.query(Company).filter(Company.name == company_name).first()

                if existing:
                    console.print(f"  [yellow]Already in DB: {company_name}[/yellow]")

                    # Update careers URL if we found a better one
                    if careers_url and not existing.website:
                        existing.website = careers_url
                        db.commit()
                        updated_count += 1
                        console.print(f"    Updated careers URL")

                    company = existing
                else:
                    # Add new company
                    company = Company(
                        name=company_name,
                        domain=domain,
                        website=careers_url,
                        scrape_frequency_days=7,  # Default to weekly
                    )
                    db.add(company)
                    db.commit()
                    db.refresh(company)
                    added_count += 1
                    console.print(f"  [green]✓ Added: {company_name}[/green]")

                # Check if we should scrape
                if scrape and careers_url:
                    should_scrape = False

                    if not company.last_scraped_at:
                        should_scrape = True
                        console.print(f"    [cyan]Never scraped, scraping now...[/cyan]")
                    else:
                        next_scrape = company.last_scraped_at + timedelta(days=company.scrape_frequency_days)
                        if datetime.now() >= next_scrape:
                            should_scrape = True
                            console.print(f"    [cyan]Last scraped {company.last_scraped_at.date()}, scraping now...[/cyan]")
                        else:
                            console.print(f"    [dim]Last scraped {company.last_scraped_at.date()}, skipping[/dim]")

                    if should_scrape:
                        # Detect job board type and scrape
                        job_board_type = comp_data.get("job_board_type", "unknown")

                        # Select appropriate scraper
                        scraper_class = None
                        board_id = None
                        import re

                        if job_board_type == "greenhouse":
                            board_match = re.search(r"boards\.greenhouse\.io/([^/]+)", careers_url)
                            if board_match:
                                scraper_class = GreenhouseScraper
                                board_id = board_match.group(1)

                        elif job_board_type == "lever":
                            board_match = re.search(r"jobs\.lever\.co/([^/]+)", careers_url) or \
                                        re.search(r"lever\.co/([^/]+)", careers_url)
                            if board_match:
                                scraper_class = LeverScraper
                                board_id = board_match.group(1)

                        elif job_board_type == "workable":
                            board_match = re.search(r"([^.]+)\.workable\.com", careers_url)
                            if board_match:
                                scraper_class = WorkableScraper
                                board_id = board_match.group(1)

                        elif job_board_type == "bamboohr":
                            board_match = re.search(r"([^.]+)\.bamboohr\.com", careers_url)
                            if board_match:
                                scraper_class = BambooHRScraper
                                board_id = board_match.group(1)

                        if scraper_class and board_id:
                            try:
                                with scraper_class() as scraper:
                                    jobs = scraper.scrape_company(company_name, board_id)

                                    # Save jobs
                                    saved = 0
                                    for job_data in jobs:
                                        existing_job = db.query(JobPosting).filter(JobPosting.url == job_data.url).first()
                                        if not existing_job:
                                            job = JobPosting(company_id=company.id, **job_data.to_dict())
                                            db.add(job)
                                            saved += 1

                                    db.commit()
                                    company.last_scraped_at = datetime.now()
                                    db.commit()

                                    console.print(f"    [green]✓ Scraped {saved} new jobs[/green]")
                                    scrape_count += saved
                            except Exception as e:
                                console.print(f"    [red]Scrape failed: {e}[/red]")
                        else:
                            # Use generic Playwright scraper for custom/unknown job boards
                            if careers_url and job_board_type in ["custom", "unknown"]:
                                try:
                                    console.print(f"    [yellow]Using generic scraper for {job_board_type} job board[/yellow]")

                                    # Run sync Playwright scraper in a thread to avoid async conflicts
                                    def run_generic_scraper(comp_name=company_name, url=careers_url):
                                        with GenericPlaywrightScraper() as scraper:
                                            return scraper.scrape_company(comp_name, url)

                                    jobs = await asyncio.to_thread(run_generic_scraper)

                                    # Save jobs
                                    saved = 0
                                    for job_data in jobs:
                                        try:
                                            existing_job = db.query(JobPosting).filter(JobPosting.url == job_data.url).first()
                                            if not existing_job:
                                                job = JobPosting(company_id=company.id, **job_data.to_dict())
                                                db.add(job)
                                                saved += 1
                                        except Exception:
                                            # Skip duplicate or invalid jobs
                                            db.rollback()
                                            continue

                                    db.commit()
                                    company.last_scraped_at = datetime.now()
                                    db.commit()

                                    console.print(f"    [green]✓ Scraped {saved} new jobs[/green]")
                                    scrape_count += saved
                                except Exception as e:
                                    db.rollback()
                                    console.print(f"    [red]Generic scraper failed: {e}[/red]")
                            else:
                                console.print(f"    [yellow]Job board type '{job_board_type}' not supported yet[/yellow]")

            console.print(f"\n[green]✓ Added {added_count} companies, updated {updated_count}[/green]")
            if scrape:
                console.print(f"[green]✓ Scraped {scrape_count} new jobs[/green]")

                # Send scraping progress update
                if notifier and scrape_count > 0:
                    await notifier.send_status_update(
                        f"✅ Scraped {scrape_count} new jobs from {len(enriched)} companies",
                        emoji="📥"
                    )

            # Step 4: Match jobs if requested
            if match_jobs and scrape_count > 0:
                console.print("\n[cyan]Step 4: Matching jobs...[/cyan]")

                # Send matching progress update

                # Get unmatched jobs
                unmatched = (
                    db.query(JobPosting)
                    .outerjoin(MatchScore)
                    .filter(JobPosting.status == "active")
                    .filter(MatchScore.id == None)
                    .limit(100)
                    .all()
                )

                if unmatched:
                    matcher_service = MatcherService()
                    matched_count = 0
                    high_score_matches = []

                    for job in unmatched:
                        match_result = matcher_service.match_job(job)

                        match_score = MatchScore(
                            job_id=job.id,
                            score=match_result.score,
                            reasoning=match_result.reasoning,
                            skills_match=match_result.skills_match,
                            role_match=match_result.role_match,
                            location_match=match_result.location_match,
                        )
                        db.add(match_score)

                        if match_result.score >= settings.min_match_score:
                            matched_count += 1
                            console.print(f"  ✓ {job.company.name}: {job.title[:40]} - {match_result.score:.0f}/100")

                        # Track high-score matches for notifications
                        if match_result.score >= settings.notify_min_score:
                            high_score_matches.append((job, match_score))

                    db.commit()
                    console.print(f"\n[green]✓ Found {matched_count} good matches[/green]")

        except Exception as e:
            console.print(f"[red]Unexpected error: {e}[/red]")
            raise

    asyncio.run(run_discovery())


@app.command()
def match(
    min_score: float = typer.Option(
        settings.min_match_score, "--min-score", "-m", help="Minimum match score"
    ),
    limit: int = typer.Option(50, "--limit", "-l", help="Maximum jobs to process"),
    use_llm: bool = typer.Option(
        False, "--use-llm", help="Use Phase 2 LLM-powered matcher (requires Ollama)"
    ),
):
    """Match jobs against your profile and calculate scores.

    By default, uses Phase 1 keyword-based matcher. Enable --use-llm flag
    to use Phase 2 LLM-powered multi-agent matcher (requires Ollama running).

    You can also enable Phase 2 permanently by setting use_llm_matching: true
    in config/profile.yaml or USE_LLM_MATCHING=true in .env file.
    """
    console.print("[cyan]Matching jobs against your profile...[/cyan]")

    # Override settings if CLI flag is set
    if use_llm:
        settings.use_llm_matching = True

    # Initialize matcher service (handles Phase 1/2 routing)
    matcher_service = MatcherService()
    matcher_info = matcher_service.get_matcher_info()

    console.print(f"[yellow]Using Phase {matcher_info['phase']} matcher[/yellow]")
    if matcher_info['phase'] == '2':
        console.print(f"[yellow]  Parser: {matcher_info['parser_model']}[/yellow]")
        console.print(f"[yellow]  Matcher: {matcher_info['matcher_model']}[/yellow]")

    with next(get_db()) as db:
        # Get active jobs without match scores
        jobs = (
            db.query(JobPosting)
            .outerjoin(MatchScore)
            .filter(JobPosting.status == "active")
            .filter(MatchScore.id == None)
            .limit(limit)
            .all()
        )

        if not jobs:
            console.print("[yellow]No new jobs to match[/yellow]")
            return

        console.print(f"[cyan]Processing {len(jobs)} jobs...[/cyan]")

        matched_count = 0
        high_score_matches = []

        # Phase 2 requires async
        if matcher_service.use_llm_matching:
            import asyncio

            async def match_jobs_async():
                nonlocal matched_count
                for job in jobs:
                    console.print(f"  Matching: {job.title[:50]}...")
                    match_result = await matcher_service.match_job_async(job)

                    # Save match score
                    match_score = MatchScore(
                        job_id=job.id,
                        score=match_result.score,
                        reasoning=match_result.reasoning,
                        skills_match=match_result.skills_match,
                        role_match=match_result.role_match,
                        location_match=match_result.location_match,
                    )
                    db.add(match_score)

                    if match_result.score >= min_score:
                        matched_count += 1
                        console.print(f"  ✓ Score: {match_result.score:.0f}/100")

                    # Track high-score matches for notifications
                    if match_result.score >= settings.notify_min_score:
                        high_score_matches.append((job, match_score))

            asyncio.run(match_jobs_async())
        else:
            # Phase 1 is synchronous
            for job in jobs:
                match_result = matcher_service.match_job(job)

                # Save match score
                match_score = MatchScore(
                    job_id=job.id,
                    score=match_result.score,
                    reasoning=match_result.reasoning,
                    skills_match=match_result.skills_match,
                    role_match=match_result.role_match,
                    location_match=match_result.location_match,
                )
                db.add(match_score)

                if match_result.score >= min_score:
                    matched_count += 1

                # Track high-score matches for notifications
                if match_result.score >= settings.notify_min_score:
                    high_score_matches.append((job, match_score))

        db.commit()
        console.print(f"[green]✓ Matched {matched_count} jobs above {min_score} score[/green]")


@app.command()
def list(
    min_score: float = typer.Option(
        settings.min_match_score, "--min-score", "-m", help="Minimum match score"
    ),
    limit: int = typer.Option(20, "--limit", "-l", help="Maximum results to show"),
    company: Optional[str] = typer.Option(None, "--company", "-c", help="Filter by company"),
):
    """List matched jobs."""
    with next(get_db()) as db:
        query = (
            db.query(JobPosting, MatchScore)
            .join(MatchScore)
            .join(Company)
            .filter(MatchScore.score >= min_score)
            .order_by(MatchScore.score.desc())
        )

        if company:
            query = query.filter(Company.name.ilike(f"%{company}%"))

        results = query.limit(limit).all()

        if not results:
            console.print("[yellow]No matching jobs found[/yellow]")
            return

        # Create table
        table = Table(title=f"Top Jobs (Score ≥ {min_score})")
        table.add_column("Score", style="cyan", width=6)
        table.add_column("Company", style="green")
        table.add_column("Title", style="yellow")
        table.add_column("Location", style="magenta")
        table.add_column("Remote", style="blue")

        for job, match in results:
            table.add_row(
                f"{match.score:.0f}",
                job.company.name,
                job.title[:50],
                job.location or "N/A",
                job.remote_policy or "unknown",
            )

        console.print(table)


@app.command()
def show(job_id: int = typer.Argument(..., help="Job ID to show")):
    """Show detailed information about a job."""
    with next(get_db()) as db:
        job = db.query(JobPosting).filter(JobPosting.id == job_id).first()

        if not job:
            console.print(f"[red]Job {job_id} not found[/red]")
            raise typer.Exit(1)

        # Get match score if available
        match = db.query(MatchScore).filter(MatchScore.job_id == job_id).first()

        # Display job details
        console.print(f"\n[bold cyan]{job.title}[/bold cyan]")
        console.print(f"[green]Company:[/green] {job.company.name}")
        console.print(f"[green]URL:[/green] {job.url}")

        if match:
            console.print(f"\n[yellow]Match Score:[/yellow] {match.score:.1f}/100")
            console.print(f"[yellow]Reasoning:[/yellow] {match.reasoning}")
            console.print(f"  Skills: {match.skills_match:.0f} | Role: {match.role_match:.0f} | Location: {match.location_match:.0f}")

        console.print(f"\n[blue]Location:[/blue] {job.location or 'N/A'}")
        console.print(f"[blue]Remote Policy:[/blue] {job.remote_policy or 'unknown'}")

        if job.salary_min or job.salary_max:
            salary_range = f"{job.salary_min:,.0f}" if job.salary_min else "?"
            salary_range += f" - {job.salary_max:,.0f}" if job.salary_max else ""
            console.print(f"[blue]Salary:[/blue] {salary_range} {job.currency or ''}")

        if job.description:
            console.print(f"\n[bold]Description:[/bold]")
            console.print(job.description[:500] + "..." if len(job.description) > 500 else job.description)


@app.command()
def export(
    output: Path = typer.Option("jobs.csv", "--output", "-o", help="Output file path"),
    min_score: float = typer.Option(
        settings.min_match_score, "--min-score", "-m", help="Minimum match score"
    ),
    format: str = typer.Option("csv", "--format", "-f", help="Output format (csv)"),
):
    """Export matched jobs to a file."""
    if format != "csv":
        console.print(f"[red]Format '{format}' not supported yet[/red]")
        raise typer.Exit(1)

    with next(get_db()) as db:
        results = (
            db.query(JobPosting, MatchScore)
            .join(MatchScore)
            .join(Company)
            .filter(MatchScore.score >= min_score)
            .order_by(MatchScore.score.desc())
            .all()
        )

        if not results:
            console.print("[yellow]No jobs to export[/yellow]")
            return

        # Write CSV
        import csv

        with open(output, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Score",
                "Company",
                "Title",
                "Location",
                "Remote",
                "Salary Min",
                "Salary Max",
                "Currency",
                "URL",
                "Reasoning",
            ])

            for job, match in results:
                writer.writerow([
                    f"{match.score:.1f}",
                    job.company.name,
                    job.title,
                    job.location or "",
                    job.remote_policy or "",
                    job.salary_min or "",
                    job.salary_max or "",
                    job.currency or "",
                    job.url,
                    match.reasoning,
                ])

        console.print(f"[green]✓ Exported {len(results)} jobs to {output}[/green]")


@app.command()
def stats():
    """Show database statistics."""
    with next(get_db()) as db:
        total_companies = db.query(Company).count()
        total_jobs = db.query(JobPosting).count()
        active_jobs = db.query(JobPosting).filter(JobPosting.status == "active").count()
        matched_jobs = db.query(MatchScore).count()

        high_matches = (
            db.query(MatchScore)
            .filter(MatchScore.score >= settings.high_priority_threshold)
            .count()
        )

        console.print("\n[bold cyan]Job Intelligence System Statistics[/bold cyan]\n")
        console.print(f"[green]Companies tracked:[/green] {total_companies}")
        console.print(f"[green]Total jobs:[/green] {total_jobs}")
        console.print(f"[green]Active jobs:[/green] {active_jobs}")
        console.print(f"[green]Matched jobs:[/green] {matched_jobs}")
        console.print(f"[yellow]High-priority matches (≥{settings.high_priority_threshold}):[/yellow] {high_matches}\n")


@app.command()
def discover_from_aggregators(
    aggregators: Optional[str] = typer.Option(
        "remoteok,weworkremotely",
        "--aggregators",
        "-a",
        help="Comma-separated list of aggregators (remoteok, weworkremotely)"
    ),
    min_jobs: int = typer.Option(1, "--min-jobs", help="Minimum job count to include company"),
    limit: Optional[int] = typer.Option(None, "--limit", "-l", help="Limit number of companies to process"),
    scrape: bool = typer.Option(True, "--scrape/--no-scrape", help="Scrape jobs immediately"),
):
    """Discover companies from job aggregators and add them to the system.

    Example:
        job-sentinel discover-from-aggregators
        job-sentinel discover-from-aggregators --aggregators remoteok --min-jobs 2
        job-sentinel discover-from-aggregators --limit 10 --no-scrape

    This command:
    1. Extracts companies from job aggregator listings
    2. Finds their careers page URLs using company_finder agent
    3. Adds them to database (if not already present)
    4. Optionally scrapes jobs from their career pages
    """
    console.print("[cyan]Discovering companies from job aggregators...[/cyan]\n")

    # Parse aggregators
    aggregator_list = [a.strip().lower() for a in aggregators.split(",")]
    available_aggregators = {
        "remoteok": RemoteOKScraper,
        "weworkremotely": WeWorkRemotelyScraper,
    }

    # Extract companies from selected aggregators
    all_companies = []

    for agg_name in aggregator_list:
        if agg_name not in available_aggregators:
            console.print(f"[yellow]Unknown aggregator: {agg_name}[/yellow]")
            continue

        console.print(f"[cyan]Extracting companies from {agg_name}...[/cyan]")
        scraper_class = available_aggregators[agg_name]

        with scraper_class() as scraper:
            companies = scraper.extract_companies()
            console.print(f"[green]✓ Found {len(companies)} companies from {agg_name}[/green]")
            all_companies.extend(companies)

    # Filter by minimum job count
    all_companies = [c for c in all_companies if c.job_count >= min_jobs]
    console.print(f"\n[green]Total: {len(all_companies)} companies with ≥{min_jobs} jobs[/green]")

    if not all_companies:
        console.print("[yellow]No companies found[/yellow]")
        return

    # Apply limit if specified
    if limit:
        all_companies = all_companies[:limit]
        console.print(f"[dim]Limited to first {limit} companies[/dim]")

    # Sort by job count (descending)
    all_companies.sort(key=lambda c: c.job_count, reverse=True)

    # Show top 10
    console.print("\n[cyan]Top companies by job count:[/cyan]")
    for i, company in enumerate(all_companies[:10], 1):
        domain_str = f" | {company.domain}" if company.domain else ""
        console.print(f"  {i}. {company.name} ({company.job_count} jobs){domain_str}")

    # Convert to format expected by company_finder agent
    async def run_company_discovery():
        from src.agents.finder import CompanyFinderAgent
        from src.agents.state import AgentState

        console.print("\n[cyan]Finding careers pages...[/cyan]")

        # Prepare company data for finder agent
        companies_for_finder = []
        for comp in all_companies:
            company_dict = {
                "name": comp.name,
                "confidence": "high",  # From aggregator, so high confidence
                "source": comp.source,
            }
            # If we already have domain, include it
            if comp.domain:
                company_dict["domain"] = comp.domain
            if comp.careers_url:
                company_dict["careers_url"] = comp.careers_url

            companies_for_finder.append(company_dict)

        state: AgentState = {
            "discovered_companies": companies_for_finder,
            "enriched_companies": None,
            "finder_error": None,
        }

        # Run company finder agent
        finder_agent = CompanyFinderAgent()
        state = await finder_agent.run(state)

        if state.get("finder_error"):
            console.print(f"[yellow]Warning: {state['finder_error']}[/yellow]")

        enriched = state.get("enriched_companies", [])
        console.print(f"[green]✓ Enriched {len(enriched)} companies[/green]")

        # Add to database
        console.print("\n[cyan]Adding to database...[/cyan]")

        with next(get_db()) as db:
            added_count = 0
            updated_count = 0
            skipped_count = 0

            for comp_data in enriched:
                company_name = comp_data.get("name")
                domain = comp_data.get("domain")
                careers_url = comp_data.get("careers_url")

                if not company_name:
                    continue

                # Handle domain - if unknown/empty, set to None to avoid UNIQUE constraint issues
                final_domain = domain if domain and domain not in ["", "unknown"] else None

                # Check if company exists (by name OR domain if domain is not None)
                existing = None
                if final_domain:
                    # Check by domain first (more reliable)
                    existing = db.query(Company).filter(Company.domain == final_domain).first()

                if not existing:
                    # Check by name if not found by domain
                    existing = db.query(Company).filter(Company.name == company_name).first()

                if existing:
                    # Update if we have new info
                    updated = False
                    if careers_url and not existing.website:
                        existing.website = careers_url
                        updated = True
                    if final_domain and not existing.domain:
                        existing.domain = final_domain
                        updated = True

                    if updated:
                        updated_count += 1
                    else:
                        skipped_count += 1
                else:
                    # Create new company
                    try:
                        company = Company(
                            name=company_name,
                            domain=final_domain,
                            website=careers_url,
                        )
                        db.add(company)
                        db.flush()  # Force database check before final commit
                        added_count += 1
                    except Exception as e:
                        # Handle race conditions or duplicate entries
                        db.rollback()
                        logger.debug(f"Skipping duplicate company {company_name}: {e}")
                        skipped_count += 1
                        continue

            db.commit()

            console.print(f"[green]✓ Added {added_count} new companies[/green]")
            console.print(f"[yellow]⟳ Updated {updated_count} companies[/yellow]")
            console.print(f"[dim]⊘ Skipped {skipped_count} duplicates[/dim]")

            # Optionally scrape jobs
            if scrape and added_count > 0:
                console.print("\n[cyan]Scraping jobs from new companies...[/cyan]")
                console.print("[dim]Note: Scraping is not yet implemented for aggregator-discovered companies[/dim]")

    asyncio.run(run_company_discovery())
    console.print("\n[green]✅ Company discovery completed![/green]")


if __name__ == "__main__":
    app()
