"""CLI commands for Job Intelligence System."""

import asyncio
import logging
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.table import Table
from sqlalchemy import func

from src.config import settings
from src.infrastructure.database import Company, JobPosting, MatchScore, get_db, get_session, init_db
from src.infrastructure.llm.matchers import MatcherService
from src.infrastructure.scrapers import (
    BambooHRScraper,
    GenericPlaywrightScraper,
    GreenhouseScraper,
    LeverScraper,
    RemoteOKScraper,
    WeWorkRemotelyScraper,
    WorkableScraper,
)
from src.services import CompanyService, JobService, MatchingService, ScraperService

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
        from src.infrastructure.database.session import engine
        from src.infrastructure.database.models import Base

        console.print("[yellow]Dropping all tables...[/yellow]")
        Base.metadata.drop_all(bind=engine)

    console.print("[green]Initializing database...[/green]")
    init_db()
    console.print("[green]✓ Database initialized successfully[/green]")


@app.command()
def scrape(
    company_name: str = typer.Argument(..., help="Company name to scrape"),
    company_domain: str = typer.Argument(..., help="Company domain or board ID"),
    source: str = typer.Option("greenhouse", "--source", "-s", help="Job board source"),
):
    """Scrape jobs for a specific company."""
    console.print(f"[cyan]Scraping jobs for {company_name} from {source}...[/cyan]")

    try:
        with get_session() as db:
            # Initialize services
            company_service = CompanyService(db)
            job_service = JobService(db)
            scraper_service = ScraperService(db)

            # Get or create company
            company, was_created = company_service.add_or_update_company(
                name=company_name,
                domain=company_domain,
            )

            if was_created:
                console.print(f"[green]Added company: {company_name}[/green]")
            else:
                console.print(f"[dim]Company exists: {company_name}[/dim]")

            # Scrape jobs
            jobs = scraper_service.scrape_company(company_name, source, company_domain)
            console.print(f"[green]Found {len(jobs)} jobs[/green]")

            # Save to database
            saved_count = job_service.add_jobs(jobs, company.id)
            console.print(f"[green]✓ Saved {saved_count} new jobs to database[/green]")

    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        logger.exception("Error in scrape command")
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
        from src.infrastructure.llm.agents.discovery import CompanyDiscoveryAgent
        from src.infrastructure.llm.agents.finder import CompanyFinderAgent
        from src.infrastructure.llm.agents.state import AgentState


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

            with get_session() as db:
                # Initialize services
                company_service = CompanyService(db)
                job_service = JobService(db)
                scraper_service = ScraperService(db)

                added_count = 0
                updated_count = 0
                scrape_count = 0

                for comp_data in enriched:
                    company_name = comp_data.get("name")
                    domain = comp_data.get("domain")
                    careers_url = comp_data.get("careers_url")

                    if not company_name:
                        continue

                    # Add or update company using service
                    company, was_created = company_service.add_or_update_company(
                        name=company_name,
                        domain=domain,
                        website=careers_url,
                    )

                    if was_created:
                        added_count += 1
                        console.print(f"  [green]✓ Added: {company_name}[/green]")
                    else:
                        console.print(f"  [yellow]Already in DB: {company_name}[/yellow]")
                        if careers_url and not company.website:
                            company = company_service.update_company(company, website=careers_url)
                            updated_count += 1
                            console.print(f"    Updated careers URL")

                    # Check if we should scrape
                    if scrape and careers_url:
                        should_scrape = False

                        if not company.last_scraped_at:
                            should_scrape = True
                            console.print("    [cyan]Never scraped, scraping now...[/cyan]")
                        else:
                            next_scrape = company.last_scraped_at + timedelta(days=company.scrape_frequency_days)
                            if datetime.now() >= next_scrape:
                                should_scrape = True
                                console.print(f"    [cyan]Last scraped {company.last_scraped_at.date()}, scraping now...[/cyan]")
                            else:
                                console.print(f"    [dim]Last scraped {company.last_scraped_at.date()}, skipping[/dim]")

                        if should_scrape:
                            # Detect job board type
                            job_board_type = comp_data.get("job_board_type", "unknown")

                            # Extract board identifier from URL
                            board_id = scraper_service.extract_board_identifier(careers_url, job_board_type)

                            if job_board_type in ["greenhouse", "lever", "workable", "bamboohr"] and board_id:
                                try:
                                    # Use scraper service
                                    jobs = scraper_service.scrape_company(company_name, job_board_type, board_id)

                                    # Save jobs using job service
                                    saved = job_service.add_jobs(jobs, company.id)

                                    # Update last scraped time
                                    company.last_scraped_at = datetime.now()
                                    db.flush()

                                    console.print(f"    [green]✓ Scraped {saved} new jobs[/green]")
                                    scrape_count += saved
                                except Exception as e:
                                    console.print(f"    [red]Scrape failed: {e}[/red]")
                            elif job_board_type in ["custom", "unknown"]:
                                try:
                                    console.print(f"    [yellow]Using generic scraper for {job_board_type} job board[/yellow]")

                                    # Run sync Playwright scraper in a thread
                                    def run_generic_scraper(comp_name=company_name, url=careers_url):
                                        with GenericPlaywrightScraper() as scraper:
                                            return scraper.scrape_company(comp_name, url)

                                    jobs = await asyncio.to_thread(run_generic_scraper)

                                    # Save jobs using job service
                                    saved = job_service.add_jobs(jobs, company.id)

                                    # Update last scraped time
                                    company.last_scraped_at = datetime.now()
                                    db.flush()

                                    console.print(f"    [green]✓ Scraped {saved} new jobs[/green]")
                                    scrape_count += saved
                                except Exception as e:
                                    console.print(f"    [red]Generic scraper failed: {e}[/red]")
                            else:
                                console.print(f"    [yellow]Job board type '{job_board_type}' not supported yet[/yellow]")

            console.print(f"\n[green]✓ Added {added_count} companies, updated {updated_count}[/green]")
            if scrape:
                console.print(f"[green]✓ Scraped {scrape_count} new jobs[/green]")

            # Step 4: Match jobs if requested
            if match_jobs and scrape_count > 0:
                console.print("\n[cyan]Step 4: Matching jobs...[/cyan]")

                # Initialize matching service
                matching_service = MatchingService(db)

                # Match all unmatched jobs
                matched_count = matching_service.match_unmatched_jobs(limit=100)

                if matched_count > 0:
                    console.print(f"\n[green]✓ Found {matched_count} good matches[/green]")
                else:
                    console.print(f"\n[yellow]No jobs matched above threshold[/yellow]")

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
):
    """Match jobs against your profile using LLM-powered matching.

    Uses LLM-powered multi-agent matcher (requires Ollama running).
    """
    console.print("[cyan]Matching jobs against your profile using LLM...[/cyan]")

    # Initialize matcher service
    matcher_service = MatcherService()
    matcher_info = matcher_service.get_matcher_info()

    console.print("[yellow]Using LLM matcher[/yellow]")
    console.print(f"[yellow]  Parser: {matcher_info['parser_model']}[/yellow]")
    console.print(f"[yellow]  Matcher: {matcher_info['matcher_model']}[/yellow]")

    with get_session() as db:
        # Initialize job service
        job_service = JobService(db)

        # Get unmatched jobs
        jobs = job_service.get_unmatched_jobs(limit=limit)

        if not jobs:
            console.print("[yellow]No new jobs to match[/yellow]")
            return

        console.print(f"[cyan]Processing {len(jobs)} jobs...[/cyan]")

        matched_count = 0

        # LLM matching requires async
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

        asyncio.run(match_jobs_async())

        db.commit()
        console.print(f"[green]✓ Matched {matched_count} jobs above {min_score} score[/green]")


