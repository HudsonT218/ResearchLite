"""Scorer for research synthesis: measures thoroughness, structure, and citation quality.

Looks for a report.md in the working directory and evaluates it using
text analysis heuristics. Measures word count, section structure, and
citation/source references.
"""

import os
import re


def evaluate(working_dir, goal_file):
    """Evaluate a research synthesis task.

    Metrics:
        thoroughness_score: 0-1, based on word count (target: 2500 words)
        structure_score: 0-1, based on heading count and organization
        citation_score: 0-1, based on number of references/links cited

    Args:
        working_dir: Path to the working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict of metric names to float scores.
    """
    report_path = os.path.join(working_dir, "report.md")

    if not os.path.isfile(report_path):
        return {
            "thoroughness_score": 0.0,
            "structure_score": 0.0,
            "citation_score": 0.0,
        }

    try:
        with open(report_path) as f:
            report = f.read()
    except OSError:
        return {"thoroughness_score": 0.0, "structure_score": 0.0, "citation_score": 0.0}

    # Thoroughness: word count relative to 2500-word target
    words = report.split()
    word_count = len(words)
    thoroughness_score = min(1.0, word_count / 2500.0)

    # Structure: count meaningful headings (## and ###)
    h2_count = len(re.findall(r"^##\s+\S", report, re.MULTILINE))
    h3_count = len(re.findall(r"^###\s+\S", report, re.MULTILINE))
    heading_count = h2_count + h3_count

    # Good structure: 4-10 sections with subsections
    if heading_count == 0:
        structure_score = 0.1
    elif heading_count < 4:
        structure_score = 0.3 + heading_count * 0.1
    elif heading_count <= 10:
        structure_score = 1.0
    else:
        # Slight penalty for too many sections (fragmented)
        structure_score = max(0.7, 1.0 - (heading_count - 10) * 0.03)

    # Bonus for having subsections (##/### hierarchy)
    if h2_count > 0 and h3_count > 0:
        structure_score = min(1.0, structure_score + 0.1)

    # Citations: count footnotes [^n], reference links [n], and URLs
    footnotes = set(re.findall(r"\[\^\d+\]", report))
    ref_links = set(re.findall(r"\[(\d+)\]", report))
    urls = set(re.findall(r"https?://[^\s\)>]+", report))
    source_count = len(footnotes) + len(ref_links) + len(urls)

    # Target: 10 distinct sources
    citation_score = min(1.0, source_count / 10.0)

    return {
        "thoroughness_score": round(thoroughness_score, 4),
        "structure_score": round(structure_score, 4),
        "citation_score": round(citation_score, 4),
    }
