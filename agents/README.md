# Agent Integrations

ResearchLite works with any LLM-powered agent. Choose your integration path:

| Path | Best For | How |
|------|----------|-----|
| **OpenClaw plugin** | OpenClaw users | Native tools, zero glue code |
| **Python import** | Python agents | `from researchlite import run_iteration` |
| **CLI subprocess** | Any agent (Bash, JS, etc.) | `python -m researchlite run` |

## OpenClaw (Native Plugin)

The `openclaw/` directory contains a full OpenClaw plugin with 5 registered tools and a workspace skill. See [openclaw/README.md](openclaw/README.md) for installation.

## Python / CLI (Any Agent)

The `generic/` directory has a working example of a Python agent using ResearchLite via subprocess. See [../docs/INTEGRATION_GUIDE.md](../docs/INTEGRATION_GUIDE.md) for the full integration pattern.

## How It Works

Your agent calls ResearchLite (via plugin tools, Python import, or CLI). ResearchLite handles evaluation, scoring, and keep/revert decisions. Your agent handles the actual work (writing code, doing research, refining prompts, etc.).
