# Example 03: Research Synthesis

Produce a well-sourced research report on a technical topic.

## What This Demonstrates
- Using ResearchLite for iterative research and writing
- A scorer that evaluates report quality without needing domain expertise
- How an agent can progressively improve a document's coverage and depth

## How to Run

1. Write an initial `report.md` with your research
2. Run `researchlite run --working-dir .` to evaluate
3. Let your agent improve the report based on scores and re-run

## Scorer

The scorer (`evaluation/scorer.py`) measures:
- **source_count:** Number of distinct sources referenced (target: 10)
- **citation_coverage:** Fraction of paragraphs with citations
- **topic_coverage:** Number of section headings (target: 6 subtopics)
- **depth:** Word count relative to 2500-word target
