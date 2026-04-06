"""Interactive TUI setup flow for ResearchLite research providers.

Falls back to basic input() prompts if questionary is not installed.
"""

import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


# --- Prompt helpers: questionary with input() fallback ---

def _has_questionary() -> bool:
    """Check if the questionary library is available."""
    try:
        import questionary  # noqa: F401
        return True
    except ImportError:
        return False


def _select(message: str, choices: list, default: Optional[str] = None) -> str:
    """Present a single-select prompt.

    Uses questionary if available, otherwise numbered input() menu.

    Args:
        message: The prompt message.
        choices: List of choice strings.
        default: Optional default choice.

    Returns:
        The selected choice string.
    """
    if _has_questionary():
        import questionary
        result = questionary.select(message, choices=choices, default=default).ask()
        if result is None:
            # User pressed Ctrl+C
            return default or choices[0]
        return result

    # Fallback: numbered menu
    print("")
    print(message)
    for i, choice in enumerate(choices, 1):
        marker = " [default]" if choice == default else ""
        print("  {}. {}{}".format(i, choice, marker))

    while True:
        raw = input("Enter number (1-{}): ".format(len(choices))).strip()
        if not raw and default:
            return default
        try:
            idx = int(raw) - 1
            if 0 <= idx < len(choices):
                return choices[idx]
        except ValueError:
            pass
        print("Please enter a number between 1 and {}.".format(len(choices)))


def _confirm(message: str, default: bool = True) -> bool:
    """Present a yes/no confirmation prompt.

    Args:
        message: The prompt message.
        default: Default value if user just presses Enter.

    Returns:
        True for yes, False for no.
    """
    if _has_questionary():
        import questionary
        result = questionary.confirm(message, default=default).ask()
        if result is None:
            return default
        return result

    suffix = " [Y/n] " if default else " [y/N] "
    raw = input(message + suffix).strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes")


def _text_input(message: str, default: str = "") -> str:
    """Present a text input prompt.

    Args:
        message: The prompt message.
        default: Default value.

    Returns:
        The entered text, or default if empty.
    """
    if _has_questionary():
        import questionary
        result = questionary.text(message, default=default).ask()
        if result is None:
            return default
        return result

    if default:
        raw = input("{} [{}]: ".format(message, default)).strip()
    else:
        raw = input("{}: ".format(message)).strip()
    return raw if raw else default


# --- Config I/O ---

def _read_config(config_path: Path) -> Dict[str, Any]:
    """Read existing config.yaml or return empty dict.

    Args:
        config_path: Path to config.yaml.

    Returns:
        Parsed YAML dict.
    """
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def _write_config(config_path: Path, data: Dict[str, Any]) -> None:
    """Write config dict to YAML, preserving non-research fields.

    Args:
        config_path: Path to config.yaml.
        data: Full config dict.
    """
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)


def _apply_research_config(
    config: Dict[str, Any],
    provider: str,
    local_dir: str = "",
    tavily_key: str = "",
    max_iterations: int = 2,
    max_queries: int = 3,
    cost_tier: str = "standard",
) -> Dict[str, Any]:
    """Merge research settings into an existing config dict.

    Never clobbers non-research settings.

    Args:
        config: Existing config dict (modified in place and returned).
        provider: Provider name.
        local_dir: Local search directory path.
        tavily_key: Tavily API key.
        max_iterations: Research iterations per query.
        max_queries: Searches per iteration.
        cost_tier: Cost tier name.

    Returns:
        The updated config dict.
    """
    if "research" not in config:
        config["research"] = {}

    config["research"]["provider"] = provider
    config["research"]["max_iterations"] = max_iterations
    config["research"]["max_queries_per_iteration"] = max_queries

    if local_dir:
        config["research"]["local_dir"] = local_dir
    if tavily_key:
        config["research"]["tavily_api_key"] = tavily_key

    if "cost" not in config:
        config["cost"] = {}
    config["cost"]["tier"] = cost_tier

    return config


# --- Setup screens ---

def _screen_welcome() -> None:
    """Display the welcome screen."""
    print("")
    print("=" * 51)
    print("  ResearchLite Setup")
    print("=" * 51)
    print("")
    print("ResearchLite runs iterative research > evaluate > improve loops.")
    print("For the \"research\" step to actually work, your agent needs a way")
    print("to look things up -- search the web, read local docs, or query APIs.")
    print("")
    print("Without a research backend, your agent can only work with what it")
    print("already knows, which limits how much it can improve each iteration.")
    print("")
    print("Let's set that up now. This takes about 30 seconds.")
    print("")
    input("Press Enter to continue...")


def _screen_agent_capability() -> str:
    """Ask about agent's existing research capabilities.

    Returns:
        One of: "full", "partial", "none".
    """
    choices = [
        "Yes -- my agent has its own research tools",
        "Partially -- it can do some things but not everything",
        "No -- I need research tools",
    ]
    answer = _select(
        "Does your agent already have research capabilities?",
        choices,
        default=choices[2],
    )

    if answer == choices[0]:
        print("")
        print("Got it. ResearchLite will manage the loop and scoring.")
        print("Your agent handles research.")
        return "full"
    elif answer == choices[1]:
        print("")
        print("No problem. You can combine your agent's tools with")
        print("ResearchLite's built-in providers.")
        return "partial"
    else:
        return "none"


