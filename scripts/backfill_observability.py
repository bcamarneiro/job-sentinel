#!/usr/bin/env python3
"""Backfill observability metrics for existing jobs and matches."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import get_session
from src.services.observability import ObservabilityService


def main():
    """Backfill observability data for all jobs and matches."""
    with get_session() as db:
        obs_service = ObservabilityService(db)

        print("🔍 Backfilling observability metrics...\n")

        # Generate job quality metrics
        print("📊 Generating job quality metrics...")
        job_count = obs_service.batch_generate_job_metrics()
        print(f"✓ Generated metrics for {job_count} jobs\n")

        # Generate matching insights
        print("🎯 Generating matching insights...")
        match_count = obs_service.batch_generate_match_insights()
        print(f"✓ Generated insights for {match_count} matches\n")

        print("✅ Observability backfill complete!")
        print(f"\nSummary:")
        print(f"  - {job_count} job quality metrics")
        print(f"  - {match_count} matching insights")


if __name__ == "__main__":
    main()
