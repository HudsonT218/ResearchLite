"""CLI argument parsing and command routing for ResearchLite."""

import argparse
import json
import logging
import re
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from researchlite.config import load_config
from researchlite.contracts import initialize_files
from researchlite.loop import generate_report, get_loop_status, revert_to_best, run_iteration


BANNER = """
ResearchLite — A research and improvement loop for AI agents.
The agent brings the brain. This tool brings the process.
"""


def parse_time_budget(budget_str: str) -> int:
    """Convert a time budget string like '30m', '1h', '90m' to minutes.

    Supports formats: '30m', '1h', '1h30m', '90'. Plain integers are
    treated as minutes. Falls back to 30 if parsing fails.

    Args:
        budget_str: The time budget string.

    Returns:
        Total minutes as an integer.
    """
    budget_str = budget_str.strip().lower()

    # Try "NhMm" compound format
    match = re.match(r"^(?:(\d+)h)?(?:(\d+)m?)?$", budget_str)
    if match:
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        total = hours * 60 + minutes
        if total > 0:
            return total

    # Fallback
    return 30


def cmd_init(args: argparse.Namespace) -> None:
    """Initialize a new loop directory with goal, progress, results, and evaluation files."""
    working_dir = Path(args.working_dir).resolve()

    # Get goal text
    goal_text = ""
    if args.goal:
        goal_text = args.goal
    elif args.goal_file:
        goal_path = Path(args.goal_file)
        if not goal_path.exists():
            print("Error: goal file not found: {}".format(args.goal_file), file=sys.stderr)
            sys.exit(1)
        goal_text = goal_path.read_text(encoding="utf-8")
    else:
        print("Error: provide --goal or --goal-file", file=sys.stderr)
        sys.exit(1)

    # Parse time budget
    time_minutes = parse_time_budget(args.time_budget)

    # Build config overrides
    config = {
        "time_budget_minutes": time_minutes,
        "compute_budget": args.compute_budget,
    }

    # Initialize
    initialize_files(working_dir, goal_text, config)

    # Copy custom eval script if provided
    if args.eval_script:
        eval_src = Path(args.eval_script)
        if eval_src.exists():
            eval_dest = working_dir / "evaluation" / "scorer.py"
            eval_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(eval_src, eval_dest)
            print("Custom scorer copied to {}".format(eval_dest))
        else:
            print("Warning: eval script not found: {}".format(args.eval_script), file=sys.stderr)

    print("Initialized ResearchLite loop in {}".format(working_dir))
    print("  goal.md — created")
    print("  progress.md — created")
    print("  results.json — created")
    print("  evaluation/scorer.py — created")
    print("  config.yaml — created")
    print("")
    print("Ready for agent to run: researchlite run --working-dir {}".format(working_dir))


def cmd_run(args: argparse.Namespace) -> None:
    """Execute one evaluation pass of the loop."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    config = load_config(working_dir)

    if args.debug:
        logging.basicConfig(level=logging.DEBUG)

    result = run_iteration(
        working_dir=working_dir,
        iteration=args.iteration,
        config=config,
        dry_run=args.dry_run,
    )

    # Always output JSON (agents parse this)
    print(json.dumps(result, indent=2, default=str))


def cmd_status(args: argparse.Namespace) -> None:
    """Show the current loop status."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    status = get_loop_status(working_dir)

    if args.format == "json":
        print(json.dumps(status, indent=2, default=str))
    else:
        print("ResearchLite Loop Status")
        print("=" * 40)
        print("Goal: {}".format(status.get("goal_title", "Unknown")))
        print("Status: {}".format(status.get("goal_status", "Unknown")))
        print("Iterations: {} / {}".format(
            status.get("current_iteration", 0),
            status.get("max_iterations", "?"),
        ))
        best = status.get("best_score")
        if best is not None:
            print("Best Score: {:.4f} (iteration {})".format(
                best, status.get("best_iteration", "?"),
            ))
        else:
            print("Best Score: None (no iterations yet)")
        latest = status.get("latest_score")
        if latest is not None:
            print("Latest Score: {:.4f} ({})".format(
                latest, status.get("latest_decision", "?"),
            ))
        print("Budget Used: {:.0%}".format(status.get("budget_used_fraction", 0)))
        print("Recommendation: {}".format(status.get("recommendation", "")))


