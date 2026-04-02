# ResearchLite

**A general-purpose research and improvement loop for LLM-powered AI agents.**

Think of ResearchLite as a hammer. Your agent brings the brain (its own LLM). ResearchLite provides the process: structured iteration, externalized memory, objective evaluation, and keep-or-revert logic.

## Quick Start

```bash
# Install
pip install researchlite

# Initialize a loop
researchlite init --working-dir ./my-loop --goal "Optimize target.py for speed"

# Run an evaluation
researchlite run --working-dir ./my-loop

# Check status
researchlite status --working-dir ./my-loop
```

## How the Loop Works

```
    ┌──────────────┐
    │  Read State   │  ← goal.md, progress.md, results.json
    └──────┬───────┘
           │
    ┌──────▼───────┐
    │    Plan       │  ← Agent decides what to try
    └──────┬───────┘
           │
    ┌──────▼───────┐
    │    Work       │  ← Agent executes (code, research, etc.)
    └──────┬───────┘
           │
    ┌──────▼───────┐
    │   Evaluate    │  ← Scorer measures the result
    └──────┬───────┘
           │
    ┌──────▼───────┐
    │   Decide      │  ← Keep or revert based on score
    └──────┬───────┘
           │
     ┌─────┴─────┐
     │           │
  ┌──▼──┐   ┌──▼───┐
  │ Keep │   │Revert│  → Roll back to previous best
  └──┬──┘   └──┬───┘
     │         │
     └────┬────┘
          │
    ┌─────▼────┐
    │ Reflect   │  ← Update progress.md with learnings
    └─────┬────┘
          │
          └──→ Next iteration (or stop if budget exhausted)
```

## What Makes It Different

- **No built-in LLM.** The agent already has one. This is process, not inference.
- **Framework-agnostic.** Works with OpenClaw, LangChain, Claude Code, custom agents — anything that can run shell commands or call Python.
- **Files are the API.** State is shared via `goal.md`, `progress.md`, `results.json`, and `evaluation/scorer.py`. No databases, no services, no lock-in.
- **Not opinionated.** Code optimization, prompt refinement, web research, strategic planning — if it can be scored, ResearchLite can loop on it.

## OpenClaw Integration

ResearchLite has first-class OpenClaw support. Install the plugin:

```bash
# Install the Python package
pip install researchlite

# Install the OpenClaw plugin
openclaw plugins install @researchlite/openclaw-plugin

# Or install the skill manually
cp agents/openclaw/SKILL.md ~/.openclaw/workspace/skills/researchlite/SKILL.md
```

Once installed, your OpenClaw agent can use ResearchLite tools directly:
- `researchlite_init` — set up a new loop
- `researchlite_run` — evaluate one iteration
- `researchlite_status` — check progress
- `researchlite_revert` — roll back to best state
- `researchlite_report` — generate summary

See [agents/openclaw/README.md](agents/openclaw/README.md) for full details.

## File Contracts

| File | Purpose | Who Writes |
|------|---------|-----------|
| `goal.md` | What to achieve | User / agent at init |
| `progress.md` | What's been tried and learned | Agent each iteration |
| `results.json` | Metrics, scores, decisions | ResearchLite |
| `config.yaml` | Budget and tuning params | User at init |
| `evaluation/scorer.py` | How to measure success | User (or use default) |

## Example Use Cases

| Use Case | What the Agent Does | What the Scorer Measures |
|----------|--------------------|-----------------------|
| Code optimization | Refactors a function | Execution time, test pass rate |
| Prompt refinement | Rewrites a system prompt | Accuracy on test set |
| Research synthesis | Gathers sources, writes report | Citation count, coverage, depth |
| Strategy planning | Develops an architecture doc | Completeness, risk coverage |

See [`examples/`](examples/) for working examples of each.

## Python API

```python
from researchlite import run_iteration, load_config, read_goal

config = load_config(working_dir)
result = run_iteration(working_dir, iteration=1, config=config)
print(result["decision"])  # "keep" or "revert"
```

## Documentation

- [Loop Protocol](docs/PROTOCOL.md) — The full iteration lifecycle (for agents)
- [File Formats](docs/FILE_FORMATS.md) — Detailed specs for all state files
- [Evaluation Guide](docs/EVALUATION_GUIDE.md) — How to write custom scorers
- [Integration Guide](docs/INTEGRATION_GUIDE.md) — How to connect your agent

## Contributing

```bash
git clone https://github.com/hudsonturansky/ResearchLite.git
cd ResearchLite
pip install -e ".[dev]"
pytest tests/ -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full guidelines.

## License

MIT — see [LICENSE](LICENSE).
