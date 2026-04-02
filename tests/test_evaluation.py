"""Tests for researchlite.evaluation — scorer loading and execution."""

from pathlib import Path

import pytest

from researchlite.evaluation import compute_overall_score, load_scorer, run_evaluation


class TestLoadScorer:
    def test_loads_valid_scorer(self, tmp_path):
        scorer = tmp_path / "scorer.py"
        scorer.write_text(
            "def evaluate(working_dir, goal_file):\n"
            "    return {'score': 0.5}\n"
        )
        fn = load_scorer(scorer)
        result = fn(str(tmp_path), str(tmp_path / "goal.md"))
        assert result == {"score": 0.5}

    def test_raises_on_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_scorer(tmp_path / "nonexistent.py")

    def test_raises_on_missing_evaluate(self, tmp_path):
        scorer = tmp_path / "bad_scorer.py"
        scorer.write_text("def something_else(): pass\n")
        with pytest.raises(AttributeError):
            load_scorer(scorer)


class TestRunEvaluation:
    def test_run_evaluation_success(self, tmp_path):
        scorer = tmp_path / "scorer.py"
        scorer.write_text(
            "def evaluate(working_dir, goal_file):\n"
            "    return {'accuracy': 0.9, 'speed': 0.7}\n"
        )
        goal = tmp_path / "goal.md"
        goal.write_text("# Goal: Test\n")

        result = run_evaluation(tmp_path, goal, scorer, timeout=10)
        assert result["accuracy"] == 0.9
        assert result["speed"] == 0.7
        assert "_evaluation_time_seconds" in result

    def test_run_evaluation_timeout(self, tmp_path):
        scorer = tmp_path / "slow_scorer.py"
        scorer.write_text(
            "import time\n"
            "def evaluate(working_dir, goal_file):\n"
            "    time.sleep(5)\n"
            "    return {'score': 1.0}\n"
        )
        goal = tmp_path / "goal.md"
        goal.write_text("# Goal: Test\n")

        result = run_evaluation(tmp_path, goal, scorer, timeout=1)
        assert result["error_type"] == "TimeoutError"
        assert "_evaluation_time_seconds" in result

    def test_run_evaluation_exception(self, tmp_path):
        scorer = tmp_path / "broken_scorer.py"
        scorer.write_text(
            "def evaluate(working_dir, goal_file):\n"
            "    raise ValueError('bad data')\n"
        )
        goal = tmp_path / "goal.md"
        goal.write_text("# Goal: Test\n")

        result = run_evaluation(tmp_path, goal, scorer, timeout=10)
        assert result["error_type"] == "ValueError"
        assert "bad data" in result["error"]
        assert "_evaluation_time_seconds" in result

    def test_run_evaluation_invalid_return(self, tmp_path):
        scorer = tmp_path / "bad_return.py"
        scorer.write_text(
            "def evaluate(working_dir, goal_file):\n"
            "    return 42\n"
        )
        goal = tmp_path / "goal.md"
        goal.write_text("# Goal: Test\n")

        result = run_evaluation(tmp_path, goal, scorer, timeout=10)
        assert result["error_type"] == "InvalidResult"

    def test_run_evaluation_missing_scorer(self, tmp_path):
        goal = tmp_path / "goal.md"
        goal.write_text("# Goal: Test\n")

        result = run_evaluation(tmp_path, goal, tmp_path / "nope.py", timeout=10)
        assert result["error_type"] == "FileNotFoundError"


class TestComputeOverallScore:
    def test_equal_weighting(self):
        score = compute_overall_score({"a": 0.8, "b": 0.6, "c": 0.7})
        assert abs(score - 0.7) < 0.001

    def test_custom_weights(self):
        score = compute_overall_score(
            {"speed": 0.8, "accuracy": 0.6},
            weights={"speed": 0.3, "accuracy": 0.7},
        )
        expected = 0.8 * 0.3 + 0.6 * 0.7  # 0.24 + 0.42 = 0.66
        assert abs(score - expected) < 0.001

    def test_empty_metrics(self):
        assert compute_overall_score({}) == 0.0

    def test_excludes_underscore_keys(self):
        score = compute_overall_score({"score": 0.8, "_evaluation_time_seconds": 1.5})
        assert abs(score - 0.8) < 0.001
