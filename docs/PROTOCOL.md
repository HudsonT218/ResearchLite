# ResearchLite Loop Protocol

This document describes the iteration protocol that agents follow when using ResearchLite. Read this before your first loop.

## Overview

ResearchLite is a process tool, not an inference tool. You (the agent) bring the brain. ResearchLite provides:
- **Structured iteration** — a clear lifecycle for each attempt
- **Externalized memory** — learnings stored in files, not your context window
- **Objective evaluation** — scorers that measure your work
- **Keep-or-revert logic** — bad attempts get rolled back automatically

## The 7-Step Iteration Lifecycle

Each iteration follows this sequence:

### 1. Read State
Read `goal.md`, `progress.md`, and `results.json` to understand:
- What you're trying to achieve
- What you've already tried
- What worked and what didn't
- What constraints you've discovered

### 2. Plan
Based on your reading, decide what to try next. Consider:
- What approach hasn't been tried yet?
- What did the last iteration's feedback suggest?
- How much budget remains?
- Should you explore (try something new) or exploit (refine what works)?

### 2.5. Research (Optional)
If your agent doesn't have its own research tools, use ResearchLite's built-in providers:

```bash
researchlite research "how to optimize attention" --working-dir <path> --format json
```

Research results can inform your plan and generate hypotheses. You can also register hypotheses for future iterations:

```bash
researchlite hypothesize --working-dir <path> --title "Use sliding window attention" --impact 0.3
```

Use `researchlite suggest` to get the highest-priority pending hypothesis.

### 3. Work
Execute your plan. This is where YOUR intelligence matters — ResearchLite doesn't do this part. Write code, do research, refine a prompt, design a system — whatever the goal requires.

**Rule: One change per iteration.** Don't stack multiple changes. If you do, you won't know which one helped or hurt.

If testing a specific hypothesis, pass its ID: `researchlite run --hypothesis HYP-001`

### 4. Evaluate
Run `researchlite run --working-dir <path>`. This executes the scorer against your working directory and returns metrics.

### 4.5. Critic Validation
After scoring, the **critic hook** validates the results before the keep/revert decision. Built-in checks detect:

- **Suspicious jumps:** Improvement much larger than the historical average
- **Oscillation:** Scores alternating up-down-up-down
- **Unbalanced metrics:** One metric driving the score while others decline
- **Score ceiling:** Diminishing returns above 0.95

The critic can force a **revert** if it detects a likely fluke (but it never forces a keep). You can write custom critic scripts in `evaluation/critic.py`.

### 5. Decide
ResearchLite compares your score to the previous best and decides: **keep** or **revert**.

- **Keep:** Your change improved things. The new state becomes the baseline.
- **Revert:** Your change made things worse (or the critic flagged it). The working directory rolls back to the last kept state.

During the exploration phase (first ~70% of budget), the threshold is lenient. During exploitation (last ~30%), only clear improvements are kept.

### 6. Reflect
Write what you learned to `progress.md` before starting the next iteration. Include:
- What you tried
- Whether it was kept or reverted
- What you learned (constraints, insights, dead ends)

This is critical. You may not remember this iteration later. Your future self reads `progress.md`.

### 7. Save
ResearchLite updates `results.json` with the iteration data. If configured, it also saves a backup of reverted states to `.loop/backups/`.

## Budget Management

Three budgets constrain your loop:

| Budget | Default | What It Limits |
|--------|---------|---------------|
| `time_minutes` | 30 | Wall-clock time from first iteration |
| `compute_calls` | 50 | Total API/shell calls (you track this) |
| `iterations` | 10 | Number of loop iterations |

The loop stops when **any** budget is exhausted. Check `researchlite status` to see remaining budget.

### Exploration vs Exploitation

The `exploration_budget_fraction` (default: 0.7) divides your budget into two phases:
- **Exploration (first 70%):** Try different approaches. The keep threshold is lenient.
- **Exploitation (last 30%):** Refine the best approach. Only clear improvements are kept.

## When to Stop

Stop iterating when any of these are true:
1. **Goal met:** All success criteria in `goal.md` are satisfied
2. **Budget exhausted:** Any budget limit is reached
3. **Plateau detected:** Scores haven't improved in the last N iterations (default: 3)
4. **Diminishing returns:** You're making tiny improvements that aren't worth the budget

When you stop, run `researchlite report` to generate a summary.

## Common Mistakes

1. **Not reading progress.md before each iteration.** You'll repeat failed approaches.
2. **Stacking multiple changes in one iteration.** You won't know what helped.
3. **Ignoring reverts.** A revert means your last change was net-negative. Understand why.
4. **Not updating progress.md after each iteration.** Your future context won't have this info.
5. **Spending all budget exploring.** Switch to refining your best approach in the last 30%.
6. **Fighting the scorer.** If the scorer says your change was bad, trust the data. If you disagree with the scorer, modify it — don't ignore it.

## Tips

- Read the scorer to understand what's being measured. Optimize for the metrics.
- When reverted, read the metrics diff to understand exactly which metric regressed.
- If you're stuck, try a fundamentally different approach rather than tweaking the same one.
- Use `progress.md` as a thinking scratchpad. Write freely — it's for you.
- Check `researchlite status` before starting work to know your budget situation.

## Hypothesis Lifecycle

Hypotheses progress through these statuses:

```
pending → in_progress → tested_promising
                      → tested_neutral
                      → tested_dead
                      → tested_error
```

- **pending:** Registered but not yet tried
- **in_progress:** Currently being tested in an iteration
- **tested_promising:** Score improved significantly (delta > 0.01)
- **tested_neutral:** No meaningful change (|delta| <= 0.01)
- **tested_dead:** Score declined significantly (delta < -0.01)

Use `researchlite backlog` to see all hypotheses and their statuses.

## File Quick Reference

| File | Purpose | Who Writes It |
|------|---------|--------------|
| `goal.md` | What to achieve | User / agent at init |
| `progress.md` | What's been tried and learned | Agent each iteration |
| `results.json` | Metrics, scores, decisions | ResearchLite |
| `hypotheses.json` | Hypothesis backlog | ResearchLite |
| `config.yaml` | Budget and tuning parameters | User / setup |
| `evaluation/scorer.py` | How to measure success | User or default |
| `evaluation/critic.py` | Custom validation checks | User (optional) |
