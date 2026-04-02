# File Format Specifications

Detailed specs for the four files that make up ResearchLite's shared state.

## goal.md

The goal file defines what the loop is trying to achieve. Written once at initialization and rarely modified during the loop.

### Structure

```markdown
# Goal: <title>

**Objective:** <one clear sentence>

**Success Criteria:**
- <measurable criterion 1>
- <measurable criterion 2>

**Context & Background:**
<paragraphs of context>

**Constraints:**
- Time limit: <duration>
- Compute budget: <count>
- Working directory: <path>
- Tools available: <list>

**Initial Hypothesis:**
<agent fills this in on first iteration>

---

**Status:** <Not Started | In Progress | Completed | Failed>
**Created:** <ISO date>
**Last Updated:** <ISO date>
```

### Rules
- The title should be short and descriptive
- Success criteria must be measurable — the scorer uses these
- Status field is updated by the agent as the loop progresses
- Constraints section should match `config.yaml` values

---

## progress.md

The progress log is the agent's externalized memory. Updated by the agent after every iteration.

### Structure

```markdown
# Progress Log

## Summary
<1-2 sentence overview of where things stand>

---

## Key Constraints Discovered
<bulleted list of constraints learned during the loop>

## Techniques Tried
| Technique | Status | Impact |
|-----------|--------|--------|
| <name> | Kept/Reverted | <brief description> |

---

## Iteration N
**Action:** <what was done>
**Result:** <what happened>
**Score:** <float>
**Decision:** <KEEP or REVERT — reason>

---

**Last Iteration:** <N>
**Total Time Spent:** <minutes>
**Compute Used:** <count>
**Status:** <Not started | In progress | Completed>
```

### Rules
- Add a new `## Iteration N` section after each iteration
- Update the Summary after each iteration
- Update the Techniques Tried table — this prevents repeating failed approaches
- Key Constraints Discovered should capture non-obvious learnings
- Footer stats should be kept current

---

## results.json

The structured data store for all iteration metrics and decisions. Written by ResearchLite (not the agent directly).

### Schema

```json
{
  "goal_id": "string — kebab-case identifier",
  "created": "ISO 8601 timestamp",
  "last_updated": "ISO 8601 timestamp",
  "metadata": {
    "success_criteria": ["string array from goal.md"],
    "eval_script": "relative path to scorer",
    "eval_version": "string"
  },
  "iterations": [
    {
      "iteration": 1,
      "timestamp": "ISO 8601",
      "approach": "string — what was done",
      "metrics": {
        "metric_name": 0.85
      },
      "overall_score": 0.85,
      "decision": "keep | revert",
      "reasoning": "string — human-readable explanation",
      "notes": "optional string"
    }
  ],
  "summary": {
    "best_iteration": 2,
    "best_score": 0.92,
    "total_iterations": 5,
    "improvement_trajectory": "improving | plateau | declining | not_started",
    "budget_status": "string — human-readable budget summary",
    "recommendation": "string — what to do next"
  }
}
```

### Rules
- All metric values should be floats between 0.0 and 1.0
- `overall_score` is the weighted average of metrics
- `decision` is always `"keep"` or `"revert"`
- `improvement_trajectory` is derived from the score history
- `recommendation` is updated after each iteration
- Never manually edit this file — ResearchLite manages it

---

## config.yaml

Configuration for the loop's behavior. Set once at initialization.

### Schema

```yaml
budgets:
  time_minutes: int       # Wall-clock time limit (default: 30)
  compute_calls: int      # Max API/shell calls (default: 50)
  iterations: int         # Max loop iterations (default: 10)

evaluation:
  scorer_script: string   # Path to scorer (default: "evaluation/scorer.py")
  timeout_seconds: int    # Scorer timeout (default: 30)
  weights:                # Optional metric weights
    metric_name: float    # Should sum to 1.0

keep_revert:
  improvement_threshold: float  # Min improvement to keep (default: 0.01)
  exploration_budget_fraction: float  # Explore phase fraction (default: 0.7)
  plateau_window: int     # Flat iterations before plateau (default: 3)

state:
  save_backups: bool      # Save reverted states (default: true)
  git_commits: bool       # Auto-commit keeps (default: false)

logging:
  level: string           # debug, info, warning, error (default: info)
  format: string          # text or json (default: text)
```

### Rules
- All fields are optional — defaults are used for missing values
- `weights` must sum to 1.0 if provided; if omitted, equal weighting is used
- `exploration_budget_fraction` must be between 0.0 and 1.0
- `improvement_threshold` of 0.0 means any improvement is kept
