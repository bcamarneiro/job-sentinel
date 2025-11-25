# Phase 2: LangGraph Multi-Agent Architecture

## Overview

Phase 2 replaces Phase 1's simple keyword matching with an intelligent multi-agent system powered by LangGraph and local LLMs (via Ollama).

**Why Multi-Agent?**
- **Separation of Concerns**: Each agent has a single responsibility
- **Parallel Processing**: Agents can run concurrently where possible
- **Easy Testing**: Test each agent independently
- **Incremental Rollout**: Deploy agents one at a time with feature flags

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    COORDINATOR AGENT                        │
│  • Orchestrates workflow                                    │
│  • Handles errors and retries                              │
│  • Routes between agents                                    │
└─────────────────────────────────────────────────────────────┘
                             │
                             ▼
        ┌────────────────────────────────────────┐
        │                                        │
        ▼                                        ▼
┌──────────────────┐                  ┌──────────────────┐
│  PARSER AGENT    │                  │  MATCHER AGENT   │
│  (LLM-powered)   │                  │  (LLM-powered)   │
│                  │                  │                  │
│  Input:          │                  │  Input:          │
│  • Raw job data  │                  │  • Parsed job    │
│                  │                  │  • User profile  │
│  Output:         │                  │                  │
│  • Tech stack    │                  │  Output:         │
│  • Experience    │                  │  • Match score   │
│  • Salary        │                  │  • Reasoning     │
│  • Remote policy │                  │  • Matched skills│
│  • Seniority     │                  │  • Recommendation│
└──────────────────┘                  └──────────────────┘
```

## Agent Details

### 1. Coordinator Agent

**Responsibility**: Orchestrate the entire workflow

**Key Functions**:
- Route to appropriate agent based on state
- Handle errors and decide on retries
- Manage workflow status
- Aggregate final output

**Decision Logic**:
```python
if state["workflow_status"] == "pending":
    → ParserAgent
elif state["parsed_job_data"] and not state["match_result"]:
    → MatcherAgent
elif state["match_result"]:
    → END (success)
elif state["retry_count"] < 3 and has_error:
    → Retry failed agent
else:
    → END (failure)
```

### 2. Parser Agent (LLM-Powered)

**Responsibility**: Extract structured data from raw job postings

**Input**:
- Raw job HTML/JSON
- Job title and description

**LLM Prompt Strategy**:
```
You are a job posting analyzer. Extract the following information in JSON format:
- tech_stack: List of technologies (e.g., ["React", "TypeScript"])
- experience_years: Required years (integer or null)
- seniority_level: "junior", "mid", "senior", "lead", "principal", or null
- remote_policy: "remote", "hybrid", "onsite", or "unknown"
- salary_min: Minimum salary (number or null)
- salary_max: Maximum salary (number or null)

Job posting:
[INSERT JOB TEXT]

Return ONLY valid JSON with these exact fields.
```

**Output**:
- Structured ParsedJobData (see [state.py](../src/agents/state.py))
- Confidence scores for each field
- Parse errors (if any)

**Why LLM?**
- Better at handling varied formats
- Can infer information from context
- Understands synonyms and abbreviations (e.g., "JS" = "JavaScript")
- Can extract salary from text like "$100k-$150k/year"

### 3. Matcher Agent (LLM-Powered)

**Responsibility**: Evaluate job fit against user profile

**Input**:
- Parsed job data
- User profile (from config/profile.yaml)

**LLM Prompt Strategy**:
```
You are a career advisor evaluating job fit.

User Profile:
- Skills: [React, TypeScript, Node.js, ...]
- Experience: 5 years
- Desired roles: [Senior Frontend Developer, ...]
- Remote requirement: required
- Avoid: [Java backend, PHP, ...]

Job:
- Title: Senior Frontend Developer
- Tech stack: [React, TypeScript, GraphQL]
- Remote: Yes
- Seniority: Senior

Evaluate this job for the user:
1. Skills match (0-100): How well do their skills align?
2. Role match (0-100): Does the title match desired roles?
3. Location match (0-100): Does remote policy fit?
4. Transferable skills: What skills could transfer even if not exact match?
5. Recommendation: "apply", "consider", or "skip"

