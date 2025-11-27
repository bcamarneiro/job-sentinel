#!/usr/bin/env python3
"""Test the parallel matching implementation."""

import logging
from src.infrastructure.database import get_session
from src.application.matching.service import MatchingService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_matching():
    """Test matching with progress callback."""
    print("=" * 80)
    print("Testing parallel matching implementation")
    print("=" * 80)

    with get_session() as db:
        matching_service = MatchingService(db)

        # Progress tracking
        progress_data = {'current': 0, 'total': 0, 'matched': 0}

        def progress_callback(current, total, job_title, matched, score):
            """Track progress."""
            progress_data['current'] = current
            progress_data['total'] = total
            if matched:
                progress_data['matched'] += 1

            print(f"Progress: {current}/{total} - {job_title[:40]:40s} - "
                  f"matched={matched}, score={score:.0f}")

        print("\nStarting matching (limit=10, batch_size=3)...\n")

        matched_count = matching_service.match_unmatched_jobs(
            limit=10,
            progress_callback=progress_callback,
            batch_size=3
        )

        print("\n" + "=" * 80)
        print(f"✅ Matching complete!")
        print(f"   Total processed: {progress_data['current']}")
        print(f"   Jobs matched: {matched_count}")
        print("=" * 80)

if __name__ == "__main__":
    test_matching()
