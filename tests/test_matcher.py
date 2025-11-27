"""Tests for job matching algorithm."""

import pytest
from src.infrastructure.database.models import JobPosting, Company
from src.infrastructure.llm.matchers.simple_matcher import SimpleMatcher


@pytest.fixture
def sample_job():
    """Create a sample job posting for testing."""
    company = Company(
        id=1,
        name="Test Company",
        domain="test.com"
    )

    return JobPosting(
        id=1,
        company_id=1,
        title="Senior Frontend Developer",
        url="https://test.com/jobs/1",
        source="test",
        description="We are looking for a Senior Frontend Developer with React and TypeScript experience.",
        requirements="5+ years of React, TypeScript, and modern frontend development",
        location="Remote",
        remote_policy="remote",
        company=company
    )


def test_matcher_basic_match(sample_job):
    """Test basic matching functionality."""
    matcher = SimpleMatcher()
    result = matcher.match_job(sample_job)

    assert result.score >= 0
    assert result.score <= 100
    assert result.reasoning is not None
    assert result.skills_match >= 0


def test_matcher_remote_job(sample_job):
    """Test that remote jobs score well."""
    matcher = SimpleMatcher()
    result = matcher.match_job(sample_job)

    # Remote job should have high location match
    assert result.location_match >= 80


def test_matcher_dealbreakers():
    """Test that dealbreaker keywords result in zero score."""
    company = Company(id=1, name="Test", domain="test.com")

    job = JobPosting(
        id=1,
        company_id=1,
        title="Full Stack Java Developer",
        url="https://test.com/jobs/2",
        source="test",
        description="Looking for Java backend developer",
        requirements="Java, Spring Boot",
        company=company
    )

    matcher = SimpleMatcher()
    result = matcher.match_job(job)

    # Should score 0 due to "Java backend" dealbreaker
    assert result.score == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
