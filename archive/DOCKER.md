# Docker Setup

Job Sentinel provides a complete Docker-based development and deployment environment with Ollama, Playwright, and all dependencies pre-configured.

## Quick Start

### Prerequisites

- **Docker Desktop** (or Docker Engine + Docker Compose)
  - [Install Docker Desktop](https://www.docker.com/products/docker-desktop/)
- **OpenAI API Key** (for LLM features)

### Start Everything

```bash
# 1. Set your OpenAI API key
echo "OPENAI_API_KEY=sk-..." > .env

# 2. Start all services
docker compose up -d

# 3. (First time only) Pull Ollama models
docker compose --profile setup run ollama-setup

# 4. Access the application
open http://localhost:8501
```

That's it! The application is now running with:
- **Streamlit UI** on `http://localhost:8501`
- **Ollama LLM** on `http://localhost:11434`
- **SQLite Database** in `./data/job_sentinel.db`
- **Logs** in `./data/job_intelligence.log`

## Services

### 1. **Ollama** (LLM Service)

Runs the Ollama server for local LLM inference.

**Image:** `ollama/ollama:latest`
**Port:** `11434`
**Volume:** `ollama_data` (persists downloaded models)
**Health Check:** Polls `http://localhost:11434/` every 10s

**Models:**
- `llama3.1:8b` - Primary matching model

### 2. **App** (Job Sentinel)

The main application with Streamlit UI, scraping, and matching logic.

**Image:** Built from [Dockerfile](../Dockerfile)
**Port:** `8501` (Streamlit UI)
**Volumes:**
- `./data` - Database and logs (persisted on host)
- `./src` - Live code updates during development

**Dependencies:** Waits for Ollama health check to pass

### 3. **Ollama-setup** (One-time)

Downloads required Ollama models on first run.

**Usage:** `docker compose --profile setup run ollama-setup`
**Profile:** `setup` (doesn't start automatically)

## Common Tasks

### Start Services

```bash
# Start all services in background
docker compose up -d

# Start and view logs
docker compose up

# Start specific service
docker compose up -d ollama
```

### Stop Services

```bash
# Stop all services
docker compose down

# Stop and remove volumes (deletes Ollama models)
docker compose down -v
```

### View Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f app
docker compose logs -f ollama

# Last 100 lines
docker compose logs --tail=100 app
```

### Restart Services

```bash
# Restart all
docker compose restart

# Restart specific service
docker compose restart app
```

### Rebuild After Code Changes

```bash
# Rebuild and restart
docker compose up -d --build
```

### Run CLI Commands

```bash
# Run discovery
docker compose exec app python -m src.cli.commands discover

# Run scraping
docker compose exec app python -m src.cli.commands scrape

# Run matching
docker compose exec app python -m src.cli.commands match

# Open shell
docker compose exec app /bin/bash
```

### Database Migrations

```bash
# Run migrations
docker compose exec app alembic upgrade head

# Create new migration
docker compose exec app alembic revision --autogenerate -m "description"
```

## Development Workflow

### Live Code Updates

Changes to `./src` are immediately reflected in the container:

```bash
# Edit code locally
vim src/application/scraping/orchestrator.py

# Restart app to pick up changes
docker compose restart app

# View logs
docker compose logs -f app
```

### Running Tests

```bash
# Run all tests
docker compose exec app pytest tests/ -v

# Run specific test file
docker compose exec app pytest tests/test_scraping.py -v

# Run with coverage
docker compose exec app pytest tests/ --cov=src
```

### Debugging

```bash
# Open Python shell in container
docker compose exec app python

# Check environment variables
docker compose exec app env | grep -i ollama

# Check Ollama connectivity
docker compose exec app curl http://ollama:11434/
```

## Environment Variables

Configure via `.env` file:

```bash
# Required
OPENAI_API_KEY=sk-...

# Optional (with defaults)
LOG_LEVEL=INFO
DATABASE_URL=sqlite:///./data/job_sentinel.db
OLLAMA_BASE_URL=http://ollama:11434
```

## Volumes

### Persisted Data

**`ollama_data`** (Docker volume)
- Stores downloaded Ollama models
- Persists across container restarts
- Located in Docker's storage area

**`./data`** (Host bind mount)
- SQLite database: `job_sentinel.db`
- Logs: `job_intelligence.log`
- Accessible from host machine

### Temporary Data

**`./src`** (Development bind mount)
- Live code updates
- Not copied into image during build
- For development only

## Networking

All services are on the same Docker network (`job-sentinel_default`):

- **App → Ollama**: `http://ollama:11434`
- **Host → Streamlit**: `http://localhost:8501`
- **Host → Ollama**: `http://localhost:11434`

## Production Deployment

### Build Production Image

```bash
# Build optimized image
docker build -t job-sentinel:latest .

# Push to registry (example)
docker tag job-sentinel:latest myregistry/job-sentinel:latest
docker push myregistry/job-sentinel:latest
```

### Production Compose

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'

services:
  ollama:
    image: ollama/ollama:latest
    restart: always
    volumes:
      - ollama_data:/root/.ollama
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11434/"]
      interval: 30s
      timeout: 10s
      retries: 3

  app:
    image: job-sentinel:latest
    restart: always
    ports:
      - "80:8501"
    volumes:
      - ./data:/app/data
    environment:
      - OLLAMA_BASE_URL=http://ollama:11434
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - LOG_LEVEL=WARNING
    depends_on:
      ollama:
        condition: service_healthy

volumes:
  ollama_data:
```

Run with:
```bash
docker compose -f docker-compose.prod.yml up -d
```

## Troubleshooting

### Ollama Not Starting

**Error:** `ollama: connection refused`

**Fix:**
```bash
# Check Ollama health
docker compose ps ollama

# View Ollama logs
docker compose logs ollama

# Restart Ollama
docker compose restart ollama
```

### Models Not Downloaded

**Error:** `model 'llama3.1:8b' not found`

**Fix:**
```bash
# Run setup to download models
docker compose --profile setup run ollama-setup

# Verify models
docker compose exec ollama ollama list
```

### App Can't Connect to Ollama

**Error:** `failed to connect to http://ollama:11434`

**Fix:**
```bash
# Check network
docker compose exec app ping ollama

# Check Ollama health
docker compose exec app curl http://ollama:11434/

# Ensure depends_on is working
docker compose down && docker compose up -d
```

### Port Already in Use

**Error:** `port 8501 is already allocated`

**Fix:**
```bash
# Find process using port
lsof -i :8501

# Kill it or change port in docker-compose.yml
ports:
  - "8502:8501"  # Use different host port
```

### Database Permission Issues

**Error:** `unable to open database file`

**Fix:**
```bash
# Ensure data directory exists
mkdir -p data

# Fix permissions
chmod 755 data
```

### Out of Disk Space

**Error:** `no space left on device`

**Fix:**
```bash
# Clean up Docker
docker system prune -a

# Remove unused volumes
docker volume prune

# Check disk usage
docker system df
```

## Performance

### Resource Usage

**Default limits:**
- Ollama: No limit (uses available resources)
- App: No limit

**Add limits in docker-compose.yml:**
```yaml
services:
  ollama:
    deploy:
      resources:
        limits:
          memory: 8G
          cpus: '4'
        reservations:
          memory: 4G
          cpus: '2'
```

### Optimization Tips

1. **Use Docker BuildKit**: Faster builds
   ```bash
   DOCKER_BUILDKIT=1 docker compose build
   ```

2. **Layer caching**: Separate dependency install from code copy
   - Already done in Dockerfile

3. **Multi-stage builds**: Reduce image size
   - Consider adding for production

4. **Volume mounts**: Fast for development
   - Already configured for `./src` and `./data`

## Security

### Best Practices

1. **Never commit `.env`**: Already in `.gitignore`
2. **Use secrets for production**:
   ```bash
   docker secret create openai_key -
   ```
3. **Run as non-root**: Add to Dockerfile:
   ```dockerfile
   RUN useradd -m appuser
   USER appuser
   ```
4. **Scan images**:
   ```bash
   docker scan job-sentinel:latest
   ```

## Alternatives to Docker Compose

### Docker Run

```bash
# Start Ollama
docker run -d --name ollama \
  -p 11434:11434 \
  -v ollama_data:/root/.ollama \
  ollama/ollama:latest

# Pull models
docker exec ollama ollama pull llama3.1:8b

# Start app
docker run -d --name app \
  -p 8501:8501 \
  -v $(pwd)/data:/app/data \
  -e OLLAMA_BASE_URL=http://ollama:11434 \
  -e OPENAI_API_KEY=sk-... \
  --link ollama \
  job-sentinel:latest
```

### Kubernetes

For production Kubernetes deployment, see [docs/KUBERNETES.md](KUBERNETES.md) (coming soon).

## FAQ

**Q: Can I use a different LLM provider?**
A: Yes, set `OLLAMA_BASE_URL` to any OpenAI-compatible endpoint.

**Q: How do I upgrade Ollama?**
A: `docker compose pull ollama && docker compose up -d ollama`

**Q: Can I run without Ollama?**
A: Yes, set `OPENAI_API_KEY` and the app will use OpenAI instead.

**Q: How much disk space do I need?**
A: ~10GB for Ollama models, ~1GB for app, ~500MB for data.

**Q: Can I run this on Windows?**
A: Yes, Docker Desktop works on Windows 10/11 with WSL2.

**Q: How do I backup data?**
A: `docker compose down && cp -r data data.backup`
