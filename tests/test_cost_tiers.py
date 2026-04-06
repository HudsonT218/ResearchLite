"""Tests for cost tier configuration and its effect on research parameters."""

from pathlib import Path

import pytest
import yaml

from researchlite.config import LoopConfig, load_config
from researchlite.setup_tui import _apply_research_config, _depth_to_tier, run_setup_non_interactive


class TestCostTierConfig:
    def test_economy_tier_parameters(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(loop_dir, provider="auto", depth="light")

        assert result["cost_tier"] == "economy"
        assert result["max_iterations"] == 1
        assert result["max_queries"] == 2

    def test_standard_tier_parameters(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(loop_dir, provider="auto", depth="standard")

        assert result["cost_tier"] == "standard"
        assert result["max_iterations"] == 2
        assert result["max_queries"] == 3

    def test_quality_tier_parameters(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(loop_dir, provider="auto", depth="deep")

        assert result["cost_tier"] == "quality"
        assert result["max_iterations"] == 3
        assert result["max_queries"] == 5


class TestCostTierInConfig:
    def test_load_config_reads_cost_tier(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        config_data = {
            "cost": {"tier": "quality"},
            "research": {"provider": "auto", "max_iterations": 3, "max_queries_per_iteration": 5},
        }
        (loop_dir / "config.yaml").write_text(yaml.dump(config_data))

        config = load_config(loop_dir)
        assert config.cost_tier == "quality"
        assert config.research_max_iterations == 3
        assert config.research_max_queries == 5

    def test_default_cost_tier_is_standard(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()
        (loop_dir / "config.yaml").write_text("# empty config\n")

        config = load_config(loop_dir)
        assert config.cost_tier == "standard"

    def test_cost_tier_saved_to_config(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        run_setup_non_interactive(loop_dir, provider="duckduckgo", depth="deep")

        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["cost"]["tier"] == "quality"


class TestDepthToTierMapping:
    def test_mapping_values(self):
        assert _depth_to_tier(1) == "economy"
        assert _depth_to_tier(2) == "standard"
        assert _depth_to_tier(3) == "quality"
        assert _depth_to_tier(4) == "quality"
        assert _depth_to_tier(10) == "quality"
