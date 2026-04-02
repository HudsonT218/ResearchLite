"""
Default scorer for ResearchLite.

PHILOSOPHY:
    Without a domain-specific scorer, the agent's own LLM is the evaluator.
    This default scorer provides a structure for the agent to fill in metrics
    via results.json directly. It reads goal.md to understand success criteria,
    then returns a placeholder metrics dict that the agent is expected to
    populate with its own assessment.

    For real automated evaluation, write a custom scorer that measures
    something concrete (execution time, test pass rate, accuracy, etc.).
    See templates/evaluation/custom_metrics.md for guidance.

FUNCTION SIGNATURE:
    evaluate(working_dir: str, goal_file: str) -> dict

    - working_dir: Path to the loop working directory (string)
    - goal_file: Path to goal.md (string)
    - Returns: dict mapping metric names (str) to float scores (0.0 to 1.0)
"""

import os


def evaluate(working_dir: str, goal_file: str) -> dict:
    """Evaluate the current state of the working directory against the goal.

    This default scorer returns placeholder metrics that the agent should
    override with its own LLM-based assessment. It checks that the required
    files exist and returns a basic structure.

    To customize: replace this file with a scorer that measures domain-specific
    metrics. See the examples/ directory for inspiration.

    Args:
        working_dir: Path to the loop working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict of metric names to float scores (0.0 to 1.0).
    """
    metrics = {}

    # Check that goal file exists
    goal_exists = os.path.isfile(goal_file)
    metrics["goal_file_present"] = 1.0 if goal_exists else 0.0

    # Check that working directory has content
    working_files = os.listdir(working_dir) if os.path.isdir(working_dir) else []
    metrics["working_dir_has_content"] = 1.0 if len(working_files) > 0 else 0.0

    # Placeholder metrics — the agent's LLM should fill these in via results.json
    # These represent the kinds of things an agent might self-evaluate on:
    metrics["objective_progress"] = 0.0      # How close to the stated objective (0-1)
    metrics["criteria_satisfaction"] = 0.0   # How many success criteria are met (0-1)
    metrics["quality_assessment"] = 0.0      # Overall quality of the work product (0-1)

    return metrics