Return JSON with: overall_score, skills_score, role_score, location_score, reasoning, matched_skills, transferable_skills, recommendation
```

**Output**:
- Match scores (overall, skills, role, location)
- Natural language reasoning
- Matched and transferable skills
- Final recommendation

**Why LLM?**
- Can do semantic matching (not just keyword)
- Understands skill relationships (React → Frontend, TypeScript → JavaScript)
- Can identify transferable skills
- Generates human-readable reasoning

## State Management

All state flows through a single `AgentState` TypedDict (see [state.py](../src/agents/state.py)).

**State Flow**:
```python
Initial State:
{
    "job_url": "https://...",
    "workflow_status": "pending",
    "retry_count": 0,
    "current_agent": "coordinator"
}

After Parser:
{
    ...
    "parsed_job_data": { "title": "...", "tech_stack": [...], ... },
    "parser_confidence": 0.95,
    "current_agent": "parser"
}

After Matcher:
{
    ...
    "match_result": { "overall_score": 85, "reasoning": "...", ... },
    "workflow_status": "completed",
    "current_agent": "matcher"
}
```

## LangGraph Workflow

LangGraph is a framework for building multi-agent workflows as directed graphs.

**Key Concepts**:
- **Nodes**: Individual agents (functions that transform state)
- **Edges**: Transitions between agents
- **Conditional Edges**: Dynamic routing based on state
- **State**: Shared data structure that flows through graph

**Our Graph Structure**:
```python
from langgraph.graph import StateGraph, END

# Create graph
workflow = StateGraph(AgentState)

# Add nodes (agents)
workflow.add_node("coordinator", coordinator_agent.run)
workflow.add_node("parser", parser_agent.run)
workflow.add_node("matcher", matcher_agent.run)

# Set entry point
workflow.set_entry_point("coordinator")

# Add conditional edges from coordinator
workflow.add_conditional_edges(
    "coordinator",
    should_continue,  # Function that decides next agent
    {
        "parser": "parser",
        "matcher": "matcher",
        "retry": "coordinator",
        "end": END,
    }
)

# After parser, go back to coordinator
workflow.add_edge("parser", "coordinator")

# After matcher, go back to coordinator
workflow.add_edge("matcher", "coordinator")

# Compile graph
app = workflow.compile()
```

**Execution**:
```python
# Run workflow
initial_state = {
    "job_url": "https://greenhouse.io/...",
    "workflow_status": "pending",
    "retry_count": 0,
}

result = await app.ainvoke(initial_state)
```

## Error Handling

**Three-tier error handling**:

1. **Agent-level**: Each agent catches its own errors
   - Parser fails → Sets `parse_error` in state
   - Matcher fails → Sets `match_error` in state

2. **Coordinator-level**: Decides on retries
   - If error and `retry_count < 3` → Retry agent
   - If error and `retry_count >= 3` → Fail workflow

3. **Graph-level**: Catches catastrophic failures
   - Logs full stack trace
   - Returns error state to caller

**Retry Logic**:
```python
def should_continue(state: AgentState) -> str:
    """Decide next action based on state."""

    # Check for completion
    if state["match_result"] and not state.get("match_error"):
        return "end"

    # Check for errors with retries available
    if state.get("parse_error") and state["retry_count"] < 3:
        return "retry"

    # Route to next agent
    if not state.get("parsed_job_data"):
        return "parser"
    elif not state.get("match_result"):
        return "matcher"

    # Failed after retries
    return "end"
```

## Performance Considerations

**LLM Latency**:
- Local Ollama with qwen2.5:7b: ~2-3 seconds per call
- Phase 1 keyword matching: ~50ms
- **Trade-off**: 50x slower but much more accurate

**Optimizations**:
1. **Caching**: Cache parsed job data by job URL hash
2. **Batch Processing**: Process multiple jobs in parallel
3. **Streaming**: Stream LLM responses for better UX
4. **Model Selection**: Use smaller models for simple tasks

**When to Use Phase 2 vs Phase 1**:
- Phase 1 (keyword): Batch processing, quick filtering
- Phase 2 (LLM): Final evaluation, detailed analysis

## Feature Flag

Phase 1 and Phase 2 will coexist with a feature flag:

```yaml
# config/profile.yaml
features:
  use_llm_parsing: false  # true = Phase 2, false = Phase 1
  use_llm_matching: false
