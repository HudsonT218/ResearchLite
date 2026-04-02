"""Evaluation framework — load and run scorers against the working directory."""

import importlib.util
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Any, Callable, Dict, Optional


def load_scorer(scorer_path: Path) -> Callable:
    """Dynamically load a scorer.py file and return its evaluate() function.

    The scorer module must define an `evaluate(working_dir, goal_file)` function
    that returns a dict of metric names to float scores.

    Args:
        scorer_path: Path to the scorer Python file.

    Returns:
        The evaluate() callable from the scorer module.

    Raises:
        FileNotFoundError: If the scorer file does not exist.
        AttributeError: If the scorer module has no evaluate() function.
    """
    if not scorer_path.exists():
        raise FileNotFoundError("Scorer not found: {}".format(scorer_path))

    spec = importlib.util.spec_from_file_location("scorer", scorer_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if not hasattr(module, "evaluate"):
        raise AttributeError(
            "Scorer {} must define an evaluate() function".format(scorer_path)
        )

    return module.evaluate


def run_evaluation(
    working_dir: Path,
    goal_file: Path,
    scorer_path: Path,
    timeout: int = 30,
) -> Dict[str, Any]:
    """Run the scorer and return a metrics dict.

    Executes the scorer's evaluate() function in a thread with a timeout.
    Returns an error dict on failure rather than raising.

    Args:
        working_dir: Path to the loop working directory.
        goal_file: Path to goal.md.
        scorer_path: Path to the scorer Python file.
        timeout: Maximum seconds to allow the scorer to run.

    Returns:
        Dict of metric names to float values on success. On failure, returns
        a dict with 'error' and 'error_type' keys. Always includes
        '_evaluation_time_seconds'.
    """
    start = time.monotonic()

    try:
        evaluate_fn = load_scorer(scorer_path)
    except (FileNotFoundError, AttributeError) as exc:
        elapsed = time.monotonic() - start
        return {
            "error": str(exc),
            "error_type": type(exc).__name__,
            "_evaluation_time_seconds": round(elapsed, 3),
        }

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(
                evaluate_fn, str(working_dir), str(goal_file)
            )
            result = future.result(timeout=timeout)
    except FuturesTimeoutError:
        elapsed = time.monotonic() - start
        return {
            "error": "Scorer timed out",
            "error_type": "TimeoutError",
            "timeout_seconds": timeout,
            "_evaluation_time_seconds": round(elapsed, 3),
        }
    except Exception as exc:
        elapsed = time.monotonic() - start
        return {
            "error": str(exc),
            "error_type": type(exc).__name__,
            "_evaluation_time_seconds": round(elapsed, 3),
        }

    elapsed = time.monotonic() - start

    if not isinstance(result, dict):
        return {
            "error": "Scorer returned invalid result",
            "error_type": "InvalidResult",
            "_evaluation_time_seconds": round(elapsed, 3),
        }

    result["_evaluation_time_seconds"] = round(elapsed, 3)
    return result


def compute_overall_score(
    metrics: Dict[str, float],
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """Compute a weighted average of metrics.

    If no weights are provided, all metrics are weighted equally.
    Keys starting with '_' are excluded from scoring.

    Args:
        metrics: Dict of metric names to float values.
        weights: Optional dict of metric names to float weights (should sum to 1.0).

    Returns:
        The weighted overall score as a float.
    """
    if not metrics:
        return 0.0

    if weights is None:
        values = [
            v for k, v in metrics.items()
            if isinstance(v, (int, float)) and not k.startswith("_")
        ]
        return sum(values) / len(values) if values else 0.0

    total = 0.0
    weight_sum = 0.0
    for key, weight in weights.items():
        if key in metrics and isinstance(metrics[key], (int, float)):
            total += metrics[key] * weight
            weight_sum += weight

    return total / weight_sum if weight_sum > 0 else 0.0
