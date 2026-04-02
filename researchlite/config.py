"""Config loading and validation for ResearchLite loops."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class LoopConfig:
    """Configuration for a ResearchLite loop run."""

    # Budget limits
    time_budget_minutes: int = 30
    compute_budget: int = 50
    max_iterations: int = 10

    # Keep-or-revert tuning
    improvement_threshold: float = 0.01
    exploration_budget_fraction: float = 0.7
    plateau_window: int = 3

    # Evaluation
    scorer_script: str = "evaluation/scorer.py"
    scorer_timeout_seconds: int = 30

    # State management
    save_backups: bool = True
    git_commits: bool = False

    # Logging
    log_level: str = "info"


def load_config(working_dir: Path) -> LoopConfig:
    """Load config.yaml from the working directory and return a populated LoopConfig.

    If no config file exists, returns a LoopConfig with default values.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        A populated LoopConfig dataclass.
    """
    config_path = working_dir / "config.yaml"
    if not config_path.exists():
        return LoopConfig()

    with open(config_path, "r") as f:
        raw = yaml.safe_load(f) or {}

    budgets = raw.get("budgets", {})
    evaluation = raw.get("evaluation", {})
    keep_revert = raw.get("keep_revert", {})
    state = raw.get("state", {})
    logging_cfg = raw.get("logging", {})

    return LoopConfig(
        time_budget_minutes=budgets.get("time_minutes", 30),
        compute_budget=budgets.get("compute_calls", 50),
        max_iterations=budgets.get("iterations", 10),
        improvement_threshold=keep_revert.get("improvement_threshold", 0.01),
        exploration_budget_fraction=keep_revert.get("exploration_budget_fraction", 0.7),
        plateau_window=keep_revert.get("plateau_window", 3),
        scorer_script=evaluation.get("scorer_script", "evaluation/scorer.py"),
        scorer_timeout_seconds=evaluation.get("timeout_seconds", 30),
        save_backups=state.get("save_backups", True),
        git_commits=state.get("git_commits", False),
        log_level=logging_cfg.get("level", "info"),
    )
