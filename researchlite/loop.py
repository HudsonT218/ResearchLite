"""Main loop orchestration logic for ResearchLite."""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from researchlite.config import LoopConfig, load_config
from researchlite.contracts import (
    read_goal,
    read_progress,
    read_results,
    write_progress_entry,
    write_results_entry,
)
from researchlite.critic import (
    CriticVerdict,
    load_custom_critic,
    run_critic,
    run_custom_critic,
)
from researchlite.evaluation import compute_overall_score, run_evaluation
from researchlite.hypotheses import (
    get_hypothesis_summary,
    get_next_hypothesis,
    mark_tested,
    read_hypotheses,
    update_hypothesis_status,
)
from researchlite.keep_revert import get_decision_reasoning, has_plateaued, should_keep


def _now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_str() -> str:
    """Return today's date as YYYY-MM-DD."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _score_history(results: Dict[str, Any]) -> List[float]:
    """Extract the list of overall_score values from results iterations."""
    return [
        it.get("overall_score", 0.0)
        for it in results.get("iterations", [])
    ]


def run_iteration(
    working_dir: Path,
    iteration: Optional[int],
    config: LoopConfig,
    dry_run: bool = False,
    hypothesis_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute one iteration of the research loop.

    Steps:
        1. Read current state (goal, results)
        2. If hypothesis_id provided, mark it in_progress
        3. Run evaluation via the scorer
        4. Compute overall score
        4.5. Run critic checks
        5. Decide keep or revert (critic may override to revert)
        6. Persist state (unless dry_run)
        7. If hypothesis_id provided, mark it with test results
        8. Return decision dict

    Args:
        working_dir: Path to the loop working directory.
        iteration: The iteration number, or None to auto-increment.
        config: LoopConfig instance.
        dry_run: If True, evaluate but don't update state files.
        hypothesis_id: Optional hypothesis ID being tested in this iteration.

    Returns:
        Dict with iteration result including decision, metrics, reasoning,
        and budget status. On error, includes 'error' key with details.
    """
    try:
        working_dir = Path(working_dir)

        # 1. Read state
        goal = read_goal(working_dir)
        results = read_results(working_dir)
        previous_best = results["summary"].get("best_score")

        # 2. Determine iteration number
        if iteration is None:
            iteration = results["summary"].get("total_iterations", 0) + 1

        # 2.5. Mark hypothesis as in_progress
        hypothesis_title = ""
        if hypothesis_id and not dry_run:
            try:
                update_hypothesis_status(working_dir, hypothesis_id, "in_progress")
                hyp_data = read_hypotheses(working_dir)
                for h in hyp_data.get("hypotheses", []):
                    if h["id"] == hypothesis_id:
                        hypothesis_title = h.get("title", "")
                        break
            except (KeyError, Exception):
                pass  # Non-fatal — hypothesis features are optional

        # 3. Run evaluation
        scorer_path = working_dir / config.scorer_script
        goal_path = working_dir / "goal.md"
        metrics = run_evaluation(
            working_dir, goal_path, scorer_path,
            timeout=config.scorer_timeout_seconds,
        )

        # 4. Compute overall score
        has_error = "error" in metrics
        if has_error:
            overall_score = 0.0
        else:
            scorable = {
                k: v for k, v in metrics.items()
                if isinstance(v, (int, float)) and not k.startswith("_")
            }
            overall_score = compute_overall_score(scorable)

        # 4.5. Run critic
        prev_for_critic = previous_best if previous_best is not None else 0.0
        score_history = _score_history(results)
        critic_verdict = run_critic(
            working_dir, overall_score, prev_for_critic,
            metrics, score_history, config,
        )

        # Try custom critic if it exists
        custom_critic_path = working_dir / config.critic_script
        custom_verdict = None  # type: Optional[CriticVerdict]
        custom_critic_fn = load_custom_critic(custom_critic_path)
        if custom_critic_fn:
            custom_verdict = run_custom_critic(
                custom_critic_fn, working_dir, overall_score,
                prev_for_critic, metrics, score_history,
            )

        # 5. Decide keep or revert
        config_dict = {
            "improvement_threshold": config.improvement_threshold,
            "exploration_budget_fraction": config.exploration_budget_fraction,
        }
        decision = should_keep(
            overall_score, previous_best, iteration,
            config.max_iterations, config_dict,
        )
        prev_for_reasoning = previous_best if previous_best is not None else 0.0
        reasoning = get_decision_reasoning(
            overall_score, prev_for_reasoning, decision, iteration,
        )

        # Critic can only force REVERT, never force KEEP
        critic_overrode = False
        if decision and not critic_verdict.is_valid:
            if critic_verdict.confidence >= config.critic_confidence_threshold:
                decision = False
                critic_overrode = True
                reasoning = "Critic override: {}".format(critic_verdict.reasoning)

        if decision and custom_verdict and not custom_verdict.is_valid:
            if custom_verdict.confidence >= config.critic_confidence_threshold:
                decision = False
                critic_overrode = True
                reasoning = "Custom critic override: {}".format(custom_verdict.reasoning)

        # 6. Persist state
        approach_label = "Iteration {}".format(iteration)
        if hypothesis_id:
            approach_label = "{}: {}".format(hypothesis_id, hypothesis_title or "hypothesis")

        if not dry_run:
            results_entry = {
                "iteration": iteration,
                "timestamp": _now_iso(),
                "approach": approach_label,
                "decision": "keep" if decision else "revert",
                "metrics": metrics,
                "overall_score": overall_score,
                "reasoning": reasoning,
            }
            if hypothesis_id:
                results_entry["hypothesis_id"] = hypothesis_id

            write_results_entry(working_dir, results_entry)

            progress_focus = "Iteration {}".format(iteration)
            if hypothesis_title:
                progress_focus = hypothesis_title

            write_progress_entry(working_dir, iteration, {
                "date": _today_str(),
                "focus": progress_focus,
                "what_we_tried": approach_label,
                "result": "Keep" if decision else "Revert",
                "metrics": "{:.4f} (previous best: {})".format(
                    overall_score, previous_best,
                ),
                "insights": reasoning,
                "next_steps": "Continue iterating" if decision else "Try different approach",
            })

        # 6.5. Mark hypothesis with test results
        if hypothesis_id and not dry_run and config.hypothesis_auto_mark:
            try:
                mark_tested(
                    working_dir, hypothesis_id, iteration,
                    overall_score, prev_for_reasoning, reasoning,
                )
            except (KeyError, Exception):
                pass  # Non-fatal

        # 7. Budget status
        updated_results = read_results(working_dir) if not dry_run else results
        total_iterations = updated_results["summary"].get("total_iterations", 0)
        if dry_run:
            total_iterations = max(total_iterations, iteration)
        budget_fraction = total_iterations / config.max_iterations if config.max_iterations > 0 else 1.0
        exhausted = total_iterations >= config.max_iterations

        scores = _score_history(updated_results)
        if exhausted:
            recommendation = "Budget exhausted — loop complete"
        elif has_plateaued(scores, config.plateau_window):
            recommendation = "Plateau detected — consider stopping"
        elif not decision and len(scores) >= 2:
            recommendation = "Score declined — consider changing approach"
        else:
            recommendation = "Continue — still improving"

        result_dict = {
            "iteration": iteration,
            "decision": "keep" if decision else "revert",
            "previous_best_score": previous_best,
            "current_score": overall_score,
            "improvement": overall_score - (previous_best or 0.0),
            "metrics": metrics,
            "reasoning": reasoning,
            "critic": {
                "is_valid": critic_verdict.is_valid,
                "confidence": critic_verdict.confidence,
                "concerns": critic_verdict.concerns,
                "recommendation": critic_verdict.recommendation,
                "overrode_decision": critic_overrode,
            },
            "budget_status": {
                "iterations_used": total_iterations,
                "iterations_budget": config.max_iterations,
                "budget_used_fraction": round(budget_fraction, 4),
                "exhausted": exhausted,
            },
            "recommendation": recommendation,
        }  # type: Dict[str, Any]

        if hypothesis_id:
            result_dict["hypothesis_id"] = hypothesis_id
            result_dict["hypothesis_title"] = hypothesis_title

        return result_dict

    except Exception as exc:
        return {
            "iteration": iteration,
            "decision": "error",
            "error": str(exc),
            "error_type": type(exc).__name__,
            "metrics": {},
            "current_score": 0.0,
            "previous_best_score": None,
            "reasoning": "Error during iteration: {}".format(exc),
            "recommendation": "Fix the error and retry",
        }


