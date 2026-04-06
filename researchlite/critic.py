"""Critic hook for validating score improvements before keep/revert decisions."""

import importlib.util
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from researchlite.config import LoopConfig

logger = logging.getLogger(__name__)


@dataclass
class CriticVerdict:
    """Result of critic evaluation."""

    is_valid: bool = True
    confidence: float = 0.5
    concerns: List[str] = field(default_factory=list)
    recommendation: str = "accept"
    reasoning: str = ""


def _check_suspicious_jump(
    current_score: float,
    previous_best: float,
    score_history: List[float],
) -> Optional[str]:
    """Detect suspiciously large score improvements.

    Flags if the improvement is more than 3x the average improvement
    seen so far.

    Args:
        current_score: The score from the current iteration.
        previous_best: The best score before this iteration.
        score_history: All previous scores.

    Returns:
        A concern string if suspicious, or None.
    """
    if previous_best <= 0 or current_score <= previous_best:
        return None

    improvement = current_score - previous_best

    # Calculate average positive improvement from history
    improvements = []
    for i in range(1, len(score_history)):
        delta = score_history[i] - score_history[i - 1]
        if delta > 0:
            improvements.append(delta)

    if not improvements:
        return None

    avg_improvement = sum(improvements) / len(improvements)
    if avg_improvement <= 0:
        return None

    ratio = improvement / avg_improvement
    if ratio > 3.0:
        return (
            "Suspicious jump: improvement of {:.4f} is {:.1f}x the average "
            "improvement of {:.4f}".format(improvement, ratio, avg_improvement)
        )

    return None


def _check_single_metric_dependency(
    current_metrics: Dict[str, Any],
    current_score: float,
    previous_best: float,
) -> Optional[str]:
    """Detect if improvement is driven by only one metric while others decline.

    Args:
        current_metrics: Dict of metric names to values from current iteration.
        current_score: The current overall score.
        previous_best: The previous best score.

    Returns:
        A concern string if unbalanced, or None.
    """
    if current_score <= previous_best:
        return None

    scorable = {
        k: v for k, v in current_metrics.items()
        if isinstance(v, (int, float)) and not k.startswith("_")
    }

    if len(scorable) < 2:
        return None

    # We can't compare to previous metrics directly (we don't have them),
    # but we can check if metrics are highly unbalanced
    values = list(scorable.values())
    max_val = max(values)
    min_val = min(values)

    if max_val > 0 and min_val < max_val * 0.3:
        weak_metrics = [k for k, v in scorable.items() if v < max_val * 0.3]
        return (
            "Unbalanced metrics: {} performing significantly below others".format(
                ", ".join(weak_metrics)
            )
        )

    return None


def _check_oscillation(score_history: List[float]) -> Optional[str]:
    """Detect alternating up-down-up-down score patterns.

    Checks the last 4+ scores for consistent oscillation.

    Args:
        score_history: All scores so far.

    Returns:
        A concern string if oscillating, or None.
    """
    if len(score_history) < 4:
        return None

    recent = score_history[-4:]
    deltas = [recent[i + 1] - recent[i] for i in range(len(recent) - 1)]

    # Check if signs alternate
    alternating = True
    for i in range(1, len(deltas)):
        if deltas[i] * deltas[i - 1] >= 0:
            alternating = False
            break

    # All deltas must be non-trivial
    if alternating and all(abs(d) > 0.005 for d in deltas):
        return "Score oscillation detected over last {} iterations".format(len(recent))

    return None


def _check_score_ceiling(current_score: float) -> Optional[str]:
    """Check if score is near the ceiling where further improvement has diminishing returns.

    Args:
        current_score: The current overall score.

    Returns:
        A concern string (informational) if score > 0.95, or None.
    """
    if current_score > 0.95:
        return (
            "Score {:.4f} is near ceiling (>0.95); "
            "further improvements may have diminishing returns".format(current_score)
        )
    return None


