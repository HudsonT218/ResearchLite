# Example 04: Strategy Planning

Develop an architecture plan for a real-time notification system.

## What This Demonstrates
- Using ResearchLite for iterative design and planning work
- A scorer that checks for structural completeness of a document
- How an agent can progressively improve an architecture plan

## How to Run

1. Write an initial `architecture.md` with your system design
2. Run `researchlite run --working-dir .` to evaluate
3. Let your agent expand and refine the plan based on scores

## Scorer

The scorer (`evaluation/scorer.py`) measures:
- **completeness:** Coverage of required components (API, queue, delivery, storage, preferences)
- **channel_coverage:** Number of notification channels addressed (target: 3)
- **risk_coverage:** Depth of risk analysis and mitigations
- **feasibility:** References to concrete technologies and services
- **depth:** Word count relative to 2000-word target
