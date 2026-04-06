"""Tests for researchlite.hypotheses — hypothesis backlog management."""

import json
from pathlib import Path

import pytest

from researchlite.hypotheses import (
    get_hypothesis_summary,
    get_next_hypothesis,
    mark_tested,
    read_hypotheses,
    update_hypothesis_status,
    write_hypothesis,
)


def _setup_hyp_dir(tmp_path):
    """Create a loop directory with an empty hypotheses.json."""
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    hyp_data = {
        "hypotheses": [],
        "metadata": {
            "total_generated": 0,
            "total_tested": 0,
            "total_promising": 0,
            "total_dead": 0,
            "last_updated": "",
        },
    }
    (loop_dir / "hypotheses.json").write_text(json.dumps(hyp_data))
    return loop_dir


class TestWriteHypothesis:
    def test_creates_hypothesis_with_id(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        hyp_id = write_hypothesis(loop_dir, {
            "title": "Use sliding window attention",
            "description": "Should reduce compute",
            "estimated_impact": 0.3,
            "complexity": 2,
            "novelty": 4,
        })

        assert hyp_id == "HYP-001"

        data = read_hypotheses(loop_dir)
        assert len(data["hypotheses"]) == 1
        assert data["hypotheses"][0]["id"] == "HYP-001"
        assert data["hypotheses"][0]["title"] == "Use sliding window attention"
        assert data["hypotheses"][0]["status"] == "pending"

    def test_auto_increments_ids(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        id1 = write_hypothesis(loop_dir, {"title": "First"})
        id2 = write_hypothesis(loop_dir, {"title": "Second"})
        id3 = write_hypothesis(loop_dir, {"title": "Third"})

        assert id1 == "HYP-001"
        assert id2 == "HYP-002"
        assert id3 == "HYP-003"

    def test_priority_score_calculation(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {
            "title": "Test priority",
            "estimated_impact": 0.4,
            "complexity": 2,
            "novelty": 5,
        })

        data = read_hypotheses(loop_dir)
        hyp = data["hypotheses"][0]
        # (0.4 * 5) / 2 = 1.0
        assert hyp["priority_score"] == pytest.approx(1.0)

    def test_default_values(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "Minimal"})

        data = read_hypotheses(loop_dir)
        hyp = data["hypotheses"][0]
        assert hyp["estimated_impact"] == 0.5
        assert hyp["complexity"] == 3
        assert hyp["novelty"] == 3
        assert hyp["source"] == "manual"

    def test_duplicate_detection(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "Unique idea"})

        with pytest.raises(ValueError, match="already exists"):
            write_hypothesis(loop_dir, {"title": "Unique idea"})

    def test_duplicate_case_insensitive(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "Test Hypothesis"})

        with pytest.raises(ValueError, match="already exists"):
            write_hypothesis(loop_dir, {"title": "test hypothesis"})

    def test_metadata_updated(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "First"})
        write_hypothesis(loop_dir, {"title": "Second"})

        data = read_hypotheses(loop_dir)
        assert data["metadata"]["total_generated"] == 2