def _check_ddg_installed() -> bool:
    """Check if duckduckgo-search is installed."""
    try:
        import duckduckgo_search  # noqa: F401
        return True
    except ImportError:
        return False


def _install_ddg() -> bool:
    """Attempt to install duckduckgo-search via pip.

    Returns:
        True if installation succeeded.
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "duckduckgo-search"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode == 0
    except Exception:
        return False


def _setup_ddg() -> bool:
    """Handle DuckDuckGo provider setup.

    Returns:
        True if DDG is ready to use.
    """
    if _check_ddg_installed():
        print("  DuckDuckGo is ready.")
        return True

    print("  DuckDuckGo requires the duckduckgo-search package.")
    if _confirm("  Install it now? (pip install duckduckgo-search)"):
        print("  Installing...")
        if _install_ddg():
            print("  DuckDuckGo installed successfully.")
            return True
        else:
            print("  Installation failed. You can install it later:")
            print("    pip install researchlite[research]")
            return False
    else:
        print("  You can install it later: pip install researchlite[research]")
        return False


def _screen_choose_provider() -> Dict[str, Any]:
    """Let the user choose a research backend.

    Returns:
        Dict with keys: provider, local_dir, tavily_key.
    """
    choices = [
        "DuckDuckGo (recommended) -- Free web search, no API key",
        "Local file search -- Search a folder of documents",
        "Tavily -- AI-optimized web search, needs API key",
        "All available (best results) -- Uses every provider together",
        "Skip for now",
    ]
    answer = _select(
        "Choose a research backend:",
        choices,
        default=choices[0],
    )

    result = {"provider": "none", "local_dir": "", "tavily_key": ""}

    if answer == choices[0]:
        # DuckDuckGo
        _setup_ddg()
        result["provider"] = "duckduckgo"

    elif answer == choices[1]:
        # Local files
        while True:
            folder = _text_input("Which folder should ResearchLite search?")
            if folder and Path(folder).is_dir():
                count = sum(1 for _ in Path(folder).rglob("*") if _.is_file())
                print("  Found {} files in {}".format(count, folder))
                result["provider"] = "local"
                result["local_dir"] = str(Path(folder).resolve())
                break
            elif not folder:
                print("  Skipping local file search.")
                break
            else:
                print("  Directory not found: {}".format(folder))
                if not _confirm("  Try another path?"):
                    break

    elif answer == choices[2]:
        # Tavily
        key = _text_input("Paste your Tavily API key (get one free at tavily.com/api)")
        if key:
            print("  Tavily configured.")
            result["provider"] = "tavily"
            result["tavily_key"] = key
        else:
            print("  No key provided. Skipping Tavily.")

    elif answer == choices[3]:
        # All available
        print("")
        print("Setting up all available providers...")
        print("")
        ddg_ok = _setup_ddg()
        print("")

        local_dir = ""
        if _confirm("Do you have a local docs folder to search?", default=False):
            folder = _text_input("Folder path")
            if folder and Path(folder).is_dir():
                local_dir = str(Path(folder).resolve())
                count = sum(1 for _ in Path(folder).rglob("*") if _.is_file())
                print("  Found {} files in {}".format(count, folder))
        print("")

        tavily_key = ""
        if _confirm("Do you have a Tavily API key?", default=False):
            tavily_key = _text_input("Tavily API key")
            if tavily_key:
                print("  Tavily configured.")

        result["provider"] = "auto"
        result["local_dir"] = local_dir
        result["tavily_key"] = tavily_key

    else:
        # Skip
        print("  You can configure research later with: researchlite setup")
        result["provider"] = "none"

    return result


def _screen_research_depth() -> Dict[str, int]:
    """Let the user choose research depth.

    Returns:
        Dict with keys: max_iterations, max_queries.
    """
    choices = [
        "Light (1 iteration, ~2 searches) -- Fastest",
        "Standard (2 iterations, ~6 searches) -- Recommended",
        "Deep (3 iterations, ~15 searches) -- More thorough but slower",
        "Custom",
    ]
    answer = _select(
        "How thorough should each research cycle be?",
        choices,
        default=choices[1],
    )

    if answer == choices[0]:
        return {"max_iterations": 1, "max_queries": 2}

    elif answer == choices[1]:
        return {"max_iterations": 2, "max_queries": 3}

    elif answer == choices[2]:
        print("  Note: Each research cycle will take 2-3x longer than Standard.")
        return {"max_iterations": 3, "max_queries": 5}

    else:
        # Custom
        iters_str = _text_input("Max iterations per research query", default="2")
        try:
            iters = max(1, int(iters_str))
        except ValueError:
            iters = 2

        queries_str = _text_input("Max searches per iteration", default="3")
        try:
            queries = max(1, int(queries_str))
        except ValueError:
            queries = 3

        if iters > 3:
            print("  Note: Higher iteration counts increase time on CPU.")
            print("  Each additional iteration adds more search+process time")
            print("  to every research call.")

        return {"max_iterations": iters, "max_queries": queries}


def _depth_to_tier(max_iterations: int) -> str:
    """Map research depth to cost tier name.

    Args:
        max_iterations: Number of research iterations.

    Returns:
        Cost tier name.
    """
    if max_iterations <= 1:
        return "economy"
    elif max_iterations <= 2:
        return "standard"
    else:
        return "quality"


def _depth_label(max_iterations: int, max_queries: int) -> str:
    """Generate a human-readable depth label.

    Args:
        max_iterations: Number of research iterations.
        max_queries: Searches per iteration.

    Returns:
        Label string like "Standard (2 iterations, 6 searches)".
    """
    total = max_iterations * max_queries
    if max_iterations <= 1:
        name = "Light"
    elif max_iterations <= 2:
        name = "Standard"
    else:
        name = "Deep"
    return "{} ({} iterations, {} searches)".format(name, max_iterations, total)


def _screen_summary(provider: str, depth_label: str, config_path: Path) -> None:
    """Display the final summary screen.

    Args:
        provider: Provider name.
        depth_label: Human-readable depth label.
        config_path: Path where config was saved.
    """
    provider_display = {
        "duckduckgo": "DuckDuckGo",
        "local": "Local file search",
        "tavily": "Tavily",
        "auto": "All available",
        "none": "None (agent handles research)",
    }.get(provider, provider)

    print("")
    print("=" * 51)
    print("  Setup Complete!")
    print("=" * 51)
    print("")
    print("Research provider:  {}".format(provider_display))
    print("Research depth:     {}".format(depth_label))
    print("Config saved to:    {}".format(config_path))
    print("")
    print("To start a research loop:")
    print("  researchlite init --working-dir <dir> --goal \"Your goal here\"")
    print("")
    print("To reconfigure later:")
    print("  researchlite setup --working-dir <dir>")
    print("")


# --- Main entry points ---

def run_setup_interactive(working_dir: Path) -> Dict[str, Any]:
    """Run the full interactive TUI setup flow.

    Args:
        working_dir: Path to the loop working directory.

    Returns:
        Dict with the research config that was written.
    """
    working_dir = Path(working_dir)
    config_path = working_dir / "config.yaml"

    _screen_welcome()

    capability = _screen_agent_capability()

    if capability == "full":
        provider_info = {"provider": "none", "local_dir": "", "tavily_key": ""}
    else:
        provider_info = _screen_choose_provider()

    if provider_info["provider"] == "none" and capability == "full":
        # Agent handles everything — use light defaults
        depth_info = {"max_iterations": 1, "max_queries": 2}
    else:
        depth_info = _screen_research_depth()

    # Build and save config
    config = _read_config(config_path)
    cost_tier = _depth_to_tier(depth_info["max_iterations"])
    _apply_research_config(
        config,
        provider=provider_info["provider"],
        local_dir=provider_info.get("local_dir", ""),
        tavily_key=provider_info.get("tavily_key", ""),
        max_iterations=depth_info["max_iterations"],
        max_queries=depth_info["max_queries"],
        cost_tier=cost_tier,
    )
    _write_config(config_path, config)

    depth_label = _depth_label(depth_info["max_iterations"], depth_info["max_queries"])
    _screen_summary(provider_info["provider"], depth_label, config_path)

    return {
        "provider": provider_info["provider"],
        "local_dir": provider_info.get("local_dir", ""),
        "tavily_key": provider_info.get("tavily_key", ""),
        "max_iterations": depth_info["max_iterations"],
        "max_queries": depth_info["max_queries"],
        "cost_tier": cost_tier,
    }


def run_setup_non_interactive(
    working_dir: Path,
    provider: str = "auto",
    depth: str = "standard",
    local_dir: str = "",
    tavily_key: str = "",
) -> Dict[str, Any]:
    """Run setup without interactive prompts.

    Args:
        working_dir: Path to the loop working directory.
        provider: Provider name.
        depth: Depth preset name ("light", "standard", "deep").
        local_dir: Local search directory.
        tavily_key: Tavily API key.

    Returns:
        Dict with the research config that was written.
    """
    working_dir = Path(working_dir)
    config_path = working_dir / "config.yaml"

    depth_map = {
        "light": {"max_iterations": 1, "max_queries": 2},
        "standard": {"max_iterations": 2, "max_queries": 3},
        "deep": {"max_iterations": 3, "max_queries": 5},
    }
    depth_info = depth_map.get(depth, depth_map["standard"])
    cost_tier = _depth_to_tier(depth_info["max_iterations"])

    config = _read_config(config_path)
    _apply_research_config(
        config,
        provider=provider,
        local_dir=local_dir,
        tavily_key=tavily_key,
        max_iterations=depth_info["max_iterations"],
        max_queries=depth_info["max_queries"],
        cost_tier=cost_tier,
    )
    _write_config(config_path, config)

    return {
        "provider": provider,
        "local_dir": local_dir,
        "max_iterations": depth_info["max_iterations"],
        "max_queries": depth_info["max_queries"],
        "cost_tier": cost_tier,
    }