@app.command(name="list")
def list_jobs(
    min_score: float = typer.Option(
        settings.min_match_score, "--min-score", "-m", help="Minimum match score"
    ),
    limit: int = typer.Option(20, "--limit", "-l", help="Maximum results to show"),
    company: Optional[str] = typer.Option(None, "--company", "-c", help="Filter by company"),
):
    """List matched jobs."""
    with get_session() as db:
        # Initialize job service
        job_service = JobService(db)

        # Get matched jobs
        results = job_service.get_matched_jobs(
            min_score=min_score,
            company_name=company,
            limit=limit
        )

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

        for job, match, company in results:
            table.add_row(
                f"{match.score:.0f}",
                company.name,
                job.title[:50],
                job.location or "N/A",
                job.remote_policy or "unknown",
            )

        console.print(table)


@app.command()
def show(job_id: int = typer.Argument(..., help="Job ID to show")):
    """Show detailed information about a job."""
    with get_session() as db:
        # Initialize job service
        job_service = JobService(db)

        # Get job by ID
        job = job_service.get_job_by_id(job_id)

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

    with get_session() as db:
        # Initialize job service
        job_service = JobService(db)

        # Get matched jobs (no limit for export)
        results = job_service.get_matched_jobs(
            min_score=min_score,
            limit=None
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

            for job, match, company in results:
                writer.writerow([
                    f"{match.score:.1f}",
                    company.name,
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
    with get_session() as db:
        # Initialize services
        company_service = CompanyService(db)
        job_service = JobService(db)
        matching_service = MatchingService(db)

        # Get stats from services
        company_stats = company_service.get_company_stats()
        job_stats = job_service.get_job_stats()
        match_stats = matching_service.get_match_stats()

        console.print("\n[bold cyan]Job Intelligence System Statistics[/bold cyan]\n")
        console.print(f"[green]Companies tracked:[/green] {company_stats['total_companies']}")
        console.print(f"[green]Total jobs:[/green] {job_stats['total_jobs']}")
        console.print(f"[green]Active jobs:[/green] {job_stats['active_jobs']}")
        console.print(f"[green]Matched jobs:[/green] {match_stats['total_matches']}")
        console.print(f"[yellow]High-priority matches (≥{settings.high_priority_threshold}):[/yellow] {match_stats['high_priority_matches']}\n")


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
        from src.infrastructure.llm.agents.finder import CompanyFinderAgent
        from src.infrastructure.llm.agents.state import AgentState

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

        with get_session() as db:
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


@app.command()
def search_companies(
    keywords: Optional[List[str]] = typer.Option(
        None, "--keyword", "-k", help="Tech skills/keywords (e.g. React, TypeScript)"
    ),
    use_profile: bool = typer.Option(
        True, "--profile/--no-profile", help="Use skills from user profile"
    ),
    limit: int = typer.Option(50, "--limit", "-l", help="Maximum companies to discover"),
    add_to_db: bool = typer.Option(
        True, "--add/--no-add", help="Add discovered companies to database"
    ),
):
    """Search for companies hiring using Brave Search API.

    Example:
        job-sentinel search-companies --keyword React --keyword TypeScript
        job-sentinel search-companies --profile --limit 100

    This command:
    1. Uses Brave Search to find companies hiring for specific tech stacks
    2. Extracts company names and job board identifiers from URLs
    3. Optionally adds discovered companies to database
    """
    from src.infrastructure.database.models import UserProfile
    from src.application.discovery.service import CompanyDiscoveryService

    console.print("[cyan]🔍 Searching for companies hiring...[/cyan]\n")

    try:
        with get_session() as db:
            discovery_service = CompanyDiscoveryService(db)

            # Get keywords from profile or command line
            search_keywords = keywords or []

            if use_profile:
                console.print("[dim]Loading skills from user profile...[/dim]")
                user_profile = db.query(UserProfile).first()

                if user_profile:
                    skills_data = user_profile.skills or {}
                    technical_skills = skills_data.get("technical", [])
                    preferred_tech = skills_data.get("preferred", [])
                    profile_keywords = list(set(technical_skills + preferred_tech))

                    if profile_keywords:
                        search_keywords.extend(profile_keywords)
                        console.print(
                            f"[green]✓ Using {len(profile_keywords)} skills from profile[/green]"
                        )
                    else:
                        console.print(
                            "[yellow]⚠ No skills found in profile, using defaults[/yellow]"
                        )
                        search_keywords = ["React", "TypeScript", "Python"]
                else:
                    console.print(
                        "[yellow]⚠ No user profile found, using default keywords[/yellow]"
                    )
                    search_keywords = ["React", "TypeScript", "Python"]

            if not search_keywords:
                console.print(
                    "[red]Error: No keywords provided. Use --keyword or --profile[/red]"
                )
                raise typer.Exit(1)

            console.print(f"[cyan]Searching for: {', '.join(search_keywords[:5])}...[/cyan]\n")

            # Note: Brave Search integration requires MCP
            # For now, show what queries would be run
            console.print("[yellow]📋 Search queries that would be executed:[/yellow]")

            queries = discovery_service._build_search_queries(
                keywords=search_keywords, locations=["Remote"]
            )

            for i, query in enumerate(queries, 1):
                console.print(f"  {i}. {query}")

            console.print(
                "\n[yellow]⚠ Brave Search API integration requires running this command via MCP[/yellow]"
            )
            console.print(
                "[dim]The search queries above would find companies hiring on Greenhouse, Lever, etc.[/dim]"
            )

            # Test URL extraction functionality
            console.print("\n[cyan]Testing URL extraction with sample URLs...[/cyan]")

            sample_urls = [
                "https://boards.greenhouse.io/anthropic",
                "https://jobs.lever.co/gitlab",
                "https://apply.workable.com/stripe/",
                "https://coinbase.greenhouse.io/",
                "https://netflix.bamboohr.com/jobs/",
            ]

            table = Table(title="Company Extraction Test")
            table.add_column("URL", style="cyan")
            table.add_column("Company", style="green")
            table.add_column("Board Type", style="yellow")
            table.add_column("Identifier", style="magenta")

            for url in sample_urls:
                company_info = discovery_service.extract_company_from_url(url)
                if company_info:
                    table.add_row(
                        url,
                        company_info["name"],
                        company_info["board_type"],
                        company_info["identifier"],
                    )

            console.print(table)

            console.print(
                "\n[green]✅ Discovery service is ready! Run with MCP to search and add companies.[/green]"
            )

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        logger.exception("Error in search-companies command")
        raise typer.Exit(1)


@app.command()
def heal_urls(
    max_companies: int = typer.Option(10, "--max", "-m", help="Maximum companies to heal"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be healed without making changes"),
    filter_error_type: Optional[str] = typer.Option(None, "--error-type", "-e", help="Filter by specific error type"),
):
    """Attempt to heal broken company URLs by validating and finding correct ones.

    This command:
    1. Finds companies with URL errors (404, connection errors, etc.)
    2. Tries common URL patterns (e.g., /careers, /jobs)
    3. Validates that pages are actually job boards
    4. Updates companies with working URLs

    Example:
        python -m src.cli.commands heal-urls --max 10
        python -m src.cli.commands heal-urls --error-type http_404 --dry-run
    """
    from src.application.discovery.url_healing import URLHealingService

    console.print("[bold cyan]🔧 URL Healing Service[/bold cyan]\n")

    try:
        with get_session() as db:
            # Find companies that need URL fixing
            query = db.query(Company).filter(Company.needs_url_fix == True)

            if filter_error_type:
                query = query.filter(Company.error_type == filter_error_type)

            companies_to_heal = query.limit(max_companies).all()

            if not companies_to_heal:
                console.print("[yellow]No companies found that need URL healing.[/yellow]")
                if filter_error_type:
                    console.print(f"[dim]Filtered by error type: {filter_error_type}[/dim]")
                return

            console.print(f"[cyan]Found {len(companies_to_heal)} companies with broken URLs[/cyan]\n")

            # Show companies that will be healed
            table = Table(title="Companies Requiring URL Healing")
            table.add_column("Company", style="cyan")
            table.add_column("Domain", style="yellow")
            table.add_column("Error Type", style="red")
            table.add_column("Last Error", style="dim", max_width=50)

            for company in companies_to_heal:
                table.add_row(
                    company.name,
                    company.domain or "N/A",
                    company.error_type or "unknown",
                    company.last_error[:50] if company.last_error else "N/A"
                )

            console.print(table)
            console.print()

            if dry_run:
                console.print("[yellow]🔍 Dry run mode - no changes will be made[/yellow]")
                console.print("[dim]Run without --dry-run to actually heal URLs[/dim]")
                return

            # Confirm before healing
            if not typer.confirm("Proceed with healing these company URLs?"):
                console.print("[yellow]Cancelled[/yellow]")
                return

            # Heal URLs
            healing_service = URLHealingService(db, brave_search_enabled=False)

            console.print("\n[cyan]Attempting to heal URLs...[/cyan]\n")

            with console.status("[bold green]Healing URLs...") as status:
                results = healing_service.batch_heal_companies(companies_to_heal, max_companies)

            # Show results
            console.print("\n[bold]Results:[/bold]")
            console.print(f"  Attempted: {results['attempted']}")
            console.print(f"  [green]✓ Healed: {results['healed']}[/green]")
            console.print(f"  [red]✗ Failed: {results['failed']}[/red]")

            if results['healed_companies']:
                console.print("\n[green]Successfully healed:[/green]")
                for company_name in results['healed_companies']:
                    console.print(f"  ✓ {company_name}")

            if results['failed_companies']:
                console.print("\n[red]Failed to heal:[/red]")
                for company_name in results['failed_companies']:
                    console.print(f"  ✗ {company_name}")

            # Commit changes
            if results['healed'] > 0:
                db.commit()
                console.print("\n[green]✅ Changes committed to database[/green]")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        logger.exception("Error in heal-urls command")
        raise typer.Exit(1)


@app.command()
def configure_boards(
    max_companies: int = typer.Option(20, "--max", "-m", help="Maximum companies to configure"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be configured without making changes"),
    force: bool = typer.Option(False, "--force", help="Reconfigure companies that already have board configuration"),
):
    """Auto-detect and configure job board type and identifier for companies.

    This command helps populate board_type and board_identifier for companies
    that are missing this configuration, making them scrapable.

    The command will:
    1. Find companies without board configuration
    2. Try to detect board type from URLs (Greenhouse, Lever, Workable, BambooHR)
    3. Extract board identifiers (company slugs)
    4. Try common URL patterns if direct detection fails
    5. Update companies with working configurations

    Example:
        python -m src.cli.commands configure-boards --max 20
        python -m src.cli.commands configure-boards --dry-run
        python -m src.cli.commands configure-boards --force --max 5
    """
    from src.application.scraping.board_detection import BoardDetectionService

    console.print("[bold cyan]🎯 Board Configuration Service[/bold cyan]\n")

    try:
        with get_session() as db:
            # Find companies that need configuration
            if force:
                query = db.query(Company)
                console.print("[yellow]Force mode: Reconfiguring all companies[/yellow]\n")
            else:
                query = db.query(Company).filter(
                    (Company.board_type == None) | (Company.board_identifier == None)
                )

            companies_to_configure = query.limit(max_companies).all()

            if not companies_to_configure:
                console.print("[yellow]No companies found that need board configuration.[/yellow]")
                return

            console.print(f"[cyan]Found {len(companies_to_configure)} companies without board configuration[/cyan]\n")

            # Show preview
            if dry_run:
                console.print("[yellow]DRY RUN - No changes will be made[/yellow]\n")

            # Display companies to configure
            console.print("[bold]Companies to configure:[/bold]")
            for company in companies_to_configure:
                console.print(f"  • {company.name} (domain: {company.domain or 'N/A'})")
            console.print()

            if dry_run:
                console.print("[dim]Run without --dry-run to apply changes[/dim]")
                return

            # Initialize service
            service = BoardDetectionService(db)

            # Configure companies
            console.print("[bold]Configuring companies...[/bold]\n")
            results = service.batch_configure_companies(
                companies_to_configure, max_attempts=max_companies
            )

            # Display results
            console.print(f"\n[bold cyan]📊 Configuration Results:[/bold cyan]")
            console.print(f"  Total attempted: {results['attempted']}")
            console.print(f"  [green]✓ Configured: {results['configured']}[/green]")
            console.print(f"  [red]✗ Failed: {results['failed']}[/red]")

            if results['configured'] > 0:
                console.print("\n[bold green]Successfully configured:[/bold green]")
                for company_info in results['configured_companies']:
                    console.print(f"  ✓ {company_info}")

            if results['failed'] > 0:
                console.print("\n[bold red]Failed to configure:[/bold red]")
                for company_info in results['failed_companies']:
                    console.print(f"  ✗ {company_info}")

            # Commit changes
            if results['configured'] > 0:
                db.commit()
                console.print("\n[green]✅ Changes committed to database[/green]")

                # Show next steps
                console.print("\n[bold cyan]Next steps:[/bold cyan]")
                console.print("  1. Run 'python -m src.cli.commands list' to verify configurations")
                console.print("  2. Use the web UI to start scraping configured companies")
                console.print("  3. Run configure-boards again to process more companies")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        logger.exception("Error in configure-boards command")
        raise typer.Exit(1)


@app.command()
def ats_stats(
    limit: int = typer.Option(10, "--limit", "-n", help="Number of top platforms to show"),
):
    """Show statistics on detected ATS platforms (both supported and unsupported)."""
    try:
        with get_session() as db:
            from collections import Counter
            import re

            # Get unsupported platform detections from last_error field
            companies_with_detection = db.query(Company).filter(
                Company.last_error.isnot(None),
                Company.last_error.contains("[UNSUPPORTED_ATS:")
            ).all()

            # Count platforms
            platform_counts = Counter()
            company_examples = {}

            for company in companies_with_detection:
                # Extract platform name from last_error using regex
                match = re.search(r'\[UNSUPPORTED_ATS:(\w+)\]', company.last_error)
                if match:
                    platform_name = match.group(1)
                    platform_counts[platform_name] += 1

                    # Store first example company for each platform
                    if platform_name not in company_examples:
                        company_examples[platform_name] = company.name

            # Also show supported platforms in use
            supported_platforms = db.query(Company.board_type, func.count(Company.id)).filter(
                Company.board_type.isnot(None),
                Company.board_type != "generic"
            ).group_by(Company.board_type).all()

            # Display results
            console.print("\n[bold cyan]📊 ATS Platform Statistics (Last 30 Days)[/bold cyan]\n")

            # Supported platforms table
            if supported_platforms:
                console.print("[bold green]✓ Supported Platforms:[/bold green]")
                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Platform", style="cyan", width=20)
                table.add_column("Companies Using", justify="right", style="green")

                for platform, count in sorted(supported_platforms, key=lambda x: x[1], reverse=True):
                    table.add_row(platform, str(count))

                console.print(table)
                console.print()

            # Unsupported platforms table
            if platform_counts:
                console.print("[bold yellow]⚠ Unsupported Platforms Detected:[/bold yellow]")
                console.print("[dim](These companies are using LLM scraper as fallback)[/dim]\n")

                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Platform", style="yellow", width=20)
                table.add_column("Detections", justify="right", style="cyan")
                table.add_column("Example Company", style="dim")

                for platform, count in platform_counts.most_common(limit):
                    example = company_examples.get(platform, "")
                    table.add_row(platform, str(count), example)

                console.print(table)

                # Summary
                total_unsupported = sum(platform_counts.values())
                unique_platforms = len(platform_counts)
                console.print(f"\n[bold]Total unsupported detections:[/bold] {total_unsupported}")
                console.print(f"[bold]Unique unsupported platforms:[/bold] {unique_platforms}")

                # Recommendations
                if platform_counts:
                    top_platform = platform_counts.most_common(1)[0]
                    console.print(f"\n[bold cyan]💡 Recommendation:[/bold cyan]")
                    console.print(f"  Consider adding dedicated scraper for '{top_platform[0]}' ({top_platform[1]} detections)")
            else:
                console.print("[dim]No unsupported platforms detected in the last 30 days[/dim]")
                console.print("[dim]All companies are using supported scrapers[/dim]")

            # Show generic/LLM scraper usage
            generic_count = db.query(func.count(Company.id)).filter(
                Company.board_type == "generic"
            ).scalar()

            if generic_count > 0:
                console.print(f"\n[bold]Companies using LLM scraper:[/bold] {generic_count}")

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        logger.exception("Error in ats-stats command")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
