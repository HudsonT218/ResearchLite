# Integration Guide

How to integrate ResearchLite with any agent framework.

## OpenClaw

If you're using OpenClaw, install the native plugin instead of integrating manually. See [agents/openclaw/README.md](../agents/openclaw/README.md).

## Overview

ResearchLite works with any agent that can run shell commands or call Python. The integration pattern is always the same:

1. **Init** — set up the loop directory
2. **Loop** — iterate: do work, evaluate, parse result, repeat
3. **Report** — generate a summary when done

## Calling the CLI

The simplest integration is shelling out to the CLI:

```bash
# Initialize
researchlite init --working-dir /tmp/my-loop --goal "Optimize the function"

# Run one evaluation
researchlite run --working-dir /tmp/my-loop

# Check status
researchlite status --working-dir /tmp/my-loop --format json

# Revert to best
researchlite revert --working-dir /tmp/my-loop

# Generate report
researchlite report --working-dir /tmp/my-loop --format markdown
```

## Parsing JSON Output

The `run` command always outputs JSON:

```json
{
  "iteration": 3,
  "decision": "keep",
  "current_score": 0.925,
  "previous_best_score": 0.78,
  "improvement": 0.145,
  "metrics": {"speed": 0.85, "correctness": 1.0},
  "reasoning": "Iteration 3: KEEP. Score 0.9250 vs previous best 0.7800.",
  "budget_status": {
    "iterations_used": 3,
    "iterations_budget": 10,
    "budget_used_fraction": 0.3,
    "exhausted": false
  },
  "recommendation": "Continue — still improving"
}
```

Key fields to check:
- `decision`: `"keep"` or `"revert"` — tells you if your change was good
- `current_score`: the weighted metric score
- `reasoning`: human-readable explanation
- `budget_status.exhausted`: whether the loop budget is used up

## Python Integration

Import ResearchLite directly for tighter integration:

```python
from pathlib import Path
from researchlite import run_iteration, load_config, read_goal, read_progress

working_dir = Path("/tmp/my-loop")
config = load_config(working_dir)

# Read state
goal = read_goal(working_dir)
progress = read_progress(working_dir)

# Run evaluation
result = run_iteration(working_dir, iteration=1, config=config)

# Check decision
if result["decision"] == "keep":
    print("Improvement! Continuing...")
else:
    print("Reverted. Reading feedback...")
    progress = read_progress(working_dir)
```

## Structuring Your Agent's Decision Loop

```
┌─────────────────────────────────────┐
│           Agent Main Loop           │
│                                     │
│  1. Read goal.md + progress.md      │
│  2. Decide what to try              │
│  3. Do the work                     │
│  4. Call: researchlite run          │
│  5. Parse result                    │
│     ├─ keep → update progress.md    │
│     └─ revert → read why, adjust   │
│  6. Check budget                    │
│     ├─ remaining → go to 1          │
│     └─ exhausted → generate report  │
│                                     │
└─────────────────────────────────────┘
```

## Example: Generic Python Agent

```python
import subprocess
import json

WORKING_DIR = "/tmp/my-loop"

def researchlite(cmd, **kwargs):
    args = ["python", "-m", "researchlite", cmd, "--working-dir", WORKING_DIR]
    for k, v in kwargs.items():
        args.extend(["--{}".format(k.replace("_", "-")), str(v)])
    result = subprocess.run(args, capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout, "error": result.stderr}

# Init
researchlite("init", goal="Make it faster")

# Loop
for i in range(1, 11):
    # ... do your work here ...
    result = researchlite("run")
    if result.get("budget_status", {}).get("exhausted"):
        break

# Report
print(researchlite("report", format="markdown"))
```

## Example: Bash Script Agent

```bash
#!/bin/bash
WORKING_DIR="/tmp/my-loop"

# Init
python -m researchlite init --working-dir "$WORKING_DIR" --goal "Optimize target.py"

for i in $(seq 1 10); do
    echo "=== Iteration $i ==="
    
    # Your work here
    # ...
    
    # Evaluate
    RESULT=$(python -m researchlite run --working-dir "$WORKING_DIR")
    DECISION=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('decision','error'))")
    
    echo "Decision: $DECISION"
    
    EXHAUSTED=$(echo "$RESULT" | python -c "import sys,json; print(json.load(sys.stdin).get('budget_status',{}).get('exhausted',False))")
    if [ "$EXHAUSTED" = "True" ]; then
        break
    fi
done

# Report
python -m researchlite report --working-dir "$WORKING_DIR" --format markdown
```

