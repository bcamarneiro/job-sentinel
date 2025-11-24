#!/bin/bash
# Quick setup script for Job Intelligence System

set -e

echo "🚀 Job Intelligence System - Setup"
echo "=================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "✓ Found Python $python_version"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo ""
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
echo "✓ Dependencies installed"

# Initialize database
echo ""
echo "Initializing database..."
python -m src.cli init
echo "✓ Database initialized"

# Initialize profile
echo ""
echo "Initializing user profile..."
python scripts/init_profile.py
echo "✓ Profile initialized"

# Show stats
echo ""
echo "Setup complete! Here's your system status:"
echo ""
python -m src.cli stats

echo ""
echo "🎉 Setup complete!"
echo ""
echo "To activate the virtual environment in future sessions:"
echo "  source venv/bin/activate"
echo ""
echo "To get started, try:"
echo "  python -m src.cli scrape \"Company Name\" \"greenhouse-board-id\""
echo "  python -m src.cli match"
echo "  python -m src.cli list"
echo ""
echo "For help:"
echo "  python -m src.cli --help"
