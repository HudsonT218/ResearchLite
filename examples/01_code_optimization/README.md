# Example 01: Code Optimization

Optimize a naive recursive Fibonacci implementation for speed.

## What This Demonstrates
- Using ResearchLite to iteratively optimize code performance
- A concrete scorer that measures execution time and correctness
- Keep-or-revert decisions based on measured metrics

## How to Run

1. Create a `target.py` in this directory with a naive `fibonacci(n)` function
2. Run `researchlite run --working-dir .` to evaluate
3. Let your agent modify `target.py` and re-run to see improvement

## Scorer

The scorer (`evaluation/scorer.py`) measures:
- **speed:** How close to the 0.1s target for fibonacci(35)
- **correctness:** Whether the output matches the expected value (9227465)
- **no_external_deps:** Penalizes use of external imports
