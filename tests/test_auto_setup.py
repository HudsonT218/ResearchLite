"""Tests for auto-setup prompt during init and CLI setup subcommand."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _run_cli(*args, stdin_input=None):
    """Run researchlite CLI as a subprocess."""
    return subprocess.run(
        [sys.executable, "-m", "researchlite"] + list(args),
        capture_output=True,
        text=True,
        input=stdin_input,
        cwd=str(PROJECT_ROOT),
    )


class TestSetupSubcommand:
    def test_setup_help(self):
        result = _run_cli("setup", "--help")
        assert result.returncode == 0
        assert "--working-dir" in result.stdout
        assert "--non-interactive" in result.stdout
        assert "--provider" in result.stdout
        assert "--depth" in result.stdout

    def test_setup_non_interactive_writes_config(self, tmp_path):
        loop_dir = tmp_path / "loop"

        result = _run_cli(
            "setup", "--working-dir", str(loop_dir),
            "--non-interactive",
            "--provider", "duckduckgo",
            "--depth", "standard",
        )

        assert result.returncode == 0
        assert (loop_dir / "config.yaml").exists()

        import yaml
        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["research"]["provider"] == "duckduckgo"
        assert config["research"]["max_iterations"] == 2

    def test_setup_non_interactive_default_provider(self, tmp_path):
        loop_dir = tmp_path / "loop"

        result = _run_cli(
            "setup", "--working-dir", str(loop_dir),
            "--non-interactive",
        )

        assert result.returncode == 0

        import yaml
        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["research"]["provider"] == "auto"

    def test_setup_creates_directory(self, tmp_path):
        loop_dir = tmp_path / "new" / "loop"

        result = _run_cli(
            "setup", "--working-dir", str(loop_dir),
            "--non-interactive",
            "--provider", "none",
        )

        assert result.returncode == 0
        assert loop_dir.exists()
        assert (loop_dir / "config.yaml").exists()

    def test_setup_preserves_existing_config(self, tmp_path):
        loop_dir = tmp_path / "loop"
        loop_dir.mkdir()

        import yaml
        existing = {"budgets": {"time_minutes": 99}}
        (loop_dir / "config.yaml").write_text(yaml.dump(existing))

        result = _run_cli(
            "setup", "--working-dir", str(loop_dir),
            "--non-interactive",
            "--provider", "duckduckgo",
        )

        assert result.returncode == 0
        config = yaml.safe_load((loop_dir / "config.yaml").read_text())
        assert config["budgets"]["time_minutes"] == 99
        assert config["research"]["provider"] == "duckduckgo"


class TestAutoSetupOnInit:
    def test_init_skips_setup_when_piped(self, tmp_path):
        """When stdin is not a TTY (piped), init should not prompt for setup."""
        loop_dir = tmp_path / "loop"

        # Pass empty stdin (not a TTY)
        result = _run_cli(
            "init", "--working-dir", str(loop_dir),
            "--goal", "Test goal",
            stdin_input="",
        )

        # Should succeed without hanging
        assert result.returncode == 0
        assert "Initialized" in result.stdout

    def test_init_works_without_setup(self, tmp_path):
        """Init should work fine when user declines setup."""
        loop_dir = tmp_path / "loop"

        # Pass "n" to decline setup prompt
        result = _run_cli(
            "init", "--working-dir", str(loop_dir),
            "--goal", "Test goal",
            stdin_input="n\n",
        )

        assert result.returncode == 0
        assert (loop_dir / "goal.md").exists()
        assert (loop_dir / "config.yaml").exists()


class TestHelpShowsSetup:
    def test_help_shows_setup_command(self):
        result = _run_cli("--help")
        assert result.returncode == 0
        assert "setup" in result.stdout

    def test_version_shows_0_2_0(self):
        result = _run_cli("--version")
        assert result.returncode == 0
        assert "0.2.0" in result.stdout
