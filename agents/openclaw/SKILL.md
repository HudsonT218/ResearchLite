---
name: researchlite
description: >
  A structured research and improvement loop. Use this when you need to
  iteratively research a topic, optimize code, refine prompts, or improve
  any work product through measured evaluation and keep-or-revert logic.
---

# ResearchLite Loop Protocol

The agent does the thinking. ResearchLite provides the process: structured
iteration, externalized memory, objective evaluation, and keep-or-revert logic.

## Tools Available

| Tool | Purpose |
|------|---------|
| `researchlite_init` | Set up a new loop directory |
| `researchlite_run` | Evaluate one iteration (returns JSON with decision) |
| `researchlite_status` | Check progress and budget |
| `researchlite_revert` | Roll back to best state |
| `researchlite_report` | Generate summary report |

## Iteration Lifecycle

Repeat until budget is exhausted or goal is met:

1. **Read state** — Open `goal.md`, `progress.md`, and `results.json`
2. **Plan** — Based on learnings, decide what to try next
3. **Work** — Execute your plan (write code, research, refine, etc.)
4. **Evaluate** — Call `researchlite_run` with the working directory
5. **Parse result** — Check `decision` ("keep" or "revert") and `reasoning`
6. **Reflect** — Write learnings to `progress.md`
7. **Continue** — Go to step 1

## Phase 1: Initialize

```
researchlite_init(working_dir="/path/to/loop", goal="Your objective here")
```

This creates: `goal.md`, `progress.md`, `results.json`, `config.yaml`,
and `evaluation/scorer.py`.

## Phase 2: Iterate

```
result = researchlite_run(working_dir="/path/to/loop")
# result.decision = "keep" or "revert"
# result.current_score = 0.75
# result.reasoning = "Iteration 2: KEEP. Score improved..."
```

After each iteration, update `progress.md` with what you tried and learned.
This is your externalized memory — you may not remember this iteration later.

## Phase 3: Report

```
researchlite_report(working_dir="/path/to/loop", format="markdown")
```

## Rules

1. **Never ignore a revert.** Read the metrics to understand why it regressed.
2. **Write learnings to progress.md** before each new iteration.
3. **Respect budgets.** Call `researchlite_status` to check remaining budget.
4. **One change per iteration.** Multiple changes obscure what helped.
5. **Read before writing.** Always read state files before making changes.

## Budget Management

The loop has three budget limits (configurable in `config.yaml`):
- `time_minutes` — wall-clock time (default: 30)
- `compute_calls` — max iterations (default: 50)
- `iterations` — max loop iterations (default: 10)

The first ~70% of budget is **exploration** (try different approaches).
The last ~30% is **exploitation** (refine the best approach).

## When to Stop

- All success criteria met
- Budget exhausted (check `budget_status.exhausted` in run result)
- Plateau detected (same score for 3+ iterations)
- `researchlite_status` recommendation says to stop

## File Reference

| File | Purpose | Who Writes |
|------|---------|-----------|
| `goal.md` | What to achieve | Agent at init |
| `progress.md` | What's been tried and learned | Agent each iteration |
| `results.json` | Metrics, scores, decisions | ResearchLite |
| `config.yaml` | Budget and tuning params | User at init |
| `evaluation/scorer.py` | How to measure success | User or default |

## Error Handling

- If `researchlite_run` returns an error in metrics, check the scorer
- If evaluation times out, simplify the scorer or increase timeout
- If budget is exhausted, call `researchlite_report` and present results
