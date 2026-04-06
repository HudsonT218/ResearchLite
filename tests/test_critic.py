"""Tests for researchlite.critic — critic hook for validating improvements."""

import json
from pathlib import Path

import pytest

from researchlite.config import LoopConfig
from researchlite.critic import (
    CriticVerdict,
    _check_oscillation,
    _check_score_ceiling,
    _check_single_metric_dependency,
    _check_suspicious_jump,
    load_custom_critic,
    run_critic,
    run_custom_critic,
)


class TestCriticVerdictDefaults:
    def test_defaults(self):
        verdict = CriticVerdict()
        assert verdict.is_valid is True
        assert verdict.confidence == 0.5
        assert verdict.concerns == []
        assert verdict.recommendation == "accept"
        assert verdict.reasoning == ""


class TestSuspiciousJumpDetection:
    def test_normal_improvement_passes(self):
        # Average improvement is 0.1, current is 0.2 (2x) — not suspicious
        history = [0.3, 0.4, 0.5, 0.6]
        result = _check_suspicious_jump(0.8, 0.6, history)
        assert result is None

    def test_suspicious_jump_flagged(self):
        # Average improvement is 0.1, current is 0.6 (6x) — suspicious
        history = [0.1, 0.2, 0.3, 0.4]
        result = _check_suspicious_jump(1.0, 0.4, history)
        assert result is not None
        assert "Suspicious jump" in result

    def test_no_improvement_passes(self):
        history = [0.5, 0.6, 0.7]
        result = _check_suspicious_jump(0.65, 0.7, history)
        assert result is None

    def test_first_improvement_passes(self):
        # No previous improvements to compare against
        history = [0.5, 0.5, 0.5]
        result = _check_suspicious_jump(0.9, 0.5, history)
        assert result is None

    def test_zero_previous_best(self):
        history = [0.0, 0.0]
        result = _check_suspicious_jump(0.5, 0.0, history)
        assert result is None


class TestSingleMetricDependency:
    def test_balanced_metrics_pass(self):
        metrics = {"speed": 0.8, "quality": 0.7, "memory": 0.75}
        result = _check_single_metric_dependency(metrics, 0.75, 0.5)
        assert result is None

    def test_unbalanced_metrics_flagged(self):
        metrics = {"speed": 0.9, "quality": 0.1, "memory": 0.8}
        result = _check_single_metric_dependency(metrics, 0.6, 0.3)
        assert result is not None
        assert "quality" in result

    def test_no_improvement_passes(self):
        metrics = {"speed": 0.9, "quality": 0.1}
        result = _check_single_metric_dependency(metrics, 0.3, 0.5)
        assert result is None

    def test_single_metric_passes(self):
        metrics = {"score": 0.8}
        result = _check_single_metric_dependency(metrics, 0.8, 0.5)
        assert result is None


class TestOscillationDetection:
    def test_oscillation_detected(self):
        # Clear up-down-up-down pattern
        history = [0.5, 0.7, 0.4, 0.8, 0.3]
        result = _check_oscillation(history)
        assert result is not None
        assert "oscillation" in result.lower()

    def test_steady_improvement_passes(self):
        history = [0.3, 0.4, 0.5, 0.6, 0.7]
        result = _check_oscillation(history)
        assert result is None

    def test_too_few_scores_passes(self):
        history = [0.3, 0.5, 0.4]
        result = _check_oscillation(history)
        assert result is None

    def test_flat_scores_pass(self):
        history = [0.5, 0.5, 0.5, 0.5]
        result = _check_oscillation(history)
        assert result is None


class TestScoreCeiling:
    def test_high_score_flagged(self):
        result = _check_score_ceiling(0.97)
        assert result is not None
        assert "ceiling" in result.lower()

    def test_normal_score_passes(self):
        result = _check_score_ceiling(0.8)
        assert result is None

    def test_boundary_passes(self):
        result = _check_score_ceiling(0.95)
        assert result is None


