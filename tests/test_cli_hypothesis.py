"""Tests for CLI hypothesis commands: hypothesize, suggest, backlog."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Scorer that reads its score from a data file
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


def _init_loop(tmp_path):
    """Initialize a minimal loop directory."""
    loop_dir = tmp_path / "loop"
    result = _run_cli("init", "--working-dir", str(loop_dir), "--goal", "Test goal")
    assert result.returncode == 0
    # Install data-driven scorer
    eval_dir = loop_dir / "evaluation"
    (eval_dir / "scorer.py").write_text(_SCORER_CODE)
    (eval_dir / "score_value.txt").write_text("0.5")
    return loop_dir


class TestHypothesizeCommand:
    def test_creates_hypothesis(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        result = _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Sliding window attention",
            "--impact", "0.3",
            "--complexity", "2",
            "--novelty", "4",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["id"] == "HYP-001"
        assert data["status"] == "pending"
        assert "added to backlog" in data["message"]

    def test_creates_with_all_options(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        result = _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Linear attention",
            "--description", "Replace softmax with linear kernel",
            "--impact", "0.5",
            "--complexity", "4",
            "--novelty", "3",
            "--source", "research:attention-paper",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["id"] == "HYP-001"

    def test_duplicate_title_errors(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Same title",
        )
        result = _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Same title",
        )

        assert result.returncode != 0
        assert "already exists" in result.stderr


class TestSuggestCommand:
    def test_suggest_returns_highest_priority(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Low priority",
            "--impact", "0.1", "--complexity", "5", "--novelty", "1",
        )
        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "High priority",
            "--impact", "0.8", "--complexity", "1", "--novelty", "5",
        )

        result = _run_cli("suggest", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["hypothesis"]["title"] == "High priority"
        assert "Suggested" in data["message"]

    def test_suggest_empty_backlog(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        result = _run_cli("suggest", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["hypothesis"] is None
        assert "No pending" in data["message"]

    def test_suggest_text_format(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Test idea",
        )

        result = _run_cli(
            "suggest", "--working-dir", str(loop_dir),
            "--format", "text",
        )

        assert result.returncode == 0
        assert "Test idea" in result.stdout


class TestBacklogCommand:
    def test_backlog_json(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Idea A",
        )
        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Idea B",
        )

        result = _run_cli("backlog", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["total"] == 2
        assert len(data["hypotheses"]) == 2

    def test_backlog_text(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Test idea",
        )

        result = _run_cli(
            "backlog", "--working-dir", str(loop_dir),
            "--format", "text",
        )

        assert result.returncode == 0
        assert "Hypothesis Backlog" in result.stdout
        assert "Test idea" in result.stdout

    def test_backlog_status_filter(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Pending one",
        )

        result = _run_cli(
            "backlog", "--working-dir", str(loop_dir),
            "--status", "dead",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert len(data["hypotheses"]) == 0
        assert data["filter"] == "dead"

    def test_backlog_limit(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        for i in range(10):
            _run_cli(
                "hypothesize", "--working-dir", str(loop_dir),
                "--title", "Idea {}".format(i),
            )

        result = _run_cli(
            "backlog", "--working-dir", str(loop_dir),
            "--limit", "3",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["showing"] == 3


class TestRunWithHypothesisFlag:
    def test_run_with_hypothesis(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        _run_cli(
            "hypothesize", "--working-dir", str(loop_dir),
            "--title", "Test hypothesis",
        )

        result = _run_cli(
            "run", "--working-dir", str(loop_dir),
            "--hypothesis", "HYP-001",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data.get("hypothesis_id") == "HYP-001"

    def test_run_without_hypothesis(self, tmp_path):
        loop_dir = _init_loop(tmp_path)

        result = _run_cli("run", "--working-dir", str(loop_dir))

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "hypothesis_id" not in data
