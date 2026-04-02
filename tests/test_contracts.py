"""Tests for researchlite.contracts — file I/O for loop state files."""

import json
from pathlib import Path

import pytest

from researchlite.contracts import (
    initialize_files,
    read_goal,
    read_progress,
    read_results,
    write_progress_entry,
    write_results_entry,
)

SAMPLE_GOAL = """\
# Goal: Optimize Data Pipeline

**Objective:** Reduce processing time by 40%.

**Success Criteria:**
- Pipeline completes in under 60 seconds
- All test records produce identical output
- Memory stays under 512 MB

**Context & Background:**
The current pipeline is too slow for production use. We need to optimize
the enrichment stage which does row-by-row lookups.

**Constraints:**
- Time limit: 30 minutes
- Compute budget: 50 iterations

**Initial Hypothesis:**
Vectorizing lookups with pandas merge should help.

---

**Status:** In Progress
**Created:** 2026-04-01
**Last Updated:** 2026-04-02
"""

SAMPLE_PROGRESS = """\
# Progress Log

## Summary
2 iterations completed. Best approach so far: vectorized merge.

---

## Iteration 1: 2026-04-01 — Vectorize lookups
**What We Tried:** Replaced iterrows with pandas merge
**Result:** Keep
**Metrics:** 100s → 72s
**Insights:** Reference table has duplicate keys
**Next Steps:** Try chunked reading

---

## Iteration 2: 2026-04-01 — Chunked reading
**What We Tried:** Added chunked CSV reading
**Result:** Keep
**Metrics:** 72s → 65s
**Insights:** Peak memory reduced too
**Next Steps:** Consider caching

---

## Key Constraints Discovered
- Reference table has duplicate keys needing dedup
- Parquet write is already fast

## Techniques Tried
| Technique | Status | Impact |
|-----------|--------|--------|
| Vectorized merge | Kept | 35% speed improvement |
| Chunked reading | Kept | 10% speed improvement |

---

**Last Iteration:** 2
**Total Time Spent:** 12 minutes
**Compute Used:** 22
**Status:** In progress
"""


class TestReadGoal:
    def test_read_goal_valid(self, tmp_path):
        (tmp_path / "goal.md").write_text(SAMPLE_GOAL)
        goal = read_goal(tmp_path)
        assert goal["title"] == "Optimize Data Pipeline"
        assert goal["objective"] == "Reduce processing time by 40%."
        assert len(goal["success_criteria"]) == 3
        assert "Pipeline completes in under 60 seconds" in goal["success_criteria"]
        assert len(goal["constraints"]) == 2
        assert goal["hypothesis"] == "Vectorizing lookups with pandas merge should help."
        assert goal["status"] == "In Progress"
        assert goal["created"] == "2026-04-01"
        assert goal["last_updated"] == "2026-04-02"
        assert "# Goal:" in goal["raw"]

    def test_read_goal_missing_file(self, tmp_path):
        goal = read_goal(tmp_path)
        assert goal["status"] == "not_found"
        assert goal["title"] == ""
        assert goal["success_criteria"] == []
        assert goal["raw"] == ""

    def test_read_goal_partial(self, tmp_path):
        (tmp_path / "goal.md").write_text("# Goal: Partial\n\n**Objective:** Do something\n")
        goal = read_goal(tmp_path)
        assert goal["title"] == "Partial"
        assert goal["objective"] == "Do something"
        assert goal["success_criteria"] == []
        assert goal["constraints"] == []
        assert goal["context"] == ""


class TestReadProgress:
    def test_read_progress_valid(self, tmp_path):
        (tmp_path / "progress.md").write_text(SAMPLE_PROGRESS)
        prog = read_progress(tmp_path)
        assert "2 iterations completed" in prog["summary"]
        assert len(prog["iterations"]) == 2
        assert prog["iterations"][0]["number"] == 1
        assert prog["iterations"][0]["what_we_tried"] == "Replaced iterrows with pandas merge"
        assert prog["iterations"][0]["result"] == "Keep"
        assert prog["iterations"][1]["number"] == 2
        assert prog["last_iteration"] == 2
        assert prog["total_time_spent"] == "12 minutes"
        assert prog["compute_used"] == "22"
        assert len(prog["constraints_discovered"]) == 2
        assert len(prog["techniques_tried"]) == 2
        assert prog["techniques_tried"][0]["technique"] == "Vectorized merge"

    def test_read_progress_empty(self, tmp_path):
        prog = read_progress(tmp_path)
        assert prog["summary"] == ""
        assert prog["iterations"] == []
        assert prog["last_iteration"] == 0


class TestReadResults:
    def test_read_results_valid(self, tmp_path):
        data = {
            "goal_id": "test",
            "iterations": [{"iteration": 1, "overall_score": 0.5}],
            "summary": {"best_iteration": 1, "best_score": 0.5, "total_iterations": 1},
        }
        (tmp_path / "results.json").write_text(json.dumps(data))
        results = read_results(tmp_path)
        assert results["goal_id"] == "test"
        assert len(results["iterations"]) == 1
        assert results["summary"]["best_score"] == 0.5

    def test_read_results_malformed(self, tmp_path):
        (tmp_path / "results.json").write_text("this is not valid json {{{")
        results = read_results(tmp_path)
        assert results["goal_id"] == ""
        assert results["iterations"] == []
        assert results["summary"]["total_iterations"] == 0

    def test_read_results_missing(self, tmp_path):
        results = read_results(tmp_path)
        assert results["iterations"] == []
        assert results["summary"]["best_iteration"] is None


