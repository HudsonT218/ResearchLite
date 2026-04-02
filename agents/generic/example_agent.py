"""
Minimal example: a Python agent using ResearchLite.

This shows the basic pattern for integrating ResearchLite with any Python agent.
The agent initializes a loop, runs iterations, parses results, and stops when
the budget is exhausted or the goal is met.

Usage:
    python example_agent.py
"""

import json
import subprocess
import sys
from pathlib import Path


WORKING_DIR = "/tmp/researchlite-example"
GOAL = "Optimize the target function for speed while maintaining correctness"


def run_command(args: list) -> dict:
    """Run a ResearchLite CLI command and return parsed JSON output."""
    result = subprocess.run(
        ["python", "-m", "researchlite"] + args,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"Error: {result.stderr}", file=sys.stderr)
        return {"error": result.stderr}

    # Try to parse JSON output; fall back to raw text
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout}


def initialize_loop() -> None:
    """Step 1: Initialize the ResearchLite loop."""
    print(f"Initializing loop in {WORKING_DIR}...")
    run_command([
        "init",
        "--working-dir", WORKING_DIR,
        "--goal", GOAL,
        "--time-budget", "15m",
        "--compute-budget", "20",
    ])


def do_work(iteration: int, previous_feedback: str) -> None:
    """Step 2: The agent does its actual work.

    This is where YOUR agent logic goes. ResearchLite doesn't do this part —
    it just provides the process around it.

    Args:
        iteration: Current iteration number.
        previous_feedback: Reasoning from the last iteration (empty on first run).
    """
    # Your agent would:
    # - Read goal.md and progress.md to understand the task
    # - Use its LLM to plan what to try
    # - Execute the plan (write code, do research, etc.)
    # - Save results to the working directory
    print(f"  [Agent] Iteration {iteration}: doing work...")
    print(f"  [Agent] Previous feedback: {previous_feedback or 'None (first run)'}")


def evaluate_iteration(iteration: int) -> dict:
    """Step 3: Run ResearchLite evaluation."""
    print(f"  [Agent] Running evaluation for iteration {iteration}...")
    return run_command([
        "run",
        "--working-dir", WORKING_DIR,
        "--iteration", str(iteration),
    ])


def check_status() -> dict:
    """Check current loop status."""
    return run_command([
        "status",
        "--working-dir", WORKING_DIR,
        "--format", "json",
    ])


def main() -> None:
    """Main agent loop."""
    # Step 1: Initialize
    initialize_loop()

    iteration = 0
    max_iterations = 20
    feedback = ""

    # Step 2: Iterate
    while iteration < max_iterations:
        iteration += 1
        print(f"\n--- Iteration {iteration} ---")

        # Do the actual work
        do_work(iteration, feedback)

        # Evaluate
        result = evaluate_iteration(iteration)

        # Parse the decision
        decision = result.get("decision", "error")
        feedback = result.get("reasoning", "")
        score = result.get("overall_score", 0)

        print(f"  Score: {score}")
        print(f"  Decision: {decision}")
        print(f"  Reasoning: {feedback}")

        # Check if we should stop
        if decision == "goal_met":
            print("\nGoal achieved!")
            break

        if decision == "budget_exhausted":
            print("\nBudget exhausted. Generating report...")
            break

    # Step 3: Generate report
    report = run_command([
        "report",
        "--working-dir", WORKING_DIR,
        "--format", "markdown",
    ])
    print("\n--- Final Report ---")
    print(report.get("raw", report))


if __name__ == "__main__":
    main()