class TestRunCritic:
    def test_no_concerns(self, tmp_path):
        config = LoopConfig()
        verdict = run_critic(
            tmp_path, 0.6, 0.5,
            {"metric": 0.6}, [0.3, 0.4, 0.5], config,
        )
        assert verdict.is_valid is True
        assert verdict.recommendation == "accept"

    def test_critic_disabled(self, tmp_path):
        config = LoopConfig(critic_enabled=False)
        verdict = run_critic(
            tmp_path, 0.99, 0.1,
            {"metric": 0.99}, [0.1], config,
        )
        assert verdict.is_valid is True
        assert verdict.reasoning == "Critic is disabled"

    def test_suspicious_jump_triggers_reject(self, tmp_path):
        config = LoopConfig()
        # Average improvement is 0.05, jump is 0.5 (10x)
        verdict = run_critic(
            tmp_path, 0.9, 0.4,
            {"metric": 0.9}, [0.2, 0.25, 0.3, 0.35, 0.4], config,
        )
        assert not verdict.is_valid
        assert len(verdict.concerns) >= 1

    def test_ceiling_is_informational(self, tmp_path):
        config = LoopConfig()
        verdict = run_critic(
            tmp_path, 0.97, 0.96,
            {"metric": 0.97}, [0.94, 0.95, 0.96], config,
        )
        assert verdict.is_valid is True
        assert any("ceiling" in c.lower() for c in verdict.concerns)


class TestLoadCustomCritic:
    def test_load_valid_critic(self, tmp_path):
        critic_code = (
            "def critique(working_dir, current_score, previous_best, metrics, score_history):\n"
            "    return {\n"
            "        'is_valid': True,\n"
            "        'confidence': 0.9,\n"
            "        'concerns': [],\n"
            "        'recommendation': 'accept',\n"
            "        'reasoning': 'Custom critic says OK',\n"
            "    }\n"
        )
        critic_path = tmp_path / "critic.py"
        critic_path.write_text(critic_code)

        fn = load_custom_critic(critic_path)
        assert fn is not None
        assert callable(fn)

    def test_load_missing_file(self, tmp_path):
        fn = load_custom_critic(tmp_path / "nonexistent.py")
        assert fn is None

    def test_load_no_critique_function(self, tmp_path):
        critic_path = tmp_path / "critic.py"
        critic_path.write_text("def not_critique(): pass\n")

        fn = load_custom_critic(critic_path)
        assert fn is None

    def test_load_syntax_error(self, tmp_path):
        critic_path = tmp_path / "critic.py"
        critic_path.write_text("def critique(: broken syntax\n")

        fn = load_custom_critic(critic_path)
        assert fn is None


class TestRunCustomCritic:
    def test_valid_custom_critic(self, tmp_path):
        def mock_critique(working_dir, current_score, previous_best, metrics, score_history):
            return {
                "is_valid": False,
                "confidence": 0.85,
                "concerns": ["Too fast"],
                "recommendation": "reject",
                "reasoning": "Improvement too rapid",
            }

        verdict = run_custom_critic(
            mock_critique, tmp_path, 0.9, 0.4, {"m": 0.9}, [0.3, 0.4],
        )
        assert verdict.is_valid is False
        assert verdict.confidence == 0.85
        assert "Too fast" in verdict.concerns

    def test_crashing_custom_critic(self, tmp_path):
        def bad_critique(working_dir, current_score, previous_best, metrics, score_history):
            raise RuntimeError("Critic crashed!")

        verdict = run_custom_critic(
            bad_critique, tmp_path, 0.9, 0.4, {}, [],
        )
        # Should not crash, should default to accept
        assert verdict.is_valid is True
        assert "error" in verdict.concerns[0].lower()

    def test_invalid_return_type(self, tmp_path):
        def bad_return(working_dir, current_score, previous_best, metrics, score_history):
            return "not a dict"

        verdict = run_custom_critic(
            bad_return, tmp_path, 0.9, 0.4, {}, [],
        )
        assert verdict.is_valid is True


class TestCombinedCritics:
    def test_builtin_plus_custom(self, tmp_path):
        """Test that both built-in and custom critics can run."""
        config = LoopConfig()

        # Built-in critic should pass (normal improvement)
        builtin_verdict = run_critic(
            tmp_path, 0.6, 0.5,
            {"metric": 0.6}, [0.3, 0.4, 0.5], config,
        )
        assert builtin_verdict.is_valid is True

        # Custom critic rejects
        def strict_critique(working_dir, current_score, previous_best, metrics, score_history):
            return {
                "is_valid": False,
                "confidence": 0.9,
                "concerns": ["Custom check failed"],
                "recommendation": "reject",
                "reasoning": "Strict custom policy",
            }

        custom_verdict = run_custom_critic(
            strict_critique, tmp_path, 0.6, 0.5, {"metric": 0.6}, [0.3, 0.4, 0.5],
        )
        assert custom_verdict.is_valid is False

        # In the loop, this would combine — custom critic can override