def get_loop_status(working_dir: Path) -> Dict[str, Any]:
    """Return current loop status.

    Reads results.json, goal.md, and config to build a complete status overview.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Dict with goal info, iteration counts, scores, budget usage,
        and a recommendation string.
    """
    working_dir = Path(working_dir)
    config = load_config(working_dir)
    results = read_results(working_dir)
    goal = read_goal(working_dir)

    summary = results.get("summary", {})
    iterations = results.get("iterations", [])
    total = summary.get("total_iterations", len(iterations))
    best_score = summary.get("best_score")
    best_iteration = summary.get("best_iteration")

    budget_fraction = total / config.max_iterations if config.max_iterations > 0 else 0.0
    budget_exhausted = total >= config.max_iterations

    scores = _score_history(results)
    plateaued = has_plateaued(scores, config.plateau_window)

    latest_score = None  # type: Optional[float]
    latest_decision = None  # type: Optional[str]
    if iterations:
        latest_score = iterations[-1].get("overall_score")
        latest_decision = iterations[-1].get("decision")

    # Recommendation
    if total == 0:
        recommendation = "Ready to begin"
    elif budget_exhausted:
        recommendation = "Budget exhausted"
    elif plateaued:
        recommendation = "Plateau detected — consider stopping or changing approach"
    elif latest_decision == "revert":
        recommendation = "Last iteration was reverted — try a different approach"
    else:
        recommendation = "In progress"

    # Approaches tried
    approaches_tried = []
    for it in iterations:
        approaches_tried.append({
            "iteration": it.get("iteration", "?"),
            "approach": it.get("approach", ""),
            "decision": it.get("decision", ""),
            "score": it.get("overall_score", 0.0),
        })

    # Hypothesis summary
    hyp_summary = {}  # type: Dict[str, Any]
    try:
        summary_data = get_hypothesis_summary(working_dir)
        counts = summary_data.get("counts", {})
        next_hyp = None
        try:
            next_item = get_next_hypothesis(working_dir)
            if next_item:
                next_hyp = {
                    "id": next_item["id"],
                    "title": next_item["title"],
                    "priority": next_item["priority_score"],
                }
        except Exception:
            pass

        hyp_summary = {
            "pending": counts.get("pending", 0),
            "in_progress": counts.get("in_progress", 0),
            "tested_promising": counts.get("tested_promising", 0),
            "tested_neutral": counts.get("tested_neutral", 0),
            "tested_dead": counts.get("tested_dead", 0),
            "next_suggested": next_hyp,
        }
    except Exception:
        pass

    return {
        "goal_title": goal.get("title", ""),
        "goal_status": goal.get("status", ""),
        "current_iteration": total,
        "max_iterations": config.max_iterations,
        "best_score": best_score,
        "best_iteration": best_iteration,
        "latest_score": latest_score,
        "latest_decision": latest_decision,
        "budget_used_fraction": round(budget_fraction, 4),
        "budget_exhausted": budget_exhausted,
        "plateaued": plateaued,
        "score_history": scores,
        "recommendation": recommendation,
        "approaches_tried": approaches_tried,
        "hypotheses_summary": hyp_summary,
    }