## Using Research Providers from Python

```python
from researchlite.research.engine import ResearchEngine
from researchlite.research.providers.ddg import DuckDuckGoProvider
from researchlite.research.providers.composite import CompositeProvider

# Single provider
provider = DuckDuckGoProvider()
if provider.is_available():
    results = provider.search("efficient attention mechanisms", max_results=5)
    for r in results:
        print("{}: {}".format(r.title, r.snippet[:80]))

# Research engine with iterative refinement
engine = ResearchEngine(provider=provider, max_iterations=2)
report = engine.research("how to optimize transformer inference on CPU")
print("Found {} results across {} sources".format(
    len(report.results), report.total_sources_checked))
```

## Writing a Custom Research Provider

Implement the `ResearchProvider` protocol:

```python
from researchlite.research.base import ResearchProvider, SearchResult
from typing import List

class MyProvider:
    @property
    def name(self) -> str:
        return "my_provider"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        # Your search logic here
        return [SearchResult(
            title="Result",
            snippet="Found something relevant",
            source="https://example.com",
            relevance_score=0.9,
        )]

    def is_available(self) -> bool:
        return True  # Check dependencies, API keys, etc.
```

## Using Hypotheses Programmatically

```python
from researchlite.hypotheses import (
    write_hypothesis, get_next_hypothesis, mark_tested, read_hypotheses,
)

# Add hypotheses
write_hypothesis(working_dir, {
    "title": "Use flash attention",
    "description": "Replace standard attention with flash attention v2",
    "estimated_impact": 0.4,
    "complexity": 2,
    "novelty": 4,
    "source": "research:arxiv",
})

# Get the best one to try
next_hyp = get_next_hypothesis(working_dir)
if next_hyp:
    print("Try: {} (priority {:.2f})".format(next_hyp["title"], next_hyp["priority_score"]))

# After testing, mark results
mark_tested(working_dir, "HYP-001", iteration=3, score=0.85,
            previous_best=0.72, reasoning="Flash attention improved speed significantly")
```

## Writing a Custom Critic Script

Create `evaluation/critic.py` in your loop directory:

```python
def critique(working_dir, current_score, previous_best, metrics, score_history):
    """Custom validation of score improvements.

    Args:
        working_dir: Path to loop directory (string).
        current_score: Current iteration's overall score (float).
        previous_best: Best score before this iteration (float).
        metrics: Dict of metric names to values.
        score_history: List of all previous scores.

    Returns:
        Dict with keys: is_valid (bool), confidence (float 0-1),
        concerns (list of strings), recommendation (str), reasoning (str).
    """
    concerns = []

    # Example: reject if correctness metric dropped
    if metrics.get("correctness", 1.0) < 0.95:
        concerns.append("Correctness dropped below 95%")

    if concerns:
        return {
            "is_valid": False,
            "confidence": 0.9,
            "concerns": concerns,
            "recommendation": "reject",
            "reasoning": "Custom policy violation",
        }

    return {
        "is_valid": True,
        "confidence": 0.8,
        "concerns": [],
        "recommendation": "accept",
        "reasoning": "All custom checks passed",
    }
```

The custom critic runs after the built-in checks. If it returns `is_valid: False` with confidence above the threshold (default 0.7), the iteration is reverted.

## Key Integration Principles

1. **Read state before every iteration.** The agent must read `progress.md` to know what's been tried.
2. **One change per iteration.** Multiple changes make it impossible to attribute improvement.
3. **Respect the decision.** If ResearchLite says revert, your change was net-negative.
4. **Write learnings to progress.md.** This is the agent's memory between iterations.
5. **Check budget before starting work.** Don't start expensive work if budget is almost gone.
6. **Use hypotheses to track ideas.** Register hypotheses from research results and iterate on the most promising ones first.
