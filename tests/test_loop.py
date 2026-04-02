"""Tests for researchlite.loop — loop orchestration logic."""

import json
from pathlib import Path

import pytest

from researchlite.config import LoopConfig
from researchlite.contracts import initialize_files, read_results
from researchlite.loop import generate_report, get_loop_status, revert_to_best, run_iteration

# Scorer that reads its score from a data file, avoiding bytecode cache issues
# when the score needs to change between iterations.
_SCORER_CODE = """\
import os

def evaluate(working_dir, goal_file):
    score_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "score_value.txt")
    with open(score_file) as f:
        score = float(f.read().strip())
    return {"test_metric": score}
"""


def _set_score(loop_dir, score):
    """Set the score that the test scorer will return."""
    score_file = loop_dir / "evaluation" / "score_value.txt"
    score_file.write_text(str(score))


def _setup_loop(tmp_path, scorer_score=0.5):
    """Initialize a loop directory with a configurable-score scorer."""
    loop_dir = tmp_path / "loop"
    initialize_files(loop_dir, "Test optimization goal", {})
    # Overwrite the default scorer with our data-driven one
    (loop_dir / "evaluation" / "scorer.py").write_text(_SCORER_CODE)
    _set_score(loop_dir, scorer_score)
    return loop_dir


class TestRunIteration:
    def test_first_iteration_keep(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.6)
        config = LoopConfig(max_iterations=10)

        result = run_iteration(loop_dir, 1, config)

        assert result["iteration"] == 1
        assert result["decision"] == "keep"
        assert result["current_score"] == pytest.approx(0.6)
        assert "KEEP" in result["reasoning"]

        results = read_results(loop_dir)
        assert results["summary"]["total_iterations"] == 1
        assert results["summary"]["best_score"] == pytest.approx(0.6)

    def test_improvement_keeps(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)

        # Raise the score
        _set_score(loop_dir, 0.8)
        result = run_iteration(loop_dir, 2, config)

        assert result["decision"] == "keep"
        assert result["current_score"] == pytest.approx(0.8)

        results = read_results(loop_dir)
        assert results["summary"]["best_score"] == pytest.approx(0.8)
        assert results["summary"]["best_iteration"] == 2

    def test_regression_reverts(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.8)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)

        # Lower the score
        _set_score(loop_dir, 0.3)
        result = run_iteration(loop_dir, 2, config)

        assert result["decision"] == "revert"
        assert "REVERT" in result["reasoning"]

    def test_dry_run_no_persist(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.7)
        config = LoopConfig(max_iterations=10)

        result = run_iteration(loop_dir, 1, config, dry_run=True)

        assert result["decision"] == "keep"
        results = read_results(loop_dir)
        assert results["summary"]["total_iterations"] == 0

    def test_no_scorer_returns_error(self, tmp_path):
        loop_dir = tmp_path / "loop"
        initialize_files(loop_dir, "Test goal", {})
        # Delete the scorer
        scorer = loop_dir / "evaluation" / "scorer.py"
        if scorer.exists():
            scorer.unlink()

        config = LoopConfig(max_iterations=10)
        result = run_iteration(loop_dir, 1, config)

        # Should still return a result, not crash
        assert result["iteration"] == 1
        assert "error" in result.get("metrics", {}) or result.get("decision") in ("keep", "error")

    def test_auto_increment(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        r1 = run_iteration(loop_dir, None, config)
        assert r1["iteration"] == 1

        r2 = run_iteration(loop_dir, None, config)
        assert r2["iteration"] == 2

        r3 = run_iteration(loop_dir, None, config)
        assert r3["iteration"] == 3


class TestGetLoopStatus:
    def test_status_after_iterations(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)
        _set_score(loop_dir, 0.7)
        run_iteration(loop_dir, 2, config)

        status = get_loop_status(loop_dir)

        assert status["current_iteration"] == 2
        assert status["best_score"] == pytest.approx(0.7)
        assert status["best_iteration"] == 2
        assert status["latest_score"] == pytest.approx(0.7)
        assert status["latest_decision"] == "keep"
        assert len(status["score_history"]) == 2
        assert "goal_title" in status

    def test_status_empty_loop(self, tmp_path):
        loop_dir = _setup_loop(tmp_path)

        status = get_loop_status(loop_dir)

        assert status["current_iteration"] == 0
        assert status["best_score"] is None
        assert status["recommendation"] == "Ready to begin"


class TestGenerateReport:
    def test_markdown_report(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.4)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)
        _set_score(loop_dir, 0.6)
        run_iteration(loop_dir, 2, config)
        _set_score(loop_dir, 0.8)
        run_iteration(loop_dir, 3, config)

        report = generate_report(loop_dir, format="markdown")

        assert "# ResearchLite Report:" in report
        assert "Iteration Summary" in report
        assert "Score Trajectory" in report
        assert "0.4000" in report
        assert "0.8000" in report

    def test_json_report(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)
        run_iteration(loop_dir, 1, config)

        report = generate_report(loop_dir, format="json")
        data = json.loads(report)

        assert "iterations" in data
        assert "summary" in data
        assert len(data["iterations"]) == 1

    def test_text_report(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)
        run_iteration(loop_dir, 1, config)

        report = generate_report(loop_dir, format="text")

        assert "ResearchLite Report:" in report
        assert "Iteration History:" in report


class TestRevertToBest:
    def test_revert_to_best(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)
        _set_score(loop_dir, 0.8)
        run_iteration(loop_dir, 2, config)
        _set_score(loop_dir, 0.3)
        run_iteration(loop_dir, 3, config)

        result = revert_to_best(loop_dir)

        assert result["reverted"] is True
        assert result["reverted_to_iteration"] == 2
        assert result["restored_score"] == pytest.approx(0.8)
        assert "Reverted to iteration 2" in result["message"]

    def test_revert_no_iterations(self, tmp_path):
        loop_dir = _setup_loop(tmp_path)

        result = revert_to_best(loop_dir)

        assert "error" in result
        assert "no successful iterations" in result["error"].lower()