def run_critic(
    working_dir: Path,
    current_score: float,
    previous_best: float,
    current_metrics: Dict[str, Any],
    score_history: List[float],
    config: LoopConfig,
) -> CriticVerdict:
    """Run built-in critic checks on an iteration's results.

    Checks performed:
    1. Suspicious jump detection
    2. Single-metric dependency
    3. Oscillation detection
    4. Score ceiling check

    All checks are heuristic — no LLM calls, no network calls.

    Args:
        working_dir: Path to the loop working directory.
        current_score: The current iteration's overall score.
        previous_best: The best score before this iteration.
        current_metrics: Dict of metric names to values.
        score_history: List of all previous overall scores.
        config: LoopConfig for threshold settings.

    Returns:
        A CriticVerdict with aggregated results.
    """
    if not config.critic_enabled:
        return CriticVerdict(
            is_valid=True,
            confidence=1.0,
            concerns=[],
            recommendation="accept",
            reasoning="Critic is disabled",
        )

    concerns = []

    # Run all checks
    jump = _check_suspicious_jump(current_score, previous_best, score_history)
    if jump:
        concerns.append(jump)

    metric_dep = _check_single_metric_dependency(
        current_metrics, current_score, previous_best
    )
    if metric_dep:
        concerns.append(metric_dep)

    oscillation = _check_oscillation(score_history + [current_score])
    if oscillation:
        concerns.append(oscillation)

    ceiling = _check_score_ceiling(current_score)
    if ceiling:
        concerns.append(ceiling)

    # Determine verdict
    if not concerns:
        return CriticVerdict(
            is_valid=True,
            confidence=0.9,
            concerns=[],
            recommendation="accept",
            reasoning="All checks passed — no concerns detected",
        )

    # Classify severity
    serious_concerns = [c for c in concerns if "Suspicious jump" in c or "oscillation" in c]
    info_concerns = [c for c in concerns if "ceiling" in c]
    moderate_concerns = [c for c in concerns if c not in serious_concerns and c not in info_concerns]

    if serious_concerns:
        confidence = min(0.6 + 0.15 * len(serious_concerns), 0.95)
        return CriticVerdict(
            is_valid=False,
            confidence=round(confidence, 2),
            concerns=concerns,
            recommendation="reject" if confidence >= config.critic_confidence_threshold else "investigate",
            reasoning="Serious concerns detected: {}".format("; ".join(serious_concerns)),
        )

    if moderate_concerns:
        return CriticVerdict(
            is_valid=True,
            confidence=0.6,
            concerns=concerns,
            recommendation="investigate",
            reasoning="Moderate concerns: {}".format("; ".join(moderate_concerns)),
        )

    # Info-only concerns (like ceiling)
    return CriticVerdict(
        is_valid=True,
        confidence=0.9,
        concerns=concerns,
        recommendation="accept",
        reasoning="Minor informational notes only",
    )


def load_custom_critic(critic_path: Path) -> Optional[Callable]:
    """Load a user-provided critic script.

    The critic module must define a critique(working_dir, current_score,
    previous_best, metrics, score_history) function that returns a dict
    with keys: is_valid (bool), confidence (float), concerns (list),
    recommendation (str), reasoning (str).

    Args:
        critic_path: Path to the critic Python file.

    Returns:
        The critique() callable, or None if the file doesn't exist or is invalid.
    """
    if not critic_path.exists():
        return None

    try:
        spec = importlib.util.spec_from_file_location("custom_critic", critic_path)
        if spec is None or spec.loader is None:
            logger.warning("Could not load critic spec from %s", critic_path)
            return None

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        if not hasattr(module, "critique"):
            logger.warning("Critic %s has no critique() function", critic_path)
            return None

        return module.critique
    except Exception as exc:
        logger.warning("Error loading custom critic %s: %s", critic_path, exc)
        return None


def run_custom_critic(
    critic_fn: Callable,
    working_dir: Path,
    current_score: float,
    previous_best: float,
    current_metrics: Dict[str, Any],
    score_history: List[float],
) -> CriticVerdict:
    """Run a custom critic function and convert its result to a CriticVerdict.

    Args:
        critic_fn: The critique() callable.
        working_dir: Path to the loop working directory.
        current_score: The current iteration's overall score.
        previous_best: The best score before this iteration.
        current_metrics: Dict of metric names to values.
        score_history: List of all previous scores.

    Returns:
        A CriticVerdict from the custom critic's output. On error, returns
        a permissive verdict (is_valid=True) so the custom critic can't crash
        the loop.
    """
    try:
        result = critic_fn(
            str(working_dir), current_score, previous_best,
            current_metrics, score_history,
        )

        if not isinstance(result, dict):
            logger.warning("Custom critic returned non-dict: %s", type(result))
            return CriticVerdict(
                is_valid=True, confidence=0.0,
                concerns=["Custom critic returned invalid result"],
                recommendation="accept",
                reasoning="Custom critic error — defaulting to accept",
            )

        return CriticVerdict(
            is_valid=result.get("is_valid", True),
            confidence=float(result.get("confidence", 0.5)),
            concerns=result.get("concerns", []),
            recommendation=result.get("recommendation", "accept"),
            reasoning=result.get("reasoning", ""),
        )
    except Exception as exc:
        logger.warning("Custom critic raised an exception: %s", exc)
        return CriticVerdict(
            is_valid=True, confidence=0.0,
            concerns=["Custom critic error: {}".format(str(exc))],
            recommendation="accept",
            reasoning="Custom critic crashed — defaulting to accept",
        )
