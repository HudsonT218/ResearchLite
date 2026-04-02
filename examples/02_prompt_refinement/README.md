# Example 02: Prompt Refinement

Improve an LLM system prompt for sentiment classification accuracy.

## What This Demonstrates
- Using ResearchLite to iteratively refine prompts
- Scoring based on accuracy, consistency, and token efficiency
- How an agent can test and improve a prompt without changing the evaluation data

## How to Run

1. Create a `prompt.txt` with your initial system prompt
2. Create a `test_data.json` with labeled test examples
3. Run your prompt against the test data and save results to `eval_results.json`
4. Run `researchlite run --working-dir .` to evaluate

## Scorer

The scorer (`evaluation/scorer.py`) measures:
- **accuracy:** Fraction of correct sentiment predictions
- **consistency:** Whether the model produces stable outputs
- **token_efficiency:** Penalizes verbose responses (target: under 50 tokens average)
