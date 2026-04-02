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

## Key Integration Principles

1. **Read state before every iteration.** The agent must read `progress.md` to know what's been tried.
2. **One change per iteration.** Multiple changes make it impossible to attribute improvement.
3. **Respect the decision.** If ResearchLite says revert, your change was net-negative.
4. **Write learnings to progress.md.** This is the agent's memory between iterations.
5. **Check budget before starting work.** Don't start expensive work if budget is almost gone.
