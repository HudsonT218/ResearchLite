"""Tests for researchlite.setup_tui — interactive setup flow."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml

from researchlite.setup_tui import (
    _apply_research_config,
    _depth_label,
    _depth_to_tier,
    _read_config,
    _write_config,
    run_setup_non_interactive,
)


class TestApplyResearchConfig:
    def test_sets_research_fields(self):
        config = {}
        _apply_research_config(
            config, provider="duckduckgo",
            max_iterations=2, max_queries=3, cost_tier="standard",
        )

        assert config["research"]["provider"] == "duckduckgo"
        assert config["research"]["max_iterations"] == 2
        assert config["research"]["max_queries_per_iteration"] == 3
        assert config["cost"]["tier"] == "standard"

    def test_preserves_existing_fields(self):
        config = {
            "budgets": {"time_minutes": 60},
            "evaluation": {"scorer_script": "custom.py"},
        }
        _apply_research_config(config, provider="tavily", max_iterations=1, max_queries=2)

        assert config["budgets"]["time_minutes"] == 60
        assert config["evaluation"]["scorer_script"] == "custom.py"
        assert config["research"]["provider"] == "tavily"

    def test_sets_local_dir(self):
        config = {}
        _apply_research_config(config, provider="local", local_dir="/docs")
        assert config["research"]["local_dir"] == "/docs"

    def test_sets_tavily_key(self):
        config = {}
        _apply_research_config(config, provider="tavily", tavily_key="key123")
        assert config["research"]["tavily_api_key"] == "key123"


class TestReadWriteConfig:
    def test_read_missing_file(self, tmp_path):
        config = _read_config(tmp_path / "config.yaml")
        assert config == {}

    def test_read_existing_file(self, tmp_path):
        config_path = tmp_path / "config.yaml"
        config_path.write_text("budgets:\n  time_minutes: 60\n")

        config = _read_config(config_path)
        assert config["budgets"]["time_minutes"] == 60

    def test_write_creates_file(self, tmp_path):
        config_path = tmp_path / "config.yaml"
        _write_config(config_path, {"research": {"provider": "duckduckgo"}})

        assert config_path.exists()
        data = yaml.safe_load(config_path.read_text())
        assert data["research"]["provider"] == "duckduckgo"

    def test_write_creates_parent_dirs(self, tmp_path):
        config_path = tmp_path / "deep" / "nested" / "config.yaml"
        _write_config(config_path, {"test": True})
        assert config_path.exists()


class TestDepthHelpers:
    def test_depth_to_tier(self):
        assert _depth_to_tier(1) == "economy"
        assert _depth_to_tier(2) == "standard"
        assert _depth_to_tier(3) == "quality"
        assert _depth_to_tier(5) == "quality"

    def test_depth_label(self):
        label = _depth_label(2, 3)
        assert "Standard" in label
        assert "2 iterations" in label
        assert "6 searches" in label

    def test_depth_label_light(self):
        label = _depth_label(1, 2)
        assert "Light" in label

    def test_depth_label_deep(self):
        label = _depth_label(3, 5)
        assert "Deep" in label


class TestRunSetupNonInteractive:
    def test_writes_correct_config_duckduckgo_standard(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(
            loop_dir, provider="duckduckgo", depth="standard",
        )

        assert result["provider"] == "duckduckgo"
        assert result["max_iterations"] == 2
        assert result["max_queries"] == 3
        assert result["cost_tier"] == "standard"

        # Verify config file
        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["research"]["provider"] == "duckduckgo"
        assert config["research"]["max_iterations"] == 2

    def test_writes_light_depth(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(loop_dir, provider="auto", depth="light")

        assert result["max_iterations"] == 1
        assert result["max_queries"] == 2
        assert result["cost_tier"] == "economy"

    def test_writes_deep_depth(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(loop_dir, provider="auto", depth="deep")

        assert result["max_iterations"] == 3
        assert result["max_queries"] == 5
        assert result["cost_tier"] == "quality"

    def test_preserves_existing_config(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        # Write pre-existing config
        existing = {"budgets": {"time_minutes": 120}, "evaluation": {"timeout_seconds": 60}}
        (loop_dir / "config.yaml").write_text(yaml.dump(existing))

        run_setup_non_interactive(loop_dir, provider="duckduckgo", depth="standard")

        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        # Research fields should be set
        assert config["research"]["provider"] == "duckduckgo"
        # Existing fields should be preserved
        assert config["budgets"]["time_minutes"] == 120
        assert config["evaluation"]["timeout_seconds"] == 60

    def test_creates_dir_if_needed(self, tmp_path):
        loop_dir = tmp_path / "new" / "loop"
        run_setup_non_interactive(loop_dir, provider="none", depth="light")
        assert (loop_dir / "config.yaml").exists()

    def test_with_local_dir(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        docs = tmp_path / "docs"
        docs.mkdir()

        result = run_setup_non_interactive(
            loop_dir, provider="local", depth="standard",
            local_dir=str(docs),
        )

        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["research"]["local_dir"] == str(docs)

    def test_with_tavily_key(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        result = run_setup_non_interactive(
            loop_dir, provider="tavily", depth="standard",
            tavily_key="test-api-key",
        )

        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["research"]["tavily_api_key"] == "test-api-key"


class TestFallbackWhenQuestionaryMissing:
    def test_has_questionary_returns_false_on_import_error(self):
        from researchlite.setup_tui import _has_questionary

        import sys
        original = sys.modules.get("questionary")
        sys.modules["questionary"] = None
        try:
            assert _has_questionary() is False
        finally:
            if original is not None:
                sys.modules["questionary"] = original
            else:
                sys.modules.pop("questionary", None)
