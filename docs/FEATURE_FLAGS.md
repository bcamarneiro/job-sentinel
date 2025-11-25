# Feature Flags Guide

This document explains how to enable and configure Phase 2 (LLM-powered) features in Job Sentinel.

## Overview

Job Sentinel supports two matching systems:

- **Phase 1 (Default)**: Fast, keyword-based matching using regex patterns
- **Phase 2 (Optional)**: LLM-powered semantic matching using local Ollama models

Phase 2 provides more intelligent matching but requires Ollama to be installed and running locally.

## Feature Flags

### `use_llm_parsing`

Enable LLM-powered job parsing that extracts structured data from raw job postings.

**Benefits:**
- Better tech stack extraction (understands synonyms like "React.js" = "React")
- More accurate salary parsing (handles various formats)
- Semantic seniority detection (understands context)
- Confidence scores per extracted field

**Requirements:**
- Ollama running locally
- Model: `llama3.2:3b` (or configured in `.env`)

### `use_llm_matching`

Enable LLM-powered job matching that semantically evaluates job fit against your profile.

**Benefits:**
- Semantic skill matching (recognizes related skills like React → Vue)
- Identifies transferable skills
- Better reasoning and explanations
- Context-aware scoring

**Requirements:**
- Ollama running locally
- Model: `qwen2.5:7b` (or configured in `.env`)

## Configuration Methods

You can enable Phase 2 features using any of these methods (in priority order):

### 1. Profile Configuration (Recommended)

Edit `config/profile.yaml`:

```yaml
features:
  use_llm_parsing: true   # Enable LLM parser
  use_llm_matching: true  # Enable LLM matcher
```

**Pros:** Easy to toggle, version controlled, persistent
**Cons:** Requires editing config file

### 2. Environment Variables

Set in `.env` file or shell:

```bash
# In .env file
USE_LLM_PARSING=true
USE_LLM_MATCHING=true

# Or in shell
export USE_LLM_PARSING=true
export USE_LLM_MATCHING=true
```

**Pros:** Good for different environments (dev/prod)
**Cons:** Can be forgotten, not visible in code

### 3. CLI Flag (Per-Command)

Use `--use-llm` flag with match command:

```bash
# One-time Phase 2 matching
job-sentinel match --use-llm

# Combined with other options
job-sentinel match --use-llm --min-score 80 --limit 10
```

**Pros:** Easy testing without changing config
**Cons:** Only affects single command, must remember flag

## Setup Guide

### Step 1: Install Ollama

**macOS:**
```bash
brew install ollama
```

**Linux:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

