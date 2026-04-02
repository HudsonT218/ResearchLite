# Goal: Improve Sentiment Classification Prompt

**Objective:** Refine a system prompt for an LLM-based sentiment classifier to achieve at least 90% accuracy on a 100-sample test set.

**Success Criteria:**
- Classification accuracy >= 90% on the test set
- Responses are consistent (same input produces same label 95%+ of the time)
- Average response uses fewer than 50 tokens

**Context & Background:**
We have a system prompt that instructs an LLM to classify customer reviews as "positive", "negative", or "neutral". Current accuracy is around 72%. The prompt is too vague and the model often confuses neutral reviews with positive ones. The test set is in `test_data.json`.

**Constraints:**
- Time limit: 20 minutes total
- Compute budget: 30 iterations max
- Working directory: this directory
- Tools available: python, bash
- Do not change the test data, only the prompt

**Initial Hypothesis:**
(To be filled by the agent on first iteration.)

---

**Status:** Not Started
**Created:** 2026-04-01
**Last Updated:** 2026-04-01