class TestWriteProgressEntry:
    def test_write_progress_entry(self, tmp_path):
        (tmp_path / "progress.md").write_text(SAMPLE_PROGRESS)
        write_progress_entry(tmp_path, 3, {
            "date": "2026-04-02",
            "focus": "Caching",
            "what_we_tried": "Added LRU cache for lookups",
            "result": "Keep",
            "metrics": "65s → 55s",
            "insights": "Cache hit rate ~80%",
            "next_steps": "Profile remaining bottlenecks",
        })
        text = (tmp_path / "progress.md").read_text()
        assert "## Iteration 3" in text
        assert "Added LRU cache for lookups" in text
        assert "**Last Iteration:** 3" in text

    def test_write_progress_entry_creates_file(self, tmp_path):
        write_progress_entry(tmp_path, 1, {
            "what_we_tried": "First attempt",
            "result": "Keep",
        })
        assert (tmp_path / "progress.md").exists()
        text = (tmp_path / "progress.md").read_text()
        assert "## Iteration 1" in text
        assert "First attempt" in text


class TestWriteResultsEntry:
    def test_write_results_entry(self, tmp_path):
        # Create initial results.json
        initial = {
            "goal_id": "test",
            "created": "2026-04-01T00:00:00Z",
            "last_updated": "2026-04-01T00:00:00Z",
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
        (tmp_path / "results.json").write_text(json.dumps(initial))

        write_results_entry(tmp_path, {
            "iteration": 1,
            "timestamp": "2026-04-02T10:00:00Z",
            "approach": "Vectorized merge",
            "decision": "keep",
            "metrics": {"speed": 0.65, "correctness": 1.0},
            "overall_score": 0.7,
            "reasoning": "First iteration baseline",
        })

        results = read_results(tmp_path)
        assert results["summary"]["total_iterations"] == 1
        assert results["summary"]["best_score"] == 0.7
        assert results["summary"]["best_iteration"] == 1

    def test_write_results_entry_updates_best(self, tmp_path):
        initial = {
            "goal_id": "test",
            "created": "2026-04-01T00:00:00Z",
            "last_updated": "2026-04-01T00:00:00Z",
            "metadata": {},
            "iterations": [],
            "summary": {"best_iteration": None, "best_score": None, "total_iterations": 0},
        }
        (tmp_path / "results.json").write_text(json.dumps(initial))

        write_results_entry(tmp_path, {
            "iteration": 1,
            "timestamp": "2026-04-02T10:00:00Z",
            "approach": "Approach A",
            "decision": "keep",
            "metrics": {"score": 0.5},
            "overall_score": 0.5,
            "reasoning": "Baseline",
        })
        write_results_entry(tmp_path, {
            "iteration": 2,
            "timestamp": "2026-04-02T10:05:00Z",
            "approach": "Approach B",
            "decision": "keep",
            "metrics": {"score": 0.8},
            "overall_score": 0.8,
            "reasoning": "Better",
        })

        results = read_results(tmp_path)
        assert results["summary"]["total_iterations"] == 2
        assert results["summary"]["best_score"] == 0.8
        assert results["summary"]["best_iteration"] == 2

    def test_write_results_entry_creates_file(self, tmp_path):
        write_results_entry(tmp_path, {
            "iteration": 1,
            "timestamp": "2026-04-02T10:00:00Z",
            "approach": "First try",
            "decision": "keep",
            "metrics": {"score": 0.5},
            "overall_score": 0.5,
            "reasoning": "Baseline",
        })
        assert (tmp_path / "results.json").exists()
        results = read_results(tmp_path)
        assert results["summary"]["total_iterations"] == 1


class TestInitializeFiles:
    def test_initialize_files(self, tmp_path):
        target = tmp_path / "loop"
        initialize_files(target, "Test optimization goal", {})
        assert (target / "goal.md").exists()
        assert (target / "progress.md").exists()
        assert (target / "results.json").exists()
        assert (target / "config.yaml").exists()
        assert (target / "evaluation" / "scorer.py").exists()

        goal = read_goal(target)
        assert goal["status"] != "not_found"
        assert "Test optimization goal" in goal["raw"]

        results = read_results(target)
        assert results["summary"]["total_iterations"] == 0
        assert results["goal_id"] != ""

    def test_initialize_files_no_overwrite(self, tmp_path):
        target = tmp_path / "loop"
        target.mkdir()
        original = "# Goal: My Existing Goal\n\n**Objective:** Keep this.\n"
        (target / "goal.md").write_text(original)

        initialize_files(target, "Different goal text", {})

        # goal.md should NOT have been overwritten
        assert (target / "goal.md").read_text() == original
        # But other files should have been created
        assert (target / "progress.md").exists()
        assert (target / "results.json").exists()

    def test_initialize_files_formatted_goal(self, tmp_path):
        target = tmp_path / "loop"
        formatted = "# Goal: Pre-formatted\n\n**Objective:** Already formatted.\n"
        initialize_files(target, formatted, {})
        assert (target / "goal.md").read_text() == formatted
