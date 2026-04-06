"""Hypothesis backlog management for ResearchLite loops."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _empty_backlog() -> Dict[str, Any]:
    """Return the default empty hypotheses structure."""
    return {
        "hypotheses": [],
        "metadata": {
            "total_generated": 0,
            "total_tested": 0,
            "total_promising": 0,
            "total_dead": 0,
            "last_updated": _now_iso(),
        },
    }


def read_hypotheses(working_dir: Path) -> Dict[str, Any]:
    """Read hypotheses.json from the working directory.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Parsed hypotheses data. Returns empty default structure if file
        is missing or malformed.
    """
    hyp_path = Path(working_dir) / "hypotheses.json"
    if not hyp_path.exists():
        return _empty_backlog()

    try:
        with open(hyp_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Malformed hypotheses.json in %s: %s", working_dir, exc)
        return _empty_backlog()

    if not isinstance(data, dict):
        return _empty_backlog()

    if "hypotheses" not in data or not isinstance(data["hypotheses"], list):
        data["hypotheses"] = []
    if "metadata" not in data or not isinstance(data["metadata"], dict):
        data["metadata"] = _empty_backlog()["metadata"]

    return data


def _save_hypotheses(working_dir: Path, data: Dict[str, Any]) -> None:
    """Write hypotheses data back to hypotheses.json.

    Args:
        working_dir: Path to the loop working directory.
        data: The full hypotheses data structure.
    """
    data["metadata"]["last_updated"] = _now_iso()
    hyp_path = Path(working_dir) / "hypotheses.json"
    with open(hyp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _compute_priority(estimated_impact: float, novelty: int, complexity: int) -> float:
    """Compute priority score from impact, novelty, and complexity.

    Formula: (estimated_impact * novelty) / complexity

    Args:
        estimated_impact: Expected improvement, 0.0 to 1.0.
        novelty: 1 to 5 scale.
        complexity: 1 to 5 scale.

    Returns:
        Priority score as a float.
    """
    if complexity <= 0:
        complexity = 1
    return round((estimated_impact * novelty) / complexity, 4)


def _next_id(hypotheses: List[Dict[str, Any]]) -> str:
    """Generate the next hypothesis ID in HYP-NNN format.

    Args:
        hypotheses: Existing list of hypothesis dicts.

    Returns:
        Next ID string, e.g. "HYP-003".
    """
    max_num = 0
    for hyp in hypotheses:
        hyp_id = hyp.get("id", "")
        if hyp_id.startswith("HYP-"):
            try:
                num = int(hyp_id[4:])
                if num > max_num:
                    max_num = num
            except ValueError:
                pass
    return "HYP-{:03d}".format(max_num + 1)


def write_hypothesis(working_dir: Path, hypothesis: Dict[str, Any]) -> str:
    """Add a new hypothesis to the backlog.

    Auto-generates an ID and computes priority_score. Rejects duplicates
    (same title as an existing hypothesis).

    Args:
        working_dir: Path to the loop working directory.
        hypothesis: Dict with keys: title, description (optional),
            source (optional), estimated_impact (float, default 0.5),
            complexity (int, default 3), novelty (int, default 3),
            notes (optional).

    Returns:
        The auto-generated hypothesis ID.

    Raises:
        ValueError: If a hypothesis with the same title already exists.
    """
    data = read_hypotheses(working_dir)
    title = hypothesis.get("title", "Untitled hypothesis")

    # Duplicate detection
    for existing in data["hypotheses"]:
        if existing.get("title", "").lower().strip() == title.lower().strip():
            raise ValueError(
                "Hypothesis with title '{}' already exists (ID: {})".format(
                    title, existing.get("id", "?")
                )
            )

    hyp_id = _next_id(data["hypotheses"])
    impact = float(hypothesis.get("estimated_impact", 0.5))
    complexity = int(hypothesis.get("complexity", 3))
    novelty = int(hypothesis.get("novelty", 3))
    priority = _compute_priority(impact, novelty, complexity)

    entry = {
        "id": hyp_id,
        "title": title,
        "description": hypothesis.get("description", ""),
        "source": hypothesis.get("source", "manual"),
        "estimated_impact": impact,
        "complexity": complexity,
        "novelty": novelty,
        "priority_score": priority,
        "status": "pending",
        "created": _now_iso(),
        "tested_at": None,
        "test_result": None,
        "notes": hypothesis.get("notes", ""),
    }

    data["hypotheses"].append(entry)
    data["metadata"]["total_generated"] = data["metadata"].get("total_generated", 0) + 1
    _save_hypotheses(working_dir, data)

    return hyp_id


def update_hypothesis_status(
    working_dir: Path,
    hypothesis_id: str,
    status: str,
    test_result: Optional[Dict[str, Any]] = None,
    notes: str = "",
) -> None:
    """Update a hypothesis's status and optionally add test results.

    Args:
        working_dir: Path to the loop working directory.
        hypothesis_id: The hypothesis ID (e.g. "HYP-001").
        status: New status string. One of: "pending", "in_progress",
            "tested_promising", "tested_neutral", "tested_dead", "tested_error".
        test_result: Optional dict with {iteration, score, delta, reasoning}.
        notes: Optional free-text notes to append.

    Raises:
        KeyError: If the hypothesis_id is not found.
    """
    valid_statuses = {
        "pending", "in_progress",
        "tested_promising", "tested_neutral", "tested_dead", "tested_error",
    }
    if status not in valid_statuses:
        raise ValueError("Invalid status '{}'. Must be one of: {}".format(
            status, ", ".join(sorted(valid_statuses))
        ))

    data = read_hypotheses(working_dir)

    found = False
    for hyp in data["hypotheses"]:
        if hyp["id"] == hypothesis_id:
            hyp["status"] = status
            if test_result is not None:
                hyp["test_result"] = test_result
                hyp["tested_at"] = _now_iso()
            if notes:
                existing_notes = hyp.get("notes", "")
                if existing_notes:
                    hyp["notes"] = existing_notes + "; " + notes
                else:
                    hyp["notes"] = notes
            found = True
            break

    if not found:
        raise KeyError("Hypothesis '{}' not found".format(hypothesis_id))

    # Update metadata counts
    _recalculate_metadata(data)
    _save_hypotheses(working_dir, data)


def _recalculate_metadata(data: Dict[str, Any]) -> None:
    """Recalculate metadata counts from the hypothesis list.

    Args:
        data: The full hypotheses data structure (modified in place).
    """
    tested = 0
    promising = 0
    dead = 0
    for hyp in data["hypotheses"]:
        status = hyp.get("status", "")
        if status.startswith("tested_"):
            tested += 1
        if status == "tested_promising":
            promising += 1
        if status == "tested_dead":
            dead += 1

    data["metadata"]["total_tested"] = tested
    data["metadata"]["total_promising"] = promising
    data["metadata"]["total_dead"] = dead


def get_next_hypothesis(working_dir: Path) -> Optional[Dict[str, Any]]:
    """Return the highest-priority pending hypothesis.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        The hypothesis dict with the highest priority_score and status "pending",
        or None if no pending hypotheses exist.
    """
    data = read_hypotheses(working_dir)
    pending = [h for h in data["hypotheses"] if h.get("status") == "pending"]
    if not pending:
        return None

    pending.sort(key=lambda h: h.get("priority_score", 0.0), reverse=True)
    return pending[0]


def get_hypothesis_summary(working_dir: Path) -> Dict[str, Any]:
    """Return a summary of the hypothesis backlog.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Dict with counts by status, top 3 pending hypotheses, and last tested.
    """
    data = read_hypotheses(working_dir)

    counts = {
        "pending": 0,
        "in_progress": 0,
        "tested_promising": 0,
        "tested_neutral": 0,
        "tested_dead": 0,
        "tested_error": 0,
    }
    for hyp in data["hypotheses"]:
        status = hyp.get("status", "pending")
        if status in counts:
            counts[status] += 1

    # Top 3 pending by priority
    pending = [h for h in data["hypotheses"] if h.get("status") == "pending"]
    pending.sort(key=lambda h: h.get("priority_score", 0.0), reverse=True)
    top_pending = [
        {"id": h["id"], "title": h["title"], "priority": h["priority_score"]}
        for h in pending[:3]
    ]

    # Last tested
    tested = [h for h in data["hypotheses"] if h.get("tested_at") is not None]
    tested.sort(key=lambda h: h.get("tested_at", ""), reverse=True)
    last_tested = None  # type: Optional[Dict[str, Any]]
    if tested:
        lt = tested[0]
        last_tested = {
            "id": lt["id"],
            "title": lt["title"],
            "status": lt["status"],
            "tested_at": lt["tested_at"],
        }

    return {
        "counts": counts,
        "top_pending": top_pending,
        "last_tested": last_tested,
        "total": len(data["hypotheses"]),
    }


def mark_tested(
    working_dir: Path,
    hypothesis_id: str,
    iteration: int,
    score: float,
    previous_best: float,
    reasoning: str,
) -> None:
    """Mark a hypothesis as tested based on score results.

    Auto-determines status:
    - score > previous_best + 0.01 -> tested_promising
    - abs(score - previous_best) <= 0.01 -> tested_neutral
    - score < previous_best - 0.01 -> tested_dead

    Args:
        working_dir: Path to the loop working directory.
        hypothesis_id: The hypothesis ID.
        iteration: The iteration number where it was tested.
        score: The score achieved.
        previous_best: The best score before this test.
        reasoning: Explanation of the result.
    """
    delta = score - previous_best

    if delta > 0.01:
        status = "tested_promising"
    elif delta < -0.01:
        status = "tested_dead"
    else:
        status = "tested_neutral"

    test_result = {
        "iteration": iteration,
        "score": score,
        "delta": round(delta, 6),
        "reasoning": reasoning,
    }

    update_hypothesis_status(
        working_dir, hypothesis_id, status,
        test_result=test_result, notes="",
    )
