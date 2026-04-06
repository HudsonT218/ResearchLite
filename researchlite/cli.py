"""CLI argument parsing and command routing for ResearchLite."""

import argparse
import json
import logging
import re
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from researchlite.config import LoopConfig, load_config
from researchlite.contracts import initialize_files
from researchlite.loop import generate_report, get_loop_status, revert_to_best, run_iteration
from researchlite.research.base import SearchResult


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

    # Auto-setup prompt if terminal is interactive and no research configured
    config_path = working_dir / "config.yaml"
    if sys.stdin.isatty():
        from researchlite.config import load_config as _load_cfg
        current_cfg = _load_cfg(working_dir)
        if current_cfg.research_provider == "auto":
            try:
                answer = input("No research provider configured. Run setup now? [Y/n] ").strip()
                if not answer or answer.lower() in ("y", "yes"):
                    from researchlite.setup_tui import run_setup_interactive
                    run_setup_interactive(working_dir)
            except (EOFError, KeyboardInterrupt):
                pass  # Non-interactive or user cancelled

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
        hypothesis_id=getattr(args, "hypothesis", None),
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


def cmd_setup(args: argparse.Namespace) -> None:
    """Run the research provider setup flow."""
    working_dir = Path(args.working_dir).resolve()
    working_dir.mkdir(parents=True, exist_ok=True)

    from researchlite.setup_tui import run_setup_interactive, run_setup_non_interactive

    if args.non_interactive:
        result = run_setup_non_interactive(
            working_dir,
            provider=getattr(args, "provider", None) or "auto",
            depth=getattr(args, "depth", None) or "standard",
            local_dir=getattr(args, "local_dir", None) or "",
        )
        print(json.dumps(result, indent=2, default=str))
    else:
        run_setup_interactive(working_dir)


def cmd_hypothesize(args: argparse.Namespace) -> None:
    """Add a new hypothesis to the backlog."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    from researchlite.hypotheses import write_hypothesis

    hypothesis = {
        "title": args.title,
        "description": getattr(args, "description", "") or "",
        "estimated_impact": getattr(args, "impact", 0.5),
        "complexity": getattr(args, "complexity", 3),
        "novelty": getattr(args, "novelty", 3),
        "source": getattr(args, "source", "manual") or "manual",
    }

    try:
        hyp_id = write_hypothesis(working_dir, hypothesis)
    except ValueError as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        sys.exit(1)

    from researchlite.hypotheses import read_hypotheses

    data = read_hypotheses(working_dir)
    hyp = None
    for h in data["hypotheses"]:
        if h["id"] == hyp_id:
            hyp = h
            break

    output = {
        "id": hyp_id,
        "title": args.title,
        "priority_score": hyp["priority_score"] if hyp else 0.0,
        "status": "pending",
        "message": "Hypothesis {} added to backlog".format(hyp_id),
    }
    print(json.dumps(output, indent=2, default=str))


def cmd_suggest(args: argparse.Namespace) -> None:
    """Get the best hypothesis to try next."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    from researchlite.hypotheses import get_hypothesis_summary, get_next_hypothesis

    next_hyp = get_next_hypothesis(working_dir)
    summary = get_hypothesis_summary(working_dir)

    backlog_summary = summary["counts"]

    if next_hyp:
        output = {
            "hypothesis": {
                "id": next_hyp["id"],
                "title": next_hyp["title"],
                "description": next_hyp.get("description", ""),
                "priority_score": next_hyp["priority_score"],
                "status": next_hyp["status"],
            },
            "backlog_summary": backlog_summary,
            "message": "Suggested: {} (priority {:.2f})".format(
                next_hyp["id"], next_hyp["priority_score"]
            ),
        }
    else:
        output = {
            "hypothesis": None,
            "backlog_summary": backlog_summary,
            "message": (
                "No pending hypotheses. Add some with "
                "'researchlite hypothesize' or run research first."
            ),
        }

    if getattr(args, "format", "json") == "json":
        print(json.dumps(output, indent=2, default=str))
    else:
        if next_hyp:
            print("Suggested Hypothesis: {} — {}".format(next_hyp["id"], next_hyp["title"]))
            print("Priority: {:.2f}".format(next_hyp["priority_score"]))
            if next_hyp.get("description"):
                print("Description: {}".format(next_hyp["description"]))
        else:
            print(output["message"])


