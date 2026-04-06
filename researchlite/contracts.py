"""File I/O for goal.md, progress.md, and results.json — the loop's shared state."""

import json
import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Path to the templates directory (relative to this file's package)
_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def _extract_section(text: str, header: str, stop_headers: Optional[List[str]] = None) -> str:
    """Extract text between a markdown bold header and the next bold header or separator.

    Args:
        text: The full markdown text.
        header: The bold header to find, e.g. "Objective".
        stop_headers: Optional list of headers that mark the end of this section.
            If None, stops at the next **Header:** or --- line.

    Returns:
        The extracted text, stripped of leading/trailing whitespace.
    """
    # Match **Header:** with optional trailing space
    pattern = re.compile(
        r"\*\*" + re.escape(header) + r":\*\*\s*",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return ""

    start = match.end()
    remaining = text[start:]

    # Find end: next **Something:** header, or --- separator
    end_pattern = re.compile(r"^(?:\*\*\w[\w\s&]*:\*\*|---)", re.MULTILINE)
    end_match = end_pattern.search(remaining)
    if end_match:
        section = remaining[: end_match.start()]
    else:
        section = remaining

    return section.strip()


def _extract_bullet_list(text: str) -> List[str]:
    """Extract bullet items (lines starting with '- ') from a block of text.

    Args:
        text: Text block that may contain bullet lines.

    Returns:
        List of bullet item strings with the '- ' prefix removed.
    """
    items = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            items.append(stripped[2:].strip())
    return items


def read_goal(working_dir: Path) -> Dict[str, Any]:
    """Read and parse goal.md from the working directory.

    Parses the structured markdown format into a dict with keys: title, objective,
    success_criteria, context, constraints, hypothesis, status, created,
    last_updated, raw.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Parsed goal data. If the file doesn't exist, returns a dict with empty
        values and status='not_found'.
    """
    goal_path = working_dir / "goal.md"
    if not goal_path.exists():
        return {
            "title": "",
            "objective": "",
            "success_criteria": [],
            "context": "",
            "constraints": [],
            "hypothesis": "",
            "status": "not_found",
            "created": "",
            "last_updated": "",
            "raw": "",
        }

    try:
        text = goal_path.read_text(encoding="utf-8")
    except OSError:
        return {
            "title": "",
            "objective": "",
            "success_criteria": [],
            "context": "",
            "constraints": [],
            "hypothesis": "",
            "status": "read_error",
            "created": "",
            "last_updated": "",
            "raw": "",
        }

    # Title: first line matching "# Goal: ..."
    title = ""
    title_match = re.search(r"^#\s+Goal:\s*(.+)$", text, re.MULTILINE)
    if title_match:
        title = title_match.group(1).strip()

    # Objective
    objective = _extract_section(text, "Objective")

    # Success Criteria — extract section then parse bullets
    criteria_text = _extract_section(text, "Success Criteria")
    success_criteria = _extract_bullet_list(criteria_text)

    # Context & Background
    context = _extract_section(text, "Context & Background")

    # Constraints
    constraints_text = _extract_section(text, "Constraints")
    constraints = _extract_bullet_list(constraints_text)

    # Initial Hypothesis
    hypothesis = _extract_section(text, "Initial Hypothesis")

    # Footer fields: Status, Created, Last Updated
    status = ""
    status_match = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    if status_match:
        status = status_match.group(1).strip()

    created = ""
    created_match = re.search(r"\*\*Created:\*\*\s*(.+)", text)
    if created_match:
        created = created_match.group(1).strip()

    last_updated = ""
    updated_match = re.search(r"\*\*Last Updated:\*\*\s*(.+)", text)
    if updated_match:
        last_updated = updated_match.group(1).strip()

    return {
        "title": title,
        "objective": objective,
        "success_criteria": success_criteria,
        "context": context,
        "constraints": constraints,
        "hypothesis": hypothesis,
        "status": status,
        "created": created,
        "last_updated": last_updated,
        "raw": text,
    }


def read_progress(working_dir: Path) -> Dict[str, Any]:
    """Read and parse progress.md from the working directory.

    Returns a dict with keys: summary, iterations (list of dicts),
    constraints_discovered, techniques_tried, last_iteration, total_time_spent,
    compute_used, status, raw.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Parsed progress data. If the file doesn't exist, returns an empty structure.
    """
    empty = {
        "summary": "",
        "iterations": [],
        "constraints_discovered": [],
        "techniques_tried": [],
        "last_iteration": 0,
        "total_time_spent": "",
        "compute_used": "",
        "status": "",
        "raw": "",
    }

    progress_path = working_dir / "progress.md"
    if not progress_path.exists():
        return empty

    try:
        text = progress_path.read_text(encoding="utf-8")
    except OSError:
        return empty

    result = dict(empty)
    result["raw"] = text

    # Summary: between "## Summary" and the first "---"
    summary_match = re.search(
        r"##\s+Summary\s*\n(.*?)(?=\n---|\n##\s)",
        text,
        re.DOTALL,
    )
    if summary_match:
        result["summary"] = summary_match.group(1).strip()

    # Iterations: split on "## Iteration \d+"
    iter_blocks = re.split(r"(?=##\s+Iteration\s+\d+)", text)
    iterations = []  # type: List[Dict[str, Any]]
    for block in iter_blocks:
        header_match = re.match(
            r"##\s+Iteration\s+(\d+)(?::\s*(\S+))?\s*(?:—\s*(.+))?",
            block,
        )
        if not header_match:
            continue

        number = int(header_match.group(1))
        date = (header_match.group(2) or "").strip()
        focus = (header_match.group(3) or "").strip()

        def _field(name: str) -> str:
            pat = re.compile(
                r"\*\*" + re.escape(name) + r":\*\*\s*(.*?)(?=\n\*\*|\n---|\n##|\Z)",
                re.DOTALL,
            )
            m = pat.search(block)
            return m.group(1).strip() if m else ""

        iterations.append({
            "number": number,
            "date": date,
            "focus": focus,
            "what_we_tried": _field("What We Tried") or _field("Action"),
            "result": _field("Result") or _field("Decision"),
            "metrics": _field("Metrics") or _field("Score"),
            "insights": _field("Insights"),
            "next_steps": _field("Next Steps"),
        })

    result["iterations"] = iterations

    # Key Constraints Discovered
    constraints_match = re.search(
        r"##\s+Key Constraints Discovered\s*\n(.*?)(?=\n##|\n---|\Z)",
        text,
        re.DOTALL,
    )
    if constraints_match:
        raw_constraints = constraints_match.group(1).strip()
        result["constraints_discovered"] = _extract_bullet_list(raw_constraints)

    # Techniques Tried (markdown table)
    techniques = []  # type: List[Dict[str, str]]
    table_match = re.search(
        r"##\s+Techniques Tried\s*\n(.*?)(?=\n##|\n---|\Z)",
        text,
        re.DOTALL,
    )
    if table_match:
        table_text = table_match.group(1)
        for line in table_text.splitlines():
            line = line.strip()
            if not line.startswith("|") or line.startswith("|--") or line.startswith("| Technique"):
                continue
            cells = [c.strip() for c in line.split("|")]
            # Split produces empty strings at start/end
            cells = [c for c in cells if c]
            if len(cells) >= 3 and cells[0] != "(none yet)":
                techniques.append({
                    "technique": cells[0],
                    "status": cells[1],
                    "impact": cells[2],
                })
    result["techniques_tried"] = techniques

    # Footer fields
    last_iter_match = re.search(r"\*\*Last Iteration:\*\*\s*(\d+)", text)
    result["last_iteration"] = int(last_iter_match.group(1)) if last_iter_match else 0

    time_match = re.search(r"\*\*Total Time Spent:\*\*\s*(.+)", text)
    result["total_time_spent"] = time_match.group(1).strip() if time_match else ""

    compute_match = re.search(r"\*\*Compute Used:\*\*\s*(.+)", text)
    result["compute_used"] = compute_match.group(1).strip() if compute_match else ""

    status_match = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    result["status"] = status_match.group(1).strip() if status_match else ""

    return result


def read_results(working_dir: Path) -> Dict[str, Any]:
    """Read and parse results.json from the working directory.

    Validates the structure and returns a default if the file is missing or malformed.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Parsed results data with guaranteed 'goal_id', 'iterations' (list),
        and 'summary' keys.
    """
    default = {
        "goal_id": "",
        "created": "",
        "last_updated": "",
        "metadata": {
            "success_criteria": [],
            "eval_script": "evaluation/scorer.py",
            "eval_version": "1.0",
        },
        "iterations": [],
        "summary": {
            "best_iteration": None,
            "best_score": None,
            "total_iterations": 0,
            "improvement_trajectory": "not_started",
            "budget_status": "",
            "recommendation": "Ready to begin",
        },
    }

    results_path = working_dir / "results.json"
    if not results_path.exists():
        return default

    try:
        with open(results_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Malformed results.json in %s: %s", working_dir, exc)
        return default

    if not isinstance(data, dict):
        logger.warning("results.json is not a dict in %s", working_dir)
        return default

    # Ensure required keys with correct types
    if "goal_id" not in data:
        data["goal_id"] = ""
    if "iterations" not in data or not isinstance(data["iterations"], list):
        data["iterations"] = []
    if "summary" not in data or not isinstance(data["summary"], dict):
        data["summary"] = dict(default["summary"])

    return data


def write_progress_entry(working_dir: Path, iteration: int, entry: Dict[str, Any]) -> None:
    """Append a new iteration entry to progress.md.

    The entry is formatted as a markdown block and inserted before the
    'Key Constraints Discovered' section if it exists, otherwise appended.

    Args:
        working_dir: Path to the loop working directory.
        iteration: The iteration number.
        entry: Dict with keys: date, focus, what_we_tried, result, metrics,
            insights, next_steps. Missing keys default to empty strings.
    """
    progress_path = working_dir / "progress.md"

    # Create from template if missing
    if not progress_path.exists():
        template_path = _TEMPLATES_DIR / "progress.md.template"
        if template_path.exists():
            shutil.copy2(template_path, progress_path)
        else:
            progress_path.write_text("# Progress Log\n\n## Summary\nNo iterations yet.\n\n---\n")

    text = progress_path.read_text(encoding="utf-8")

    date = entry.get("date", "")
    focus = entry.get("focus", "")
    header_parts = [str(iteration)]
    if date:
        header_parts.append(date)
    header_suffix = ""
    if focus:
        header_suffix = " — " + focus

    block_lines = [
        "",
        "## Iteration {}{}\n".format(": ".join(header_parts), header_suffix),
        "**What We Tried:** {}\n".format(entry.get("what_we_tried", "")),
        "**Result:** {}\n".format(entry.get("result", "")),
        "**Metrics:** {}\n".format(entry.get("metrics", "")),
        "**Insights:** {}\n".format(entry.get("insights", "")),
        "**Next Steps:** {}\n".format(entry.get("next_steps", "")),
        "",
        "---",
        "",
    ]
    block = "\n".join(block_lines)

    # Insert before "## Key Constraints Discovered" if present
    insert_marker = "## Key Constraints Discovered"
    if insert_marker in text:
        idx = text.index(insert_marker)
        text = text[:idx] + block + text[idx:]
    else:
        text = text.rstrip() + "\n" + block

    # Update footer stats
    text = re.sub(
        r"\*\*Last Iteration:\*\*\s*.+",
        "**Last Iteration:** {}".format(iteration),
        text,
    )
    if entry.get("total_time_spent"):
        text = re.sub(
            r"\*\*Total Time Spent:\*\*\s*.+",
            "**Total Time Spent:** {}".format(entry["total_time_spent"]),
            text,
        )
    if entry.get("compute_used"):
        text = re.sub(
            r"\*\*Compute Used:\*\*\s*.+",
            "**Compute Used:** {}".format(entry["compute_used"]),
            text,
        )

    progress_path.write_text(text, encoding="utf-8")


def write_results_entry(working_dir: Path, iteration_data: Dict[str, Any]) -> None:
    """Append a new iteration to results.json and update the summary.

    Reads the existing results.json (or creates from template), appends the
    iteration data, recalculates summary stats, and writes back.

    Args:
        working_dir: Path to the loop working directory.
        iteration_data: Dict with keys: iteration (int), timestamp (ISO string),
            approach (string), decision ('keep' or 'revert'), metrics (dict),
            overall_score (float), reasoning (string), notes (string, optional).
    """
    results_path = working_dir / "results.json"

    # Load or create
    if results_path.exists():
        data = read_results(working_dir)
    else:
        template_path = _TEMPLATES_DIR / "results.json.template"
        if template_path.exists():
            with open(template_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = read_results(working_dir)  # returns default

    # Append iteration
    data["iterations"].append(iteration_data)
    data["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Recalculate summary
    iterations = data["iterations"]
    total = len(iterations)

    # Find best kept iteration
    best_iter = None  # type: Optional[int]
    best_score = None  # type: Optional[float]
    for it in iterations:
        if it.get("decision") == "keep":
            score = it.get("overall_score", 0.0)
            if best_score is None or score > best_score:
                best_score = score
                best_iter = it.get("iteration")

    # Improvement trajectory
    trajectory = "not_started"
    if total >= 3:
        recent_scores = [
            it.get("overall_score", 0.0) for it in iterations[-3:]
        ]
        if recent_scores[-1] > recent_scores[0] + 0.01:
            trajectory = "improving"
        elif recent_scores[-1] < recent_scores[0] - 0.01:
            trajectory = "declining"
        else:
            trajectory = "plateau"
    elif total >= 1:
        trajectory = "improving"

    # Recommendation
    if trajectory == "improving":
        recommendation = "Continue — still improving"
    elif trajectory == "plateau":
        recommendation = "Consider stopping — plateau detected"
    elif trajectory == "declining":
        recommendation = "Consider reverting — scores are declining"
    else:
        recommendation = "Ready to begin"

    data["summary"] = {
        "best_iteration": best_iter,
        "best_score": best_score,
        "total_iterations": total,
        "improvement_trajectory": trajectory,
        "budget_status": data.get("summary", {}).get("budget_status", ""),
        "recommendation": recommendation,
    }

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def initialize_files(working_dir: Path, goal_text: str, config: Dict[str, Any]) -> None:
    """Create goal.md, progress.md, results.json, config.yaml, and evaluation/ from templates.

    Existing files are never overwritten. A warning is logged and the file is skipped.

    Args:
        working_dir: Path to the loop working directory (created if needed).
        goal_text: The goal text. If it starts with '# Goal:', written directly.
            Otherwise wrapped in the goal.md template format.
        config: Configuration overrides to merge into config.yaml.
    """
    working_dir = Path(working_dir)
    working_dir.mkdir(parents=True, exist_ok=True)
    eval_dir = working_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # --- goal.md ---
    goal_path = working_dir / "goal.md"
    if goal_path.exists():
        logger.warning("goal.md already exists in %s, skipping", working_dir)
    else:
        if goal_text.strip().startswith("# Goal:"):
            goal_content = goal_text
        else:
            goal_content = _build_goal_from_text(goal_text, now)
        goal_path.write_text(goal_content, encoding="utf-8")

    # --- progress.md ---
    progress_path = working_dir / "progress.md"
    if progress_path.exists():
        logger.warning("progress.md already exists in %s, skipping", working_dir)
    else:
        template = _TEMPLATES_DIR / "progress.md.template"
        if template.exists():
            shutil.copy2(template, progress_path)
        else:
            progress_path.write_text(
                "# Progress Log\n\n## Summary\nNo iterations completed yet.\n",
                encoding="utf-8",
            )

    # --- results.json ---
    results_path = working_dir / "results.json"
    if results_path.exists():
        logger.warning("results.json already exists in %s, skipping", working_dir)
    else:
        # Generate a goal_id from the goal text
        goal_id = re.sub(r"[^a-z0-9]+", "-", goal_text.lower().strip()[:60]).strip("-")
        if not goal_id:
            goal_id = "loop-" + now.replace(":", "-").replace(".", "-")

        template = _TEMPLATES_DIR / "results.json.template"
        if template.exists():
            with open(template, "r", encoding="utf-8") as f:
                results_data = json.load(f)
        else:
            results_data = {
                "goal_id": "",
                "created": "",
                "last_updated": "",
                "metadata": {"success_criteria": [], "eval_script": "evaluation/scorer.py", "eval_version": "1.0"},
                "iterations": [],
                "summary": {
                    "best_iteration": None,
                    "best_score": None,
                    "total_iterations": 0,
                    "improvement_trajectory": "not_started",
                    "budget_status": "",
                    "recommendation": "Ready to begin",
                },
            }

        results_data["goal_id"] = goal_id
        results_data["created"] = now
        results_data["last_updated"] = now

        with open(results_path, "w", encoding="utf-8") as f:
            json.dump(results_data, f, indent=2)

    # --- config.yaml ---
    config_path = working_dir / "config.yaml"
    if config_path.exists():
        logger.warning("config.yaml already exists in %s, skipping", working_dir)
    else:
        template = _TEMPLATES_DIR / "config.yaml.template"
        if template.exists():
            config_text = template.read_text(encoding="utf-8")
        else:
            config_text = "# ResearchLite Configuration\n"

        # Apply config overrides by rewriting known YAML values
        if config.get("time_budget_minutes"):
            config_text = re.sub(
                r"time_minutes:\s*\d+",
                "time_minutes: {}".format(config["time_budget_minutes"]),
                config_text,
            )
        if config.get("compute_budget"):
            config_text = re.sub(
                r"compute_calls:\s*\d+",
                "compute_calls: {}".format(config["compute_budget"]),
                config_text,
            )
        if config.get("max_iterations"):
            config_text = re.sub(
                r"iterations:\s*\d+",
                "iterations: {}".format(config["max_iterations"]),
                config_text,
            )

        config_path.write_text(config_text, encoding="utf-8")

    # --- hypotheses.json ---
    hyp_path = working_dir / "hypotheses.json"
    if hyp_path.exists():
        logger.warning("hypotheses.json already exists in %s, skipping", working_dir)
    else:
        template = _TEMPLATES_DIR / "hypotheses.json.template"
        if template.exists():
            shutil.copy2(template, hyp_path)
        else:
            hyp_data = {
                "hypotheses": [],
                "metadata": {
                    "total_generated": 0,
                    "total_tested": 0,
                    "total_promising": 0,
                    "total_dead": 0,
                    "last_updated": now,
                },
            }
            with open(hyp_path, "w", encoding="utf-8") as f:
                json.dump(hyp_data, f, indent=2)

    # --- evaluation/scorer.py ---
    scorer_path = eval_dir / "scorer.py"
    if scorer_path.exists():
        logger.warning("evaluation/scorer.py already exists in %s, skipping", working_dir)
    else:
        template = _TEMPLATES_DIR / "evaluation" / "default_scorer.py"
        if template.exists():
            shutil.copy2(template, scorer_path)


def _build_goal_from_text(text: str, timestamp: str) -> str:
    """Wrap plain goal text in the goal.md template format.

    Args:
        text: Plain text description of the goal.
        timestamp: ISO timestamp string.

    Returns:
        Formatted goal.md content.
    """
    # Use first sentence or first 80 chars as the title
    first_line = text.strip().split("\n")[0]
    title = first_line[:80].rstrip(".")

    return (
        "# Goal: {title}\n"
        "\n"
        "**Objective:** {objective}\n"
        "\n"
        "**Success Criteria:**\n"
        "- [To be defined by agent]\n"
        "\n"
        "**Context & Background:**\n"
        "{context}\n"
        "\n"
        "**Constraints:**\n"
        "- [To be defined]\n"
        "\n"
        "**Initial Hypothesis:**\n"
        "[To be filled by agent on first iteration]\n"
        "\n"
        "---\n"
        "\n"
        "**Status:** Not Started\n"
        "**Created:** {created}\n"
        "**Last Updated:** {updated}\n"
    ).format(
        title=title,
        objective=text.strip(),
        context=text.strip(),
        created=timestamp,
        updated=timestamp,
    )
