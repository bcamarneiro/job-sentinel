"""Tests for job description parser."""

import pytest
from src.infrastructure.parsers.simple_parser import SimpleParser


@pytest.fixture
def parser():
    """Create a parser instance."""
    return SimpleParser()


def test_extract_tech_stack(parser):
    """Test tech stack extraction."""
    text = "We use React, TypeScript, and Node.js in our frontend team."
    tech = parser.extract_tech_stack(text)

    assert "react" in tech
    assert "typescript" in tech
    assert "node.js" in tech


def test_extract_seniority(parser):
    """Test seniority level extraction."""
    title = "Senior Frontend Developer"
    description = "Looking for a senior engineer"

    seniority = parser.extract_seniority(title, description)
    assert seniority == "senior"


def test_is_remote_friendly(parser):
    """Test remote detection."""
    remote_text = "This is a fully remote position"
    onsite_text = "This is an onsite position in our San Francisco office"

    assert parser.is_remote_friendly(remote_text) is True
    assert parser.is_remote_friendly(onsite_text) is False


def test_extract_experience_years(parser):
    """Test experience extraction."""
    text = "We require 5+ years of experience in frontend development"
    years = parser.extract_experience_years(text)

    assert years == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
