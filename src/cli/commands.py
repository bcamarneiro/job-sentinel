"""CLI commands for Job Intelligence System."""

import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.config import settings
from src.database import Company, JobPosting, MatchScore, get_db, init_db
from src.matchers import SimpleMatcher
from src.scrapers import GreenhouseScraper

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
def match(
    min_score: float = typer.Option(
        settings.min_match_score, "--min-score", "-m", help="Minimum match score"
    ),
    limit: int = typer.Option(50, "--limit", "-l", help="Maximum jobs to process"),
):
    """Match jobs against your profile and calculate scores."""
    console.print("[cyan]Matching jobs against your profile...[/cyan]")

    matcher = SimpleMatcher()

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
        for job in jobs:
            match_result = matcher.match_job(job)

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


if __name__ == "__main__":
    app()