**Windows:**
Download from [ollama.ai](https://ollama.ai)

### Step 2: Start Ollama Service

```bash
ollama serve
```

Or run in background:
```bash
ollama serve &
```

### Step 3: Pull Required Models

**Parser model** (lighter, faster):
```bash
ollama pull llama3.2:3b
```

**Matcher model** (more capable):
```bash
ollama pull qwen2.5:7b
```

### Step 4: Enable Features

Choose one configuration method above and enable the features.

### Step 5: Test

```bash
# Test Phase 1 (default)
job-sentinel match --limit 1

# Test Phase 2
job-sentinel match --use-llm --limit 1
```

## Model Configuration

You can customize which models to use in `.env`:

```bash
# Parser model (default: llama3.2:3b)
OLLAMA_MODEL_PARSER=llama3.2:3b

# Matcher model (default: qwen2.5:7b)
OLLAMA_MODEL_COORDINATOR=qwen2.5:7b

# Ollama server URL (default: http://localhost:11434)
OLLAMA_BASE_URL=http://localhost:11434
```

**Recommended models:**

| Model | Size | Speed | Quality | Use Case |
|-------|------|-------|---------|----------|
| `llama3.2:1b` | 1.3 GB | ⚡⚡⚡ | ⭐⭐ | Testing, low resources |
| `llama3.2:3b` | 2.0 GB | ⚡⚡ | ⭐⭐⭐ | Parser (recommended) |
| `qwen2.5:7b` | 4.7 GB | ⚡ | ⭐⭐⭐⭐ | Matcher (recommended) |
| `llama3.1:8b` | 4.9 GB | ⚡ | ⭐⭐⭐⭐ | High quality |

## Performance Comparison

### Phase 1 (Keyword-based)

**Pros:**
- ⚡ Very fast (~50ms per job)
- 📦 No dependencies
- 💾 Minimal resource usage
- ✅ Always available

**Cons:**
- 🤖 Literal matching only
- ❌ Misses synonyms
- ❌ No context understanding
- ⚠️ Can miss good matches

**Best for:**
- Quick filtering
- High-volume batch processing
- Resource-constrained environments
- When Ollama is not available

### Phase 2 (LLM-powered)

**Pros:**
- 🧠 Semantic understanding
- ✅ Recognizes related skills
- 📊 Better reasoning
- 🎯 Fewer false negatives
- ⭐ Higher quality matches

**Cons:**
- 🐌 Slower (~2-5s per job)
- 💾 Requires ~5GB RAM
- 🔌 Needs Ollama running
- 🔋 Higher resource usage

**Best for:**
- Quality over speed
- Final candidate selection
- Complex job descriptions
- When accuracy matters most

## Fallback Behavior

Phase 2 includes automatic fallback to Phase 1:

1. **Import Error**: If Phase 2 components can't be imported → Phase 1
2. **Parser Error**: If LLM parser fails → Phase 1 parser
3. **Matcher Error**: If LLM matcher fails → Phase 1 matcher

This ensures the system always works, even if Ollama is unavailable.

## Monitoring

Check which phase is active:

```python
from src.matchers import MatcherService

service = MatcherService()
info = service.get_matcher_info()

print(f"Phase: {info['phase']}")  # "1" or "2"
print(f"LLM matching: {info['use_llm_matching']}")
print(f"Parser model: {info['parser_model']}")
print(f"Matcher model: {info['matcher_model']}")
```

In CLI output, you'll see:

```
📋 Phase 1 enabled: Using keyword-based matcher
# OR
✨ Phase 2 enabled: Using LLM-powered matcher
  Parser: llama3.2:3b
  Matcher: qwen2.5:7b
```

## Troubleshooting

### "Ollama not available" error

**Cause**: Ollama service is not running

**Solution**:
```bash
# Check if Ollama is running
curl http://localhost:11434/api/version

# Start Ollama
ollama serve
```

### Slow Phase 2 performance

**Cause**: Large models or CPU-only inference

**Solutions:**
- Use smaller models (`llama3.2:3b` instead of `llama3.1:8b`)
- Enable GPU acceleration (if available)
- Process fewer jobs per batch
- Use Phase 1 for bulk processing, Phase 2 for final selection

### "Model not found" error

**Cause**: Required model not downloaded

**Solution**:
```bash
# List downloaded models
ollama list

# Pull missing model
ollama pull llama3.2:3b
ollama pull qwen2.5:7b
```

### Phase 2 falls back to Phase 1 unexpectedly

**Cause**: LLM errors or parsing failures

**Check logs**:
```bash
# Look for warnings in logs
tail -f data/job_intelligence.log | grep -i "fallback"
```

**Common causes:**
- Model not downloaded
- Ollama service stopped
- Network issues
- Malformed job descriptions
- Model timeout

## Best Practices

### 1. Hybrid Approach (Recommended)

Use both phases strategically:

```bash
# Phase 1: Quick filtering of all jobs
job-sentinel match --min-score 60

# Phase 2: Deep analysis of top candidates
job-sentinel match --use-llm --min-score 80 --limit 20
```

### 2. Development vs Production

**Development** (`.env.development`):
```bash
USE_LLM_MATCHING=true  # Test with Phase 2
OLLAMA_MODEL_PARSER=llama3.2:1b  # Faster model
```

**Production** (`.env.production`):
```bash
USE_LLM_MATCHING=false  # Use Phase 1 by default
OLLAMA_MODEL_PARSER=llama3.2:3b  # Better quality
```

### 3. Scheduled Tasks

For automated daily runs, use Phase 1 (fast) with occasional Phase 2 deep analysis:

```bash
# Daily morning routine (Phase 1)
0 6 * * * cd /path/to/job-sentinel && job-sentinel match

# Weekly deep analysis (Phase 2)
0 8 * * 0 cd /path/to/job-sentinel && job-sentinel match --use-llm --min-score 75
```

## Migration Path

If you're currently using Phase 1 and want to try Phase 2:

**Week 1**: Install Ollama and test
```bash
ollama serve
ollama pull llama3.2:3b
ollama pull qwen2.5:7b
job-sentinel match --use-llm --limit 5
```

**Week 2**: Compare results
```bash
# Run both phases on same jobs
job-sentinel match --limit 20              # Phase 1
job-sentinel match --use-llm --limit 20    # Phase 2
# Compare scores and reasoning
```

**Week 3**: Enable for subsets
```yaml
# In profile.yaml - enable parsing only
features:
  use_llm_parsing: true
  use_llm_matching: false
```

**Week 4**: Full Phase 2
```yaml
# In profile.yaml - enable both
features:
  use_llm_parsing: true
  use_llm_matching: true
```

## Support

For issues or questions:

1. Check [docs/PHASE2_ARCHITECTURE.md](./PHASE2_ARCHITECTURE.md) for technical details
2. Review logs in `data/job_intelligence.log`
3. Test with `--use-llm` flag before changing config
4. Open an issue on GitHub if problems persist