```

**Implementation**:
```python
# In matcher service
if config.features.use_llm_matching:
    matcher = LLMMatcherAgent()
else:
    matcher = SimpleMatcher()  # Phase 1

result = await matcher.match_job(job)
```

## Testing Strategy

**Unit Tests** (per agent):
```python
async def test_parser_agent_basic():
    agent = ParserAgent()
    state = {
        "raw_job_data": {"description": "Senior React Developer..."},
        ...
    }

    result = await agent.run(state)

    assert "parsed_job_data" in result
    assert "tech_stack" in result["parsed_job_data"]
    assert "react" in result["parsed_job_data"]["tech_stack"]
```

**Integration Tests** (full workflow):
```python
async def test_full_workflow():
    app = create_workflow()

    initial_state = {
        "job_url": "https://...",
        "workflow_status": "pending",
    }

    result = await app.ainvoke(initial_state)

    assert result["workflow_status"] == "completed"
    assert result["match_result"]["overall_score"] > 0
```

**Benchmarks** (compare Phase 1 vs Phase 2):
```python
async def test_accuracy_benchmark():
    """Compare Phase 1 and Phase 2 accuracy on 100 real jobs."""

    jobs = load_test_jobs(100)

    phase1_results = [simple_matcher.match(j) for j in jobs]
    phase2_results = await asyncio.gather(*[llm_matcher.match(j) for j in jobs])

    # Compare against human labels
    phase1_accuracy = calculate_accuracy(phase1_results)
    phase2_accuracy = calculate_accuracy(phase2_results)

    print(f"Phase 1: {phase1_accuracy:.2%}")
    print(f"Phase 2: {phase2_accuracy:.2%}")
```

## Migration Path

**Week 1**: Setup
- ✅ Install dependencies
- ✅ Design architecture
- [ ] Implement base classes

**Week 2**: Parser
- [ ] Implement Parser Agent
- [ ] Test on 50 real job postings
- [ ] Benchmark accuracy vs Phase 1

**Week 3**: Matcher
- [ ] Implement Matcher Agent
- [ ] Test on 50 matched jobs
- [ ] Add feature flag

**Week 4**: Integration
- [ ] Implement Coordinator
- [ ] Build LangGraph workflow
- [ ] Full integration tests
- [ ] Benchmark end-to-end

**Week 5**: Refinement
- [ ] Tune prompts for better accuracy
- [ ] Add caching
- [ ] Optimize performance
- [ ] Document prompts

## File Structure

```
src/agents/
├── __init__.py           # Package init
├── state.py              # State definitions (AgentState, ParsedJobData, MatchResult)
├── base.py               # Base agent classes (BaseAgent, LLMAgent)
├── coordinator.py        # Coordinator agent
├── parser.py             # Parser agent (LLM-powered)
├── matcher.py            # Matcher agent (LLM-powered)
├── workflow.py           # LangGraph workflow definition
└── prompts/              # LLM prompts as separate files
    ├── parser_system.txt
    ├── parser_user.txt
    ├── matcher_system.txt
    └── matcher_user.txt

tests/agents/
├── test_parser.py        # Parser agent tests
├── test_matcher.py       # Matcher agent tests
├── test_coordinator.py   # Coordinator tests
└── test_workflow.py      # Full workflow integration tests
```

## Next Steps

1. ✅ Install dependencies (LangChain, LangGraph, Ollama)
2. ✅ Design architecture and state management
3. **→ Implement base Agent classes** (current task)
4. Implement Parser Agent with LLM prompts
5. Implement Matcher Agent with LLM prompts
6. Build LangGraph workflow with Coordinator
7. Add feature flag for Phase 1/2 switching
8. Comprehensive testing and benchmarking

---

**Questions?**
- See [PROJECT_PLAN.md](../../PROJECT_PLAN.md) for overall roadmap
- See [README.md](../../README.md) for setup instructions
- Code examples in `src/agents/` directory
