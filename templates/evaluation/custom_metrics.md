# Writing Custom Scorers for ResearchLite

## What is a Custom Scorer?

A scorer is a Python file that evaluates the current state of your working directory
and returns a dict of metrics. ResearchLite uses these metrics to decide whether to
keep or revert each iteration.

## Required Function Signature

```python
def evaluate(working_dir: str, goal_file: str) -> dict:
    """
    Args:
        working_dir: Path to the loop working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict mapping metric names (str) to float scores.
        Scores should be 0.0 to 1.0 where higher is better.
    """
```

## Example 1: Code Optimization Scorer

```python
import subprocess
import time

def evaluate(working_dir: str, goal_file: str) -> dict:
    start = time.time()
    result = subprocess.run(
        ["python", f"{working_dir}/target.py"],
        capture_output=True, timeout=30
    )
    elapsed = time.time() - start

    tests = subprocess.run(
        ["python", "-m", "pytest", f"{working_dir}/tests/", "-q"],
        capture_output=True
    )

    return {
        "execution_time": max(0, 1.0 - (elapsed / 10.0)),  # Faster = higher
        "tests_pass": 1.0 if tests.returncode == 0 else 0.0,
    }
```

## Example 2: Prompt Refinement Scorer

```python
import json

def evaluate(working_dir: str, goal_file: str) -> dict:
    with open(f"{working_dir}/eval_results.json") as f:
        results = json.load(f)

    correct = sum(1 for r in results if r["predicted"] == r["expected"])
    accuracy = correct / len(results) if results else 0

    return {
        "accuracy": accuracy,
        "consistency": results.get("consistency_score", 0),
    }
```

## Example 3: Research Quality Scorer

```python
def evaluate(working_dir: str, goal_file: str) -> dict:
    with open(f"{working_dir}/report.md") as f:
        report = f.read()

    sections = report.count("## ")
    citations = report.count("[^")  # footnote-style citations
    word_count = len(report.split())

    return {
        "coverage": min(1.0, sections / 8.0),       # Target: 8 sections
        "citations": min(1.0, citations / 10.0),     # Target: 10 sources
        "depth": min(1.0, word_count / 3000.0),      # Target: 3000 words
    }
```

## Common Pitfalls

- **Non-deterministic scores:** If your scorer depends on external APIs or randomness,
  results will be noisy. Pin random seeds or cache API responses where possible.
- **Scores outside 0-1 range:** ResearchLite expects normalized scores. Use `min(1.0, x)`
  and `max(0.0, x)` to clamp values.
- **Slow scorers:** The default timeout is 30 seconds. If your scorer needs more time,
  increase `evaluation.timeout_seconds` in config.yaml.
- **Missing error handling:** If your scorer crashes, the iteration gets an error result.
  Wrap risky operations in try/except and return partial metrics on failure.
