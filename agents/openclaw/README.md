# ResearchLite OpenClaw Plugin

First-class OpenClaw integration for ResearchLite — a research and improvement loop for AI agents.

## Prerequisites

- Python 3.9+ with `researchlite` installed: `pip install researchlite`
- OpenClaw installed and configured

## Installation

### Via OpenClaw plugin registry

```bash
openclaw plugins install @researchlite/openclaw-plugin
```

### Manual installation

```bash
cd agents/openclaw
npm install
npm run build
```

Then add to your `openclaw.json`:

```json
{
  "plugins": ["./agents/openclaw/dist/index.js"]
}
```

### Install the skill (optional but recommended)

The skill teaches your agent the ResearchLite protocol:

```bash
mkdir -p ~/.openclaw/workspace/skills/researchlite
cp agents/openclaw/SKILL.md ~/.openclaw/workspace/skills/researchlite/SKILL.md
```

## Tools Provided

Once installed, five tools are available to your OpenClaw agent:

| Tool | Description |
|------|-------------|
| `researchlite_init` | Initialize a new loop with goal, config, and scorer |
| `researchlite_run` | Run one evaluation iteration (returns JSON decision) |
| `researchlite_status` | Check iteration count, best score, budget usage |
| `researchlite_revert` | Roll back to the last "keep" state |
| `researchlite_report` | Generate a summary report of all iterations |

## Quick Usage

Your agent can use the tools directly:

```
Agent: I need to optimize this function. Let me set up a ResearchLite loop.

→ researchlite_init(working_dir="/tmp/optimize", goal="Reduce execution time by 50%")
→ [makes changes to the code]
→ researchlite_run(working_dir="/tmp/optimize")
→ {"decision": "keep", "current_score": 0.65, "reasoning": "..."}
→ [makes more changes]
→ researchlite_run(working_dir="/tmp/optimize")
→ {"decision": "revert", "current_score": 0.40, "reasoning": "..."}
→ [reads progress.md, tries different approach]
→ researchlite_report(working_dir="/tmp/optimize")
```

## How It Works

The plugin shells out to the `researchlite` Python CLI. Each tool maps to a CLI command:

- `researchlite_init` → `python -m researchlite init`
- `researchlite_run` → `python -m researchlite run`
- `researchlite_status` → `python -m researchlite status --format json`
- `researchlite_revert` → `python -m researchlite revert`
- `researchlite_report` → `python -m researchlite report`

## More Information

- [Loop Protocol](../../docs/PROTOCOL.md) — Full iteration lifecycle
- [Evaluation Guide](../../docs/EVALUATION_GUIDE.md) — Writing custom scorers
- [File Formats](../../docs/FILE_FORMATS.md) — State file specifications
