# Evaluation Guide

How to write custom scorers for ResearchLite.

## Overview

A scorer is a Python file with a single `evaluate()` function. ResearchLite calls it after each iteration to measure the quality of the agent's work. The scorer returns a dict of metrics, and ResearchLite uses those metrics to decide whether to keep or revert the iteration.

## Function Signature

Every scorer must define:

```python
def evaluate(working_dir: str, goal_file: str) -> dict:
```

- `working_dir` — absolute path to the loop working directory (string, not Path)
- `goal_file` — absolute path to goal.md (string, not Path)
- Returns a dict mapping metric names (str) to float scores

## Metric Rules

- All scores should be between 0.0 and 1.0
- Higher is always better (invert metrics where lower-is-better)
- Use descriptive metric names: `"execution_speed"` not `"m1"`
- Return at least one metric
- Non-numeric values in the dict are ignored during scoring
- Keys starting with `_` are excluded from the overall score

## How Weights Work

By default, all metrics are weighted equally. To customize, add weights to `config.yaml`:

```yaml
evaluation:
  weights:
    execution_speed: 0.5
    correctness: 0.3
    memory_usage: 0.2
```

Weights should sum to 1.0. Unweighted metrics are ignored when custom weights are set.

## Example Scorers

ResearchLite includes 4 working example scorers in the `examples/` directory:

| Example | Directory | Metrics |
|---------|-----------|---------|
| Code optimization | `examples/01_code_optimization/evaluation/scorer.py` | execution_time, correctness, code_quality |
| Prompt refinement | `examples/02_prompt_refinement/evaluation/scorer.py` | length, structure, specificity |
| Research synthesis | `examples/03_research_synthesis/evaluation/scorer.py` | thoroughness, structure, citations |
| Strategy planning | `examples/04_strategy_planning/evaluation/scorer.py` | completeness, risk_coverage, actionability |

## Example 1: Code Performance Scorer

```python
import subprocess
import time

def evaluate(working_dir: str, goal_file: str) -> dict:
    start = time.time()
    result = subprocess.run(
        ["python", "{}/solution.py".format(working_dir)],
        capture_output=True, text=True, timeout=30
    )
    elapsed = time.time() - start

    tests = subprocess.run(
        ["python", "-m", "pytest", "{}/tests/".format(working_dir), "-q"],
        capture_output=True, text=True
    )

    return {
        "speed": min(1.0, 1.0 / max(elapsed, 0.01)),
        "correctness": 1.0 if tests.returncode == 0 else 0.0,
    }
```

## Example 2: Document Quality Scorer

```python
import os

def evaluate(working_dir: str, goal_file: str) -> dict:
    doc_path = os.path.join(working_dir, "output.md")
    if not os.path.isfile(doc_path):
        return {"exists": 0.0}

    with open(doc_path) as f:
        text = f.read()

    words = len(text.split())
    sections = text.count("## ")
    has_conclusion = "conclusion" in text.lower()

    return {
        "length": min(1.0, words / 2000),
        "structure": min(1.0, sections / 5),
        "completeness": 1.0 if has_conclusion else 0.5,
    }
```

## Example 3: API Response Scorer

```python
import json
import os

def evaluate(working_dir: str, goal_file: str) -> dict:
    results_path = os.path.join(working_dir, "api_test_results.json")
    if not os.path.isfile(results_path):
        return {"pass_rate": 0.0, "latency": 0.0}

    with open(results_path) as f:
        results = json.load(f)

    total = len(results)
    passed = sum(1 for r in results if r["status"] == "pass")
    avg_latency = sum(r["latency_ms"] for r in results) / max(total, 1)

    return {
        "pass_rate": passed / max(total, 1),
        "latency": min(1.0, 200.0 / max(avg_latency, 1)),
    }
```

## Critic Hook

The critic runs after the scorer and before the keep/revert decision. It validates whether a score improvement is legitimate.

### Built-in Checks

ResearchLite includes four heuristic checks that run automatically:

| Check | What It Detects | When It Triggers |
|-------|----------------|-----------------|
| Suspicious jump | Improvement > 3x historical average | Likely fluke or scoring error |
| Single-metric dependency | One metric up, others down | Unbalanced improvement |
| Oscillation | Scores alternate up-down-up-down | Unstable approach |
| Score ceiling | Score > 0.95 | Diminishing returns (informational) |

The critic can only force a **revert** (never a keep). It acts as a safety net.

### Custom Critic Scripts

Create `evaluation/critic.py` to add your own validation:

```python
def critique(working_dir, current_score, previous_best, metrics, score_history):
    """Custom validation checks.

    Returns a dict with: is_valid (bool), confidence (float),
    concerns (list), recommendation (str), reasoning (str).
    """
    if metrics.get("correctness", 1.0) < 0.9:
        return {
            "is_valid": False,
            "confidence": 0.95,
            "concerns": ["Correctness below 90%"],
            "recommendation": "reject",
            "reasoning": "Correctness regression is unacceptable",
        }

    return {
        "is_valid": True,
        "confidence": 0.8,
        "concerns": [],
        "recommendation": "accept",
        "reasoning": "All checks passed",
    }
```

The custom critic runs after built-in checks. Both results are considered. Configure the confidence threshold in `config.yaml`:

```yaml
critic:
  enabled: true
  confidence_threshold: 0.7
  script: evaluation/critic.py
```

### How Critic and Scorer Interact

```
Scorer runs → metrics computed → overall score calculated
    ↓
Built-in critic checks → concerns flagged
    ↓
Custom critic (if exists) → additional concerns
    ↓
If critic says invalid AND confidence >= threshold:
    → Force REVERT (regardless of score improvement)
Otherwise:
    → Normal keep/revert decision based on score
```

The critic's verdict is included in the iteration result under the `"critic"` key.

## Tips

- **Test your scorer independently** before using it in a loop. Run it manually and check the output.
- **Handle missing files gracefully.** Return zero scores rather than crashing.
- **Keep scorers fast.** The default timeout is 30 seconds. Long-running scorers slow down the loop.
- **Make scores reproducible.** Avoid randomness or time-dependent scoring.
- **Read goal.md in your scorer** if you need to adapt scoring to the specific objective.
- **Use the critic** for hard constraints (like "correctness must stay above 90%") that the scorer's weighted average might miss.
