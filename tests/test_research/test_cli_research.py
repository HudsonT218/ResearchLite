"""Tests for the researchlite CLI research subcommand."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _run_cli(*args):
    """Run researchlite CLI as a subprocess and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "researchlite"] + list(args),
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
    )


def _init_loop(tmp_path):
    """Initialize a minimal loop directory for research tests."""
    loop_dir = tmp_path / "loop"
    result = _run_cli("init", "--working-dir", str(loop_dir), "--goal", "Test goal")
    assert result.returncode == 0
    return loop_dir


class TestResearchSubcommandHelp:
    def test_help_shows_research(self):
        result = _run_cli("--help")
        assert result.returncode == 0
        assert "research" in result.stdout

    def test_research_help(self):
        result = _run_cli("research", "--help")
        assert result.returncode == 0
        assert "query" in result.stdout
        assert "--working-dir" in result.stdout
        assert "--max-results" in result.stdout
        assert "--format" in result.stdout
        assert "--no-refine" in result.stdout


class TestResearchSubcommandExecution:
    def test_research_json_format(self, tmp_path):
        """Test research outputs valid JSON with mocked provider."""
        loop_dir = _init_loop(tmp_path)

        # Create a search dir with content for local provider
        search_dir = tmp_path / "docs"
        search_dir.mkdir()
        (search_dir / "test.md").write_text("optimization techniques for testing")

        # Update config to use local provider pointing at our test docs
        import yaml

        config_path = loop_dir / "config.yaml"
        config_text = config_path.read_text()
        config_data = yaml.safe_load(config_text) or {}
        config_data["research"] = {
            "provider": "local",
            "local_dir": str(search_dir),
        }
        config_path.write_text(yaml.dump(config_data))

        result = _run_cli(
            "research", "optimization",
            "--working-dir", str(loop_dir),
            "--format", "json",
            "--no-refine",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "query" in data
        assert "results" in data
        assert data["query"] == "optimization"

    def test_research_text_format(self, tmp_path):
        """Test research text output."""
        loop_dir = _init_loop(tmp_path)

        search_dir = tmp_path / "docs"
        search_dir.mkdir()
        (search_dir / "test.md").write_text("optimization techniques content here")

        import yaml

        config_path = loop_dir / "config.yaml"
        config_text = config_path.read_text()
        config_data = yaml.safe_load(config_text) or {}
        config_data["research"] = {
            "provider": "local",
            "local_dir": str(search_dir),
        }
        config_path.write_text(yaml.dump(config_data))

        result = _run_cli(
            "research", "optimization",
            "--working-dir", str(loop_dir),
            "--format", "text",
            "--no-refine",
        )

        assert result.returncode == 0
        assert "Research Results:" in result.stdout

    def test_research_no_refine(self, tmp_path):
        """Test that --no-refine limits to one iteration."""
        loop_dir = _init_loop(tmp_path)

        search_dir = tmp_path / "docs"
        search_dir.mkdir()
        (search_dir / "test.md").write_text("some content")

        import yaml

        config_path = loop_dir / "config.yaml"
        config_text = config_path.read_text()
        config_data = yaml.safe_load(config_text) or {}
        config_data["research"] = {
            "provider": "local",
            "local_dir": str(search_dir),
        }
        config_path.write_text(yaml.dump(config_data))

        result = _run_cli(
            "research", "content",
            "--working-dir", str(loop_dir),
            "--format", "json",
            "--no-refine",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["iterations_used"] == 1

    def test_research_missing_dir_errors(self, tmp_path):
        result = _run_cli(
            "research", "test query",
            "--working-dir", str(tmp_path / "nonexistent"),
        )
        assert result.returncode != 0
        assert "Error" in result.stderr

    def test_research_no_providers_errors(self, tmp_path):
        """Test that research fails gracefully when no providers are available."""
        loop_dir = _init_loop(tmp_path)

        import yaml

        config_path = loop_dir / "config.yaml"
        config_text = config_path.read_text()
        config_data = yaml.safe_load(config_text) or {}
        config_data["research"] = {
            "provider": "none",
        }
        config_path.write_text(yaml.dump(config_data))

        result = _run_cli(
            "research", "test query",
            "--working-dir", str(loop_dir),
        )

        assert result.returncode != 0
        assert "no research providers available" in result.stderr.lower()

    def test_research_provider_override(self, tmp_path):
        """Test --provider override selects the specified provider."""
        loop_dir = _init_loop(tmp_path)

        search_dir = tmp_path / "docs"
        search_dir.mkdir()
        (search_dir / "test.md").write_text("keyword content")

        import yaml

        config_path = loop_dir / "config.yaml"
        config_text = config_path.read_text()
        config_data = yaml.safe_load(config_text) or {}
        config_data["research"] = {
            "provider": "auto",
            "local_dir": str(search_dir),
        }
        config_path.write_text(yaml.dump(config_data))

        result = _run_cli(
            "research", "keyword",
            "--working-dir", str(loop_dir),
            "--provider", "local",
            "--format", "json",
            "--no-refine",
        )

        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["provider"] == "local_files"
