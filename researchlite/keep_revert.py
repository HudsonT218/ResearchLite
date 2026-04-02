"""Keep-or-revert decision logic for the ResearchLite loop."""

from typing import Dict, List, Optional


def should_keep(
    current_score: float,
    previous_best_score: Optional[float],
    iteration: int,
    max_iterations: int,
    config: Dict,
) -> bool:
    """Decide whether to keep the current result or revert to previous best.

    The decision engine has two phases:

    EXPLORATION PHASE (first ~70% of budget):
        Keep if current_score > previous_best_score (any improvement).
        Revert otherwise.

    EXPLOITATION PHASE (last ~30% of budget):
        Keep if current_score >= previous_best_score * (1 - threshold).
        This accepts small regressions near the end to avoid endless searching.

    SPECIAL CASES:
        - Iteration 1 always keeps (establishes baseline).
        - No previous best (None or 0) always keeps.
        - Score of exactly 0.0 when previous > 0 always reverts (total failure).

    Args:
        current_score: Score from the current iteration's evaluation.
        previous_best_score: The best score seen so far. None if no previous result.
        iteration: Current iteration number (1-indexed).
        max_iterations: Maximum number of iterations in the budget.
        config: Loop config dict. Recognized keys:
            - improvement_threshold (float, default 0.01)
            - exploration_budget_fraction (float, default 0.7)

    Returns:
        True if the current result should be kept, False to revert.
    """
    # Special case: first iteration always establishes baseline
    if iteration == 1:
        return True

    # Special case: no previous result — keep as baseline
    if previous_best_score is None or previous_best_score == 0:
        return True

    # Special case: total failure — always revert
    if current_score == 0.0 and previous_best_score > 0:
        return False

    improvement_threshold = config.get("improvement_threshold", 0.01)
    exploration_fraction = config.get("exploration_budget_fraction", 0.7)

    # Determine phase
    exploration_cutoff = max_iterations * exploration_fraction
    in_exploration = iteration <= exploration_cutoff

    if in_exploration:
        # Exploration: keep any improvement
        return current_score > previous_best_score
    else:
        # Exploitation: accept small regressions within threshold
        floor = previous_best_score * (1.0 - improvement_threshold)
        return current_score >= floor


def has_plateaued(score_history: List[float], window: int = 3) -> bool:
    """Check if scores have plateaued (no meaningful improvement in last N iterations).

    Args:
        score_history: List of scores from all iterations so far.
        window: Number of recent iterations to check for improvement.

    Returns:
        True if scores have not meaningfully improved within the window.
    """
    if len(score_history) < window:
        return False

    recent = score_history[-window:]
    spread = max(recent) - min(recent)
    return spread < 0.01


def get_decision_reasoning(
    current_score: float,
    previous_best: float,
    decision: bool,
    iteration: int,
) -> str:
    """Generate a human-readable explanation of the keep/revert decision.

    Args:
        current_score: Score from the current iteration.
        previous_best: The best score before this iteration.
        decision: True if kept, False if reverted.
        iteration: Current iteration number.

    Returns:
        A string explaining why the decision was made.
    """
    action = "KEEP" if decision else "REVERT"
    delta = current_score - previous_best
    direction = "improvement" if delta > 0 else "regression"

    return (
        "Iteration {iter}: {action}. "
        "Score {current:.4f} vs previous best {prev:.4f} "
        "(delta: {delta:+.4f}, {direction})."
    ).format(
        iter=iteration,
        action=action,
        current=current_score,
        prev=previous_best,
        delta=delta,
        direction=direction,
    )