class TestReadHypotheses:
    def test_returns_empty_when_missing(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"] == []
        assert data["metadata"]["total_generated"] == 0

    def test_returns_empty_on_malformed_json(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()
        (loop_dir / "hypotheses.json").write_text("not valid json {{{")

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"] == []


class TestUpdateHypothesisStatus:
    def test_status_transition(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        update_hypothesis_status(loop_dir, "HYP-001", "in_progress")

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"][0]["status"] == "in_progress"

    def test_add_test_result(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        update_hypothesis_status(
            loop_dir, "HYP-001", "tested_promising",
            test_result={"iteration": 1, "score": 0.8, "delta": 0.3, "reasoning": "Good"},
        )

        data = read_hypotheses(loop_dir)
        hyp = data["hypotheses"][0]
        assert hyp["status"] == "tested_promising"
        assert hyp["test_result"]["score"] == 0.8
        assert hyp["tested_at"] is not None

    def test_invalid_id_raises(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        with pytest.raises(KeyError):
            update_hypothesis_status(loop_dir, "HYP-999", "pending")

    def test_invalid_status_raises(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        with pytest.raises(ValueError, match="Invalid status"):
            update_hypothesis_status(loop_dir, "HYP-001", "invalid_status")

    def test_notes_appended(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test", "notes": "Initial note"})

        update_hypothesis_status(loop_dir, "HYP-001", "in_progress", notes="Extra info")

        data = read_hypotheses(loop_dir)
        assert "Initial note" in data["hypotheses"][0]["notes"]
        assert "Extra info" in data["hypotheses"][0]["notes"]


class TestGetNextHypothesis:
    def test_returns_highest_priority(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {
            "title": "Low priority",
            "estimated_impact": 0.1, "complexity": 5, "novelty": 1,
        })
        write_hypothesis(loop_dir, {
            "title": "High priority",
            "estimated_impact": 0.8, "complexity": 1, "novelty": 5,
        })
        write_hypothesis(loop_dir, {
            "title": "Medium priority",
            "estimated_impact": 0.5, "complexity": 3, "novelty": 3,
        })

        next_hyp = get_next_hypothesis(loop_dir)
        assert next_hyp is not None
        assert next_hyp["title"] == "High priority"

    def test_returns_none_when_no_pending(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Done one"})

        update_hypothesis_status(loop_dir, "HYP-001", "tested_dead")

        assert get_next_hypothesis(loop_dir) is None

    def test_returns_none_when_empty(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        assert get_next_hypothesis(loop_dir) is None

    def test_skips_non_pending(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {
            "title": "In progress",
            "estimated_impact": 0.9, "complexity": 1, "novelty": 5,
        })
        write_hypothesis(loop_dir, {
            "title": "Pending one",
            "estimated_impact": 0.3, "complexity": 3, "novelty": 2,
        })

        update_hypothesis_status(loop_dir, "HYP-001", "in_progress")

        next_hyp = get_next_hypothesis(loop_dir)
        assert next_hyp is not None
        assert next_hyp["title"] == "Pending one"


class TestMarkTested:
    def test_mark_promising(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        mark_tested(loop_dir, "HYP-001", iteration=1, score=0.8, previous_best=0.5, reasoning="Better")

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"][0]["status"] == "tested_promising"
        assert data["hypotheses"][0]["test_result"]["delta"] == pytest.approx(0.3)

    def test_mark_neutral(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        mark_tested(loop_dir, "HYP-001", iteration=1, score=0.505, previous_best=0.5, reasoning="Same")

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"][0]["status"] == "tested_neutral"

    def test_mark_dead(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)
        write_hypothesis(loop_dir, {"title": "Test"})

        mark_tested(loop_dir, "HYP-001", iteration=1, score=0.3, previous_best=0.5, reasoning="Worse")

        data = read_hypotheses(loop_dir)
        assert data["hypotheses"][0]["status"] == "tested_dead"


class TestGetHypothesisSummary:
    def test_summary_counts(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "Pending 1"})
        write_hypothesis(loop_dir, {"title": "Pending 2"})
        write_hypothesis(loop_dir, {"title": "Tested one"})

        update_hypothesis_status(loop_dir, "HYP-003", "tested_promising")

        summary = get_hypothesis_summary(loop_dir)
        assert summary["counts"]["pending"] == 2
        assert summary["counts"]["tested_promising"] == 1
        assert summary["total"] == 3

    def test_top_pending(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        for i in range(5):
            write_hypothesis(loop_dir, {
                "title": "Hyp {}".format(i),
                "estimated_impact": 0.1 * (i + 1),
                "complexity": 1,
                "novelty": 3,
            })

        summary = get_hypothesis_summary(loop_dir)
        assert len(summary["top_pending"]) == 3
        # Highest priority should be first
        assert summary["top_pending"][0]["priority"] >= summary["top_pending"][1]["priority"]

    def test_last_tested(self, tmp_path):
        loop_dir = _setup_hyp_dir(tmp_path)

        write_hypothesis(loop_dir, {"title": "First"})
        write_hypothesis(loop_dir, {"title": "Second"})

        mark_tested(loop_dir, "HYP-001", 1, 0.5, 0.0, "Baseline")

        summary = get_hypothesis_summary(loop_dir)
        assert summary["last_tested"] is not None
        assert summary["last_tested"]["id"] == "HYP-001"
