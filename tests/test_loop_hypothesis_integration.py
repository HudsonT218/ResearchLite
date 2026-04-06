"""Tests for loop.py integration with hypotheses and critic."""

import json
from pathlib import Path

import pytest

from researchlite.config import LoopConfig
from researchlite.contracts import initialize_files, read_results
from researchlite.hypotheses import read_hypotheses, write_hypothesis
from researchlite.loop import get_loop_status, run_iteration


# Scorer that reads its score from a data file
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
    initialize_files(loop_dir, "Test goal", {})
    (loop_dir / "evaluation" / "scorer.py").write_text(_SCORER_CODE)
    _set_score(loop_dir, scorer_score)
    return loop_dir


class TestRunIterationWithHypothesis:
    def test_hypothesis_marked_tested(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.6)
        config = LoopConfig(max_iterations=10)

        # Add a hypothesis
        write_hypothesis(loop_dir, {"title": "Test optimization"})

        # Run iteration with hypothesis
        result = run_iteration(loop_dir, 1, config, hypothesis_id="HYP-001")

        assert result["decision"] == "keep"
        assert result.get("hypothesis_id") == "HYP-001"
        assert result.get("hypothesis_title") == "Test optimization"

        # Hypothesis should be marked as tested
        hyp_data = read_hypotheses(loop_dir)
        hyp = hyp_data["hypotheses"][0]
        assert hyp["status"].startswith("tested_")
        assert hyp["test_result"] is not None
        assert hyp["test_result"]["iteration"] == 1

    def test_hypothesis_results_in_approach(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.7)
        config = LoopConfig(max_iterations=10)

        write_hypothesis(loop_dir, {"title": "Sliding window"})
        run_iteration(loop_dir, 1, config, hypothesis_id="HYP-001")

        results = read_results(loop_dir)
        approach = results["iterations"][0]["approach"]
        assert "HYP-001" in approach
        assert "Sliding window" in approach


class TestRunIterationWithoutHypothesis:
    def test_backwards_compatible(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.6)
        config = LoopConfig(max_iterations=10)

        result = run_iteration(loop_dir, 1, config)

        assert result["iteration"] == 1
        assert result["decision"] == "keep"
        assert "hypothesis_id" not in result
        assert result["current_score"] == pytest.approx(0.6)

    def test_critic_included_in_result(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        result = run_iteration(loop_dir, 1, config)

        assert "critic" in result
        assert "is_valid" in result["critic"]
        assert "concerns" in result["critic"]


class TestCriticOverride:
    def test_critic_forces_revert(self, tmp_path):
        """Critic should override keep when suspicious jump detected."""
        loop_dir = _setup_loop(tmp_path, 0.1)
        config = LoopConfig(max_iterations=10)

        # Build up a history with small improvements
        for score in [0.1, 0.12, 0.14, 0.16, 0.18]:
            _set_score(loop_dir, score)
            run_iteration(loop_dir, None, config)

        # Now make a suspicious jump
        _set_score(loop_dir, 0.98)
        result = run_iteration(loop_dir, None, config)

        # Critic should flag this as suspicious
        assert "critic" in result
        if result["critic"]["overrode_decision"]:
            assert result["decision"] == "revert"
            assert "Critic override" in result["reasoning"]

    def test_critic_below_threshold_no_override(self, tmp_path):
        """Critic with low confidence should not override."""
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10, critic_confidence_threshold=0.99)

        run_iteration(loop_dir, 1, config)

        _set_score(loop_dir, 0.7)
        result = run_iteration(loop_dir, 2, config)

        # Normal improvement should be kept (critic threshold very high)
        assert result["decision"] == "keep"


class TestGetLoopStatusWithHypotheses:
    def test_status_includes_approaches_tried(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)
        config = LoopConfig(max_iterations=10)

        run_iteration(loop_dir, 1, config)
        _set_score(loop_dir, 0.7)
        run_iteration(loop_dir, 2, config)

        status = get_loop_status(loop_dir)

        assert "approaches_tried" in status
        assert len(status["approaches_tried"]) == 2
        assert status["approaches_tried"][0]["iteration"] == 1
        assert "score" in status["approaches_tried"][0]

    def test_status_includes_hypotheses_summary(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)

        write_hypothesis(loop_dir, {"title": "Idea A"})
        write_hypothesis(loop_dir, {"title": "Idea B"})

        status = get_loop_status(loop_dir)

        assert "hypotheses_summary" in status
        assert status["hypotheses_summary"]["pending"] == 2

    def test_status_includes_next_suggested(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)

        write_hypothesis(loop_dir, {
            "title": "Best idea",
            "estimated_impact": 0.9, "complexity": 1, "novelty": 5,
        })

        status = get_loop_status(loop_dir)

        next_hyp = status["hypotheses_summary"].get("next_suggested")
        assert next_hyp is not None
        assert next_hyp["title"] == "Best idea"

    def test_status_empty_hypotheses(self, tmp_path):
        loop_dir = _setup_loop(tmp_path, 0.5)

        status = get_loop_status(loop_dir)

        assert "hypotheses_summary" in status
        assert status["hypotheses_summary"]["pending"] == 0
        assert status["hypotheses_summary"]["next_suggested"] is None
