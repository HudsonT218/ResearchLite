"""Tests for researchlite.cli — command-line interface integration tests."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Scorer that reads its score from a data file, avoiding bytecode cache issues
_SCORER_CODE = """\
import os

def evaluate(working_dir, goal_file):
    score_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "score_value.txt")
    with open(score_file) as f:
        score = float(f.read().strip())
    return {"test_metric": score}
"""


def _run_cli(*args):
    """Run researchlite CLI as a subprocess and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "researchlite"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
    )


def _set_score(loop_dir, score):
    """Set the score that the test scorer will return."""
    eval_dir = loop_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "score_value.txt").write_text(str(score))
    scorer = eval_dir / "scorer.py"
    if not scorer.exists() or _SCORER_CODE not in scorer.read_text():
        scorer.write_text(_SCORER_CODE)


def _init_loop(tmp_path, scorer_score=0.5):
    """Initialize a loop via CLI and install a data-driven scorer."""
    loop_dir = tmp_path / "loop"
    result = _run_cli("init", "--working-dir", str(loop_dir), "--goal", "Test goal")
    assert result.returncode == 0
    _set_score(loop_dir, scorer_score)
    return loop_dir


class TestCliHelp:
    def test_help(self):
        result = _run_cli("--help")
        assert result.returncode == 0
        assert "ResearchLite" in result.stdout

    def test_version(self):
        result = _run_cli("--version")
        assert result.returncode == 0
        assert "0.1.0" in result.stdout


class TestCliInit:
    def test_init_creates_files(self, tmp_path):
        loop_dir = tmp_path / "loop"
        result = _run_cli("init", "--working-dir", str(loop_dir), "--goal", "Test goal")

        assert result.returncode == 0
        assert "Initialized" in result.stdout
        assert (loop_dir / "goal.md").exists()
        assert (loop_dir / "progress.md").exists()
        assert (loop_dir / "results.json").exists()
        assert (loop_dir / "config.yaml").exists()
        assert (loop_dir / "evaluation" / "scorer.py").exists()

    def test_init_no_goal_errors(self, tmp_path):
        loop_dir = tmp_path / "loop"
        result = _run_cli("init", "--working-dir", str(loop_dir))

        assert result.returncode != 0
        assert "Error" in result.stderr

    def test_init_with_goal_file(self, tmp_path):
        goal_file = tmp_path / "my_goal.md"
        goal_file.write_text("# Goal: Custom Goal\n\n**Objective:** Be great.\n")
        loop_dir = tmp_path / "loop"

        result = _run_cli(
            "init", "--working-dir", str(loop_dir),
            "--goal-file", str(goal_file),
        )

        assert result.returncode == 0
        assert "Custom Goal" in (loop_dir / "goal.md").read_text()


class TestCliRun:
    def test_run_outputs_json(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.6)

        result = _run_cli("run", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["iteration"] == 1
        assert data["decision"] == "keep"
        assert "metrics" in data

    def test_run_missing_dir_errors(self, tmp_path):
        result = _run_cli("run", "--working-dir", str(tmp_path / "nonexistent"))
        assert result.returncode != 0

    def test_run_dry_run(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.5)

        result = _run_cli("run", "--working-dir", str(loop_dir), "--dry-run")
        assert result.returncode == 0

        data = json.loads(result.stdout)
        assert data["decision"] == "keep"

        # Verify state was NOT persisted
        results = json.loads((loop_dir / "results.json").read_text())
        assert results["summary"]["total_iterations"] == 0


class TestCliStatus:
    def test_status_text(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.7)
        _run_cli("run", "--working-dir", str(loop_dir))

        result = _run_cli("status", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        assert "ResearchLite Loop Status" in result.stdout
        assert "Iterations:" in result.stdout
        assert "Best Score:" in result.stdout

    def test_status_json(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.7)
        _run_cli("run", "--working-dir", str(loop_dir))

        result = _run_cli("status", "--working-dir", str(loop_dir), "--format", "json")

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "current_iteration" in data
        assert "best_score" in data
        assert "recommendation" in data


class TestCliReport:
    def test_report_markdown(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.5)
        _run_cli("run", "--working-dir", str(loop_dir))

        result = _run_cli("report", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        assert "# ResearchLite Report:" in result.stdout
        assert "Iteration Summary" in result.stdout

    def test_report_to_file(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.5)
        _run_cli("run", "--working-dir", str(loop_dir))
        output_file = tmp_path / "report.md"

        result = _run_cli(
            "report", "--working-dir", str(loop_dir),
            "--output", str(output_file),
        )

        assert result.returncode == 0
        assert output_file.exists()
        assert "# ResearchLite Report:" in output_file.read_text()

    def test_report_json(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.5)
        _run_cli("run", "--working-dir", str(loop_dir))

        result = _run_cli("report", "--working-dir", str(loop_dir), "--format", "json")

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "iterations" in data


class TestCliRevert:
    def test_revert_after_iterations(self, tmp_path):
        loop_dir = _init_loop(tmp_path, 0.5)
        _run_cli("run", "--working-dir", str(loop_dir))

        _set_score(loop_dir, 0.8)
        _run_cli("run", "--working-dir", str(loop_dir))

        result = _run_cli("revert", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        assert "Reverted to iteration" in result.stdout

    def test_revert_empty_loop_errors(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        result = _run_cli("revert", "--working-dir", str(loop_dir))

        assert result.returncode != 0
        assert "Error" in result.stderr
