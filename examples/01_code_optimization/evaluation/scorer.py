"""Scorer for code optimization: measures execution speed, correctness, and code quality.

Looks for a target.py in the working directory. If found, times its execution
and checks for test files. Returns heuristic scores for speed, correctness,
and code quality.
"""

import os
import subprocess
import time


def evaluate(working_dir, goal_file):
    """Evaluate a code optimization task.

    Metrics:
        execution_time_score: 0-1, faster is better (1.0 if under 0.1s)
        correctness_score: 0-1, based on pytest exit code if tests exist
        code_quality_score: 0-1, heuristic based on file size and complexity

    Args:
        working_dir: Path to the working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict of metric names to float scores.
    """
    target_path = os.path.join(working_dir, "target.py")

    # Fallback if target.py doesn't exist yet
    if not os.path.isfile(target_path):
        return {
            "execution_time_score": 0.0,
            "correctness_score": 0.0,
            "code_quality_score": 0.0,
        }

    # Measure execution time
    execution_time_score = 0.0
    try:
        start = time.time()
        result = subprocess.run(
            ["python", target_path],
            capture_output=True, text=True, timeout=30,
        )
        elapsed = time.time() - start

        if result.returncode == 0:
            # Score: 1.0 if under 0.1s, scaling down to 0 at 10s
            execution_time_score = max(0.0, min(1.0, 1.0 - (elapsed - 0.1) / 9.9))
        else:
            execution_time_score = 0.0
    except (subprocess.TimeoutExpired, OSError):
        execution_time_score = 0.0

    # Check correctness via pytest (if tests exist)
    correctness_score = 0.5  # default if no tests found
    test_dirs = [
        os.path.join(working_dir, "tests"),
        os.path.join(working_dir, "test"),
    ]
    test_files = [
        f for d in test_dirs if os.path.isdir(d)
        for f in os.listdir(d) if f.startswith("test_") and f.endswith(".py")
    ]
    if test_files:
        try:
            test_result = subprocess.run(
                ["python", "-m", "pytest", "-q", "--tb=no"] + test_dirs[:1],
                capture_output=True, text=True, timeout=30,
                cwd=working_dir,
            )
            correctness_score = 1.0 if test_result.returncode == 0 else 0.0
        except (subprocess.TimeoutExpired, OSError):
            correctness_score = 0.0

    # Code quality heuristic: based on file length and simple complexity indicators
    code_quality_score = 0.5
    try:
        with open(target_path) as f:
            source = f.read()
        lines = source.splitlines()
        line_count = len(lines)

        # Shorter is generally better for optimized code (up to a point)
        # Score 1.0 for 10-100 lines, tapering off for longer files
        if 10 <= line_count <= 100:
            code_quality_score = 1.0
        elif line_count < 10:
            code_quality_score = 0.7
        else:
            code_quality_score = max(0.3, 1.0 - (line_count - 100) / 500)

        # Bonus: penalize deeply nested code (lots of indentation)
        deep_lines = sum(1 for l in lines if l.startswith("            "))  # 3+ levels
        if line_count > 0:
            nest_ratio = deep_lines / line_count
            if nest_ratio > 0.3:
                code_quality_score *= 0.8
    except OSError:
        code_quality_score = 0.0

    return {
        "execution_time_score": round(execution_time_score, 4),
        "correctness_score": round(correctness_score, 4),
        "code_quality_score": round(code_quality_score, 4),
    }