def revert_to_best(working_dir: Path) -> Dict[str, Any]:
    """Record a manual revert to the best-scoring iteration.

    ResearchLite manages loop state files (progress.md, results.json), not the
    agent's working artifacts. The agent is responsible for restoring its own
    files. This function records the revert in the loop history and optionally
    backs up current state.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Dict with revert info: reverted_to_iteration, restored_score, backup_path,
        message. On error, includes 'error' key.
    """
    working_dir = Path(working_dir)
    results = read_results(working_dir)
    config = load_config(working_dir)
    iterations = results.get("iterations", [])

    # Find best kept iteration
    best_iter = None  # type: Optional[int]
    best_score = None  # type: Optional[float]
    for it in iterations:
        if it.get("decision") == "keep":
            score = it.get("overall_score", 0.0)
            if best_score is None or score > best_score:
                best_score = score
                best_iter = it.get("iteration")

    if best_iter is None:
        return {"error": "Nothing to revert to — no successful iterations found"}

    # Optional backup
    backup_path = None  # type: Optional[str]
    if config.save_backups:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_dir = working_dir / ".loop" / "backups" / "pre_revert_{}".format(timestamp)
        backup_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("progress.md", "results.json"):
            src = working_dir / fname
            if src.exists():
                shutil.copy2(src, backup_dir / fname)
        backup_path = str(backup_dir)

    # Record the revert in progress and results
    revert_iteration = results["summary"].get("total_iterations", len(iterations)) + 1

    write_progress_entry(working_dir, revert_iteration, {
        "date": _today_str(),
        "focus": "Manual revert",
        "what_we_tried": "Reverted to iteration {} (score {:.4f})".format(best_iter, best_score),
        "result": "Revert",
        "metrics": "Restoring best score: {:.4f}".format(best_score),
        "insights": "Manual revert requested. Restoring to best known state.",
        "next_steps": "Agent should restore working artifacts to iteration {} state".format(best_iter),
    })

    write_results_entry(working_dir, {
        "iteration": revert_iteration,
        "timestamp": _now_iso(),
        "approach": "Manual revert to iteration {}".format(best_iter),
        "decision": "revert",
        "metrics": {},
        "overall_score": best_score,
        "reasoning": "Manual revert to best iteration {} (score {:.4f})".format(best_iter, best_score),
        "notes": "manual_revert",
    })

    return {
        "reverted": True,
        "reverted_to_iteration": best_iter,
        "restored_score": best_score,
        "backup_path": backup_path,
        "message": "Reverted to iteration {} (score: {:.4f})".format(best_iter, best_score),
    }


