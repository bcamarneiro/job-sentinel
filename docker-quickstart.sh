#!/bin/bash
# Quick start script for Job Sentinel Docker setup

set -e

echo "🚀 Job Sentinel Docker Quick Start"
echo "=================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Error: Docker is not installed"
    echo "Please install Docker Desktop: https://www.docker.com/products/docker-desktop/"
    exit 1
fi

# Check if Docker Compose is available
if ! docker compose version &> /dev/null; then
    echo "❌ Error: Docker Compose is not available"
    echo "Please update Docker Desktop to the latest version"
    exit 1
fi

echo "✅ Docker is installed and ready"
echo ""

# Check for .env file
if [ ! -f .env ]; then
    echo "⚠️  No .env file found"
    echo "Creating .env from .env.example..."

    if [ -f .env.example ]; then
        cp .env.example .env
        echo "✅ Created .env file"
    else
        echo "OPENAI_API_KEY=your-key-here" > .env
        echo "LOG_LEVEL=INFO" >> .env
        echo "✅ Created basic .env file"
    fi

    echo ""
    echo "⚠️  IMPORTANT: Edit .env and set your OPENAI_API_KEY"
    echo "   Example: OPENAI_API_KEY=sk-..."
    echo ""
    read -p "Press Enter to continue after setting your API key..."
fi

# Create data directory
mkdir -p data
echo "✅ Created data directory"
echo ""

# Start services
echo "🐳 Starting Docker services..."
docker compose up -d

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 5

# Check if Ollama is healthy
if docker compose ps ollama | grep -q "healthy"; then
    echo "✅ Ollama is running"
else
    echo "⚠️  Ollama is starting (this may take a minute)..."
    sleep 10
fi

# Pull Ollama models (first time only)
if [ ! -d ~/.ollama ] || [ -z "$(docker compose exec -T ollama ollama list 2>/dev/null | grep llama3.1)" ]; then
    echo ""
    echo "📥 Downloading Ollama models (first time only, ~4GB)..."
    docker compose --profile setup run --rm ollama-setup
else
    echo "✅ Ollama models already downloaded"
fi

echo ""
echo "🎉 Job Sentinel is ready!"
echo ""
echo "📍 Access points:"
echo "   Streamlit UI:  http://localhost:8501"
echo "   Ollama API:    http://localhost:11434"
echo ""
echo "📚 Next steps:"
echo "   • View logs:        docker compose logs -f app"
echo "   • Run discovery:    docker compose exec app python -m src.cli.commands discover"
echo "   • Stop services:    docker compose down"
echo ""
echo "📖 Full documentation: docs/DOCKER.md"