def cmd_revert(args: argparse.Namespace) -> None:
    """Roll back to the last 'keep' state."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    result = revert_to_best(working_dir)

    if "error" in result:
        print("Error: {}".format(result["error"]), file=sys.stderr)
        sys.exit(1)

    print(result.get("message", "Revert complete"))
    if result.get("backup_path"):
        print("Backup saved to: {}".format(result["backup_path"]))


def cmd_report(args: argparse.Namespace) -> None:
    """Generate a summary report of all iterations."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    report = generate_report(working_dir, format=args.format)

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(report, encoding="utf-8")
        print("Report written to {}".format(output_path))
    else:
        print(report)


def build_parser() -> argparse.ArgumentParser:
    """Build and return the argument parser with all subcommands."""
    parser = argparse.ArgumentParser(
        prog="researchlite",
        description=BANNER,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # --- init ---
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize a new loop directory",
        description="Set up a new ResearchLite loop with goal, progress, results, and evaluation files.",
    )
    init_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory (will be created if it doesn't exist)",
    )
    init_parser.add_argument(
        "--goal",
        help="Goal text to write directly into goal.md",
    )
    init_parser.add_argument(
        "--goal-file",
        help="Path to an existing goal file to copy into the loop directory",
    )
    init_parser.add_argument(
        "--time-budget",
        default="30m",
        help="Time budget for the loop (e.g. '30m', '1h'). Default: 30m",
    )
    init_parser.add_argument(
        "--compute-budget",
        type=int,
        default=50,
        help="Maximum number of compute calls / iterations. Default: 50",
    )
    init_parser.add_argument(
        "--eval-script",
        help="Path to a custom evaluation scorer script",
    )
    init_parser.set_defaults(func=cmd_init)

    # --- run ---
    run_parser = subparsers.add_parser(
        "run",
        help="Execute one evaluation pass",
        description="Run one iteration of the research loop: evaluate, compare, decide keep or revert.",
    )
    run_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    run_parser.add_argument(
        "--iteration",
        type=int,
        help="Override the iteration number (default: auto-increment)",
    )
    run_parser.add_argument(
        "--skip-eval",
        action="store_true",
        help="Skip evaluation and just record the iteration",
    )
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run evaluation but don't update state files",
    )
    run_parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug output",
    )
    run_parser.set_defaults(func=cmd_run)

    # --- status ---
    status_parser = subparsers.add_parser(
        "status",
        help="Show current loop status",
        description="Display the current state of a ResearchLite loop: iteration count, scores, budget usage.",
    )
    status_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    status_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format. Default: text",
    )
    status_parser.set_defaults(func=cmd_status)

    # --- revert ---
    revert_parser = subparsers.add_parser(
        "revert",
        help="Roll back to last 'keep' state",
        description="Revert the working directory to the last state that was marked 'keep'.",
    )
    revert_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    revert_parser.set_defaults(func=cmd_revert)

    # --- report ---
    report_parser = subparsers.add_parser(
        "report",
        help="Generate summary report",
        description="Generate a summary report of all iterations, scores, and decisions.",
    )
    report_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    report_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Report output format. Default: markdown",
    )
    report_parser.add_argument(
        "--output",
        help="Path to write the report file (default: stdout)",
    )
    report_parser.set_defaults(func=cmd_report)

    return parser


def main(argv: Optional[List[str]] = None) -> None:
    """Main entry point for the ResearchLite CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    args.func(args)
