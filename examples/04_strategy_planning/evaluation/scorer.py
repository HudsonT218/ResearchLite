"""Scorer for strategy planning: measures completeness, risk coverage, and actionability.

Looks for a plan.md (or architecture.md) in the working directory and
evaluates it for structural completeness, risk analysis depth, and
actionability of the plan.
"""

import os
import re


def evaluate(working_dir, goal_file):
    """Evaluate a strategy planning task.

    Metrics:
        completeness_score: 0-1, based on required sections and word count
        risk_coverage_score: 0-1, based on risk analysis depth
        actionability_score: 0-1, based on timeline/phases and concrete steps

    Args:
        working_dir: Path to the working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict of metric names to float scores.
    """
    # Check for plan.md or architecture.md
    plan_path = os.path.join(working_dir, "plan.md")
    if not os.path.isfile(plan_path):
        plan_path = os.path.join(working_dir, "architecture.md")
    if not os.path.isfile(plan_path):
        return {
            "completeness_score": 0.0,
            "risk_coverage_score": 0.0,
            "actionability_score": 0.0,
        }

    try:
        with open(plan_path) as f:
            doc = f.read()
    except OSError:
        return {"completeness_score": 0.0, "risk_coverage_score": 0.0, "actionability_score": 0.0}

    doc_lower = doc.lower()
    word_count = len(doc.split())

    # Completeness: check for expected sections and content depth
    expected_topics = [
        "overview",
        "architecture",
        "component",
        "api",
        "data",
        "security",
        "deployment",
        "monitoring",
        "cost",
        "timeline",
    ]
    topics_found = sum(1 for t in expected_topics if t in doc_lower)
    topic_ratio = topics_found / len(expected_topics)

    # Section count (headings)
    section_count = len(re.findall(r"^##\s+", doc, re.MULTILINE))
    section_score = min(1.0, section_count / 6.0)

    # Word count target: 2000 words
    depth_score = min(1.0, word_count / 2000.0)

    completeness_score = (topic_ratio * 0.4 + section_score * 0.3 + depth_score * 0.3)

    # Risk coverage: look for risk-related content
    risk_keywords = [
        "risk", "mitigation", "failure", "fallback", "trade-off", "tradeoff",
        "limitation", "constraint", "bottleneck", "single point of failure",
    ]
    risk_mentions = sum(1 for kw in risk_keywords if kw in doc_lower)

    # Check for structured risk section
    has_risk_section = bool(re.search(r"##.*risk", doc_lower))
    has_mitigation = "mitigation" in doc_lower or "mitigate" in doc_lower

    risk_coverage_score = min(1.0, risk_mentions / 8.0)
    if has_risk_section:
        risk_coverage_score = min(1.0, risk_coverage_score + 0.2)
    if has_mitigation:
        risk_coverage_score = min(1.0, risk_coverage_score + 0.1)

    # Actionability: concrete steps, timelines, and specifics
    actionability_score = 0.0

    # Phases or timeline
    if any(kw in doc_lower for kw in ["phase 1", "phase 2", "timeline", "milestone", "week 1", "sprint"]):
        actionability_score += 0.3

    # Concrete tech references
    tech_keywords = [
        "aws", "gcp", "azure", "docker", "kubernetes", "postgres", "redis",
        "kafka", "rabbitmq", "nginx", "terraform", "github actions",
    ]
    tech_found = sum(1 for t in tech_keywords if t in doc_lower)
    actionability_score += min(0.3, tech_found * 0.06)

    # Numbered steps or task lists
    step_patterns = len(re.findall(r"^\s*\d+\.\s", doc, re.MULTILINE))
    checkbox_patterns = len(re.findall(r"^\s*-\s*\[", doc, re.MULTILINE))
    actionability_score += min(0.2, (step_patterns + checkbox_patterns) * 0.02)

    # Diagrams or code blocks
    if "```" in doc or "mermaid" in doc_lower:
        actionability_score += 0.2

    actionability_score = min(1.0, actionability_score)

    return {
        "completeness_score": round(completeness_score, 4),
        "risk_coverage_score": round(risk_coverage_score, 4),
        "actionability_score": round(actionability_score, 4),
    }