def cmd_backlog(args: argparse.Namespace) -> None:
    """View the hypothesis backlog."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    from researchlite.hypotheses import read_hypotheses

    data = read_hypotheses(working_dir)
    hypotheses = data["hypotheses"]

    # Filter by status
    status_filter = getattr(args, "status", "all")
    if status_filter == "pending":
        hypotheses = [h for h in hypotheses if h.get("status") == "pending"]
    elif status_filter == "promising":
        hypotheses = [h for h in hypotheses if h.get("status") == "tested_promising"]
    elif status_filter == "dead":
        hypotheses = [h for h in hypotheses if h.get("status") == "tested_dead"]
    # "all" — no filtering

    # Sort by priority
    hypotheses.sort(key=lambda h: h.get("priority_score", 0.0), reverse=True)

    # Limit
    limit = getattr(args, "limit", 20)
    hypotheses = hypotheses[:limit]

    if getattr(args, "format", "json") == "json":
        output = {
            "hypotheses": hypotheses,
            "total": len(data["hypotheses"]),
            "showing": len(hypotheses),
            "filter": status_filter,
        }
        print(json.dumps(output, indent=2, default=str))
    else:
        if not hypotheses:
            print("No hypotheses found (filter: {}).".format(status_filter))
            return

        print("Hypothesis Backlog ({} of {} shown, filter: {})".format(
            len(hypotheses), len(data["hypotheses"]), status_filter,
        ))
        print("=" * 60)
        for h in hypotheses:
            print("{} [{}] — {} (priority: {:.2f})".format(
                h["id"], h["status"], h["title"], h["priority_score"],
            ))
            if h.get("description"):
                print("   {}".format(h["description"][:80]))
            if h.get("test_result"):
                tr = h["test_result"]
                print("   Tested: iteration {}, score {:.4f}, delta {:+.4f}".format(
                    tr.get("iteration", "?"),
                    tr.get("score", 0.0),
                    tr.get("delta", 0.0),
                ))
        print("")


def _build_research_provider(config: LoopConfig, provider_override: Optional[str] = None):
    """Build the appropriate research provider based on config and overrides.

    Args:
        config: The loop configuration.
        provider_override: Optional provider name to force.

    Returns:
        A ResearchProvider instance.
    """
    from researchlite.research.providers.composite import CompositeProvider
    from researchlite.research.providers.ddg import DuckDuckGoProvider
    from researchlite.research.providers.local import LocalFileProvider
    from researchlite.research.providers.tavily import TavilyProvider

    provider_name = provider_override or config.research_provider

    if provider_name == "duckduckgo":
        return DuckDuckGoProvider()
    elif provider_name == "local":
        return LocalFileProvider(Path(config.research_local_dir))
    elif provider_name == "tavily":
        return TavilyProvider(api_key=config.research_tavily_api_key or None)
    elif provider_name == "none":
        return CompositeProvider([])
    else:
        # "auto" — try all available providers via composite
        providers = []  # type: list
        providers.append(TavilyProvider(api_key=config.research_tavily_api_key or None))
        providers.append(DuckDuckGoProvider())
        if config.research_local_dir:
            providers.append(LocalFileProvider(Path(config.research_local_dir)))
        return CompositeProvider(providers)


def _format_results_text(report) -> str:
    """Format a ResearchReport as human-readable text.

    Args:
        report: A ResearchReport instance.

    Returns:
        Formatted text string.
    """
    lines = []
    lines.append("Research Results: {}".format(report.query))
    lines.append("Provider: {}".format(report.provider_name))
    lines.append("Sources checked: {}".format(report.total_sources_checked))
    if report.sub_queries:
        lines.append("Sub-queries: {}".format(", ".join(report.sub_queries)))
    lines.append("")

    for i, result in enumerate(report.results, 1):
        lines.append("{}. {} (score: {:.2f})".format(i, result.title, result.relevance_score))
        lines.append("   Source: {}".format(result.source))
        lines.append("   {}".format(result.snippet[:200]))
        lines.append("")

    if not report.results:
        lines.append("No results found.")

    return "\n".join(lines)


def cmd_research(args: argparse.Namespace) -> None:
    """Run a research query using configured providers."""
    working_dir = Path(args.working_dir).resolve()

    if not working_dir.exists():
        print("Error: working directory does not exist: {}".format(working_dir), file=sys.stderr)
        sys.exit(1)

    config = load_config(working_dir)

    provider = _build_research_provider(config, getattr(args, "provider", None))

    if not provider.is_available():
        print(
            "Error: no research providers available. "
            "Install duckduckgo-search or set a Tavily API key.",
            file=sys.stderr,
        )
        sys.exit(1)

    from researchlite.research.engine import ResearchEngine

    max_iters = 1 if args.no_refine else config.research_max_iterations
    engine = ResearchEngine(
        provider=provider,
        max_iterations=max_iters,
        max_queries_per_iteration=config.research_max_queries,
    )

    report = engine.research(args.query, max_results=args.max_results)

    if args.format == "json":
        output = {
            "query": report.query,
            "provider": report.provider_name,
            "results": [
                {
                    "title": r.title,
                    "snippet": r.snippet,
                    "source": r.source,
                    "relevance_score": r.relevance_score,
                    "metadata": r.metadata,
                }
                for r in report.results
            ],
            "sub_queries": report.sub_queries,
            "total_sources_checked": report.total_sources_checked,
            "iterations_used": max_iters,
            "summary": report.summary,
        }
        print(json.dumps(output, indent=2, default=str))
    else:
        print(_format_results_text(report))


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
        version="%(prog)s 0.2.0",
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
    run_parser.add_argument(
        "--hypothesis",
        help="Hypothesis ID to test in this iteration (e.g. HYP-001)",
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

    # --- research ---
    research_parser = subparsers.add_parser(
        "research",
        help="Run a research query",
        description="Search for information using configured research providers.",
    )
    research_parser.add_argument(
        "query",
        help="The research query string",
    )
    research_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory (reads config for provider settings)",
    )
    research_parser.add_argument(
        "--max-results",
        type=int,
        default=10,
        help="Maximum number of results to return. Default: 10",
    )
    research_parser.add_argument(
        "--provider",
        choices=["duckduckgo", "local", "tavily"],
        help="Override config — force a specific provider",
    )
    research_parser.add_argument(
        "--format",
        choices=["json", "text"],
        default="json",
        help="Output format. Default: json",
    )
    research_parser.add_argument(
        "--no-refine",
        action="store_true",
        help="Skip iterative refinement, just do one pass",
    )
    research_parser.set_defaults(func=cmd_research)

    # --- hypothesize ---
    hyp_parser = subparsers.add_parser(
        "hypothesize",
        help="Add a new hypothesis to the backlog",
        description="Register a hypothesis about what to try next.",
    )
    hyp_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    hyp_parser.add_argument(
        "--title",
        required=True,
        help="Short name for the hypothesis (under 80 chars)",
    )
    hyp_parser.add_argument(
        "--description",
        default="",
        help="Description of what to try and why",
    )
    hyp_parser.add_argument(
        "--impact",
        type=float,
        default=0.5,
        help="Estimated impact 0.0-1.0. Default: 0.5",
    )
    hyp_parser.add_argument(
        "--complexity",
        type=int,
        default=3,
        help="Complexity 1-5 (1=trivial, 5=major). Default: 3",
    )
    hyp_parser.add_argument(
        "--novelty",
        type=int,
        default=3,
        help="Novelty 1-5 (1=common, 5=novel). Default: 3",
    )
    hyp_parser.add_argument(
        "--source",
        default="manual",
        help="Where this idea came from. Default: manual",
    )
    hyp_parser.set_defaults(func=cmd_hypothesize)

    # --- suggest ---
    suggest_parser = subparsers.add_parser(
        "suggest",
        help="Get the best hypothesis to try next",
        description="Return the highest-priority pending hypothesis.",
    )
    suggest_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    suggest_parser.add_argument(
        "--format",
        choices=["json", "text"],
        default="json",
        help="Output format. Default: json",
    )
    suggest_parser.set_defaults(func=cmd_suggest)

    # --- backlog ---
    backlog_parser = subparsers.add_parser(
        "backlog",
        help="View the hypothesis backlog",
        description="List hypotheses with optional filtering.",
    )
    backlog_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory",
    )
    backlog_parser.add_argument(
        "--status",
        choices=["pending", "promising", "dead", "all"],
        default="all",
        help="Filter by status. Default: all",
    )
    backlog_parser.add_argument(
        "--format",
        choices=["json", "text"],
        default="json",
        help="Output format. Default: json",
    )
    backlog_parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Max items to show. Default: 20",
    )
    backlog_parser.set_defaults(func=cmd_backlog)

    # --- setup ---
    setup_parser = subparsers.add_parser(
        "setup",
        help="Configure research providers interactively",
        description="Run an interactive setup flow to configure research backends and depth.",
    )
    setup_parser.add_argument(
        "--working-dir",
        required=True,
        help="Path to the loop working directory (created if it doesn't exist)",
    )
    setup_parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Skip interactive prompts, use defaults or provided flags",
    )
    setup_parser.add_argument(
        "--provider",
        choices=["duckduckgo", "local", "tavily", "auto", "none"],
        help="Set provider directly (with --non-interactive)",
    )
    setup_parser.add_argument(
        "--local-dir",
        help="Set local search directory (with --non-interactive)",
    )
    setup_parser.add_argument(
        "--depth",
        choices=["light", "standard", "deep"],
        help="Set research depth directly (with --non-interactive)",
    )
    setup_parser.set_defaults(func=cmd_setup)

    return parser


def main(argv: Optional[List[str]] = None) -> None:
    """Main entry point for the ResearchLite CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    args.func(args)
