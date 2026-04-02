"""Tests for researchlite.keep_revert — decision logic for keep vs revert."""

from researchlite.keep_revert import get_decision_reasoning, has_plateaued, should_keep

DEFAULT_CONFIG = {
    "improvement_threshold": 0.01,
    "exploration_budget_fraction": 0.7,
}


class TestShouldKeep:
    def test_first_iteration_always_keep(self):
        assert should_keep(0.5, 0.0, 1, 10, DEFAULT_CONFIG) is True
        assert should_keep(0.0, 0.0, 1, 10, DEFAULT_CONFIG) is True
        assert should_keep(0.5, None, 1, 10, DEFAULT_CONFIG) is True

    def test_no_previous_best_keep(self):
        assert should_keep(0.3, None, 2, 10, DEFAULT_CONFIG) is True
        assert should_keep(0.3, 0, 2, 10, DEFAULT_CONFIG) is True

    def test_exploration_phase_improvement_keep(self):
        # Iteration 3 of 10, exploration phase (3 <= 10*0.7 = 7)
        assert should_keep(0.6, 0.5, 3, 10, DEFAULT_CONFIG) is True

    def test_exploration_phase_regression_revert(self):
        # Iteration 3 of 10, exploration phase, score went down
        assert should_keep(0.4, 0.5, 3, 10, DEFAULT_CONFIG) is False

    def test_exploitation_phase_small_regression_keep(self):
        # Iteration 9 of 10, exploitation phase (9 > 7)
        # threshold 0.01, so floor = 0.8 * 0.99 = 0.792
        assert should_keep(0.795, 0.8, 9, 10, DEFAULT_CONFIG) is True

    def test_exploitation_phase_large_regression_revert(self):
        # Iteration 9 of 10, exploitation phase
        # floor = 0.8 * 0.99 = 0.792, score 0.7 < 0.792
        assert should_keep(0.7, 0.8, 9, 10, DEFAULT_CONFIG) is False

    def test_total_failure_revert(self):
        assert should_keep(0.0, 0.5, 3, 10, DEFAULT_CONFIG) is False

    def test_exploitation_exact_floor_keeps(self):
        # Iteration 8 of 10 with exploration_fraction 0.7 → cutoff at 7, so exploitation
        # floor = 0.5 * (1 - 0.01) = 0.495
        assert should_keep(0.495, 0.5, 8, 10, DEFAULT_CONFIG) is True

    def test_exploration_equal_score_reverts(self):
        # In exploration, equal score (no improvement) should revert
        assert should_keep(0.5, 0.5, 3, 10, DEFAULT_CONFIG) is False


class TestHasPlateaued:
    def test_detects_flat_scores(self):
        assert has_plateaued([0.5, 0.7, 0.70, 0.705, 0.702], window=3) is True

    def test_not_plateaued_improving(self):
        assert has_plateaued([0.5, 0.6, 0.7, 0.8], window=3) is False

    def test_short_history(self):
        assert has_plateaued([0.5, 0.5], window=3) is False

    def test_exact_window_size(self):
        assert has_plateaued([0.7, 0.7, 0.7], window=3) is True


class TestGetDecisionReasoning:
    def test_keep_reasoning(self):
        msg = get_decision_reasoning(0.8, 0.6, True, 3)
        assert "KEEP" in msg
        assert "Iteration 3" in msg
        assert "improvement" in msg

    def test_revert_reasoning(self):
        msg = get_decision_reasoning(0.4, 0.6, False, 5)
        assert "REVERT" in msg
        assert "Iteration 5" in msg
        assert "regression" in msg

    def test_includes_scores(self):
        msg = get_decision_reasoning(0.75, 0.5, True, 2)
        assert "0.7500" in msg
        assert "0.5000" in msg