def generate_report(working_dir: Path, format: str = "markdown") -> str:
    """Generate a summary report of all iterations and results.

    Args:
        working_dir: Path to the loop working directory.
        format: Output format — 'text', 'json', or 'markdown'.

    Returns:
        The formatted report as a string.
    """
    working_dir = Path(working_dir)
    goal = read_goal(working_dir)
    progress = read_progress(working_dir)
    results = read_results(working_dir)

    iterations = results.get("iterations", [])
    summary = results.get("summary", {})
    total = summary.get("total_iterations", len(iterations))
    best_score = summary.get("best_score")
    best_iter = summary.get("best_iteration")
    recommendation = summary.get("recommendation", "")

    if format == "json":
        return json.dumps(results, indent=2, default=str)

    if format == "text":
        return _report_text(goal, progress, iterations, summary)

    return _report_markdown(goal, progress, iterations, summary)


def _report_markdown(
    goal: Dict[str, Any],
    progress: Dict[str, Any],
    iterations: List[Dict[str, Any]],
    summary: Dict[str, Any],
) -> str:
    """Build a markdown-formatted report."""
    title = goal.get("title", "Unknown")
    objective = goal.get("objective", "")
    status = goal.get("status", "")
    total = summary.get("total_iterations", 0)
    best_score = summary.get("best_score")
    best_iter = summary.get("best_iteration")
    recommendation = summary.get("recommendation", "")

    best_str = "{:.4f} (iteration {})".format(best_score, best_iter) if best_score is not None else "N/A"

    lines = [
        "# ResearchLite Report: {}".format(title),
        "",
        "**Objective:** {}".format(objective),
        "**Status:** {} | **Iterations:** {} | **Best Score:** {}".format(
            status, total, best_str,
        ),
        "",
        "## Iteration Summary",
        "",
        "| # | Approach | Score | Decision | Notes |",
        "|---|----------|-------|----------|-------|",
    ]

    for it in iterations:
        num = it.get("iteration", "?")
        approach = it.get("approach", "")
        score = it.get("overall_score", 0.0)
        decision = it.get("decision", "")
        reasoning = it.get("reasoning", "")
        # Truncate reasoning for the table
        short_reason = reasoning[:60] + "..." if len(reasoning) > 60 else reasoning
        lines.append("| {} | {} | {:.4f} | {} | {} |".format(
            num, approach, score, decision, short_reason,
        ))

    lines.append("")
    lines.append("## Score Trajectory")
    lines.append("")

    scores = [it.get("overall_score", 0.0) for it in iterations]
    if scores:
        trajectory = " -> ".join("{:.4f}".format(s) for s in scores)
        lines.append(trajectory)
    else:
        lines.append("No iterations completed.")

    lines.append("")
    lines.append("## Key Learnings")
    lines.append("")

    prog_summary = progress.get("summary", "")
    if prog_summary:
        lines.append(prog_summary)
        lines.append("")

    constraints = progress.get("constraints_discovered", [])
    if constraints:
        for c in constraints:
            lines.append("- {}".format(c))
        lines.append("")

    if not prog_summary and not constraints:
        lines.append("No learnings recorded yet.")
        lines.append("")

    lines.append("## Recommendation")
    lines.append("")
    lines.append(recommendation if recommendation else "No recommendation available.")
    lines.append("")
    lines.append("---")
    lines.append("*Generated by ResearchLite v0.2.0*")

    return "\n".join(lines)


def _report_text(
    goal: Dict[str, Any],
    progress: Dict[str, Any],
    iterations: List[Dict[str, Any]],
    summary: Dict[str, Any],
) -> str:
    """Build a plain-text report."""
    title = goal.get("title", "Unknown")
    objective = goal.get("objective", "")
    total = summary.get("total_iterations", 0)
    best_score = summary.get("best_score")
    best_iter = summary.get("best_iteration")
    recommendation = summary.get("recommendation", "")

    lines = [
        "ResearchLite Report: {}".format(title),
        "=" * 50,
        "Objective: {}".format(objective),
        "Iterations: {}".format(total),
    ]

    if best_score is not None:
        lines.append("Best Score: {:.4f} (iteration {})".format(best_score, best_iter))
    else:
        lines.append("Best Score: N/A")

    lines.append("")
    lines.append("Iteration History:")
    for it in iterations:
        num = it.get("iteration", "?")
        score = it.get("overall_score", 0.0)
        decision = it.get("decision", "")
        lines.append("  #{}: score={:.4f}, decision={}".format(num, score, decision))

    lines.append("")
    lines.append("Recommendation: {}".format(recommendation))

    return "\n".join(lines)
