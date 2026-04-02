"""Scorer for prompt refinement: measures prompt length, structure, and specificity.

Looks for a prompt.txt in the working directory and evaluates it using
heuristic checks. In production, you would test the prompt against an
actual LLM and measure accuracy — this scorer demonstrates the pattern
using static analysis only.
"""

import os
import re


def evaluate(working_dir, goal_file):
    """Evaluate a prompt refinement task.

    Metrics:
        length_score: 0-1, penalizes prompts that are too short or too long
        structure_score: 0-1, checks for key structural elements
        specificity_score: 0-1, checks for concrete instructions vs vague language

    Args:
        working_dir: Path to the working directory.
        goal_file: Path to goal.md.

    Returns:
        Dict of metric names to float scores.
    """
    prompt_path = os.path.join(working_dir, "prompt.txt")

    if not os.path.isfile(prompt_path):
        return {
            "length_score": 0.0,
            "structure_score": 0.0,
            "specificity_score": 0.0,
        }

    try:
        with open(prompt_path) as f:
            prompt = f.read()
    except OSError:
        return {"length_score": 0.0, "structure_score": 0.0, "specificity_score": 0.0}

    # Length score: ideal range is 100-1000 characters
    # Too short = not enough instruction, too long = wasted tokens
    char_count = len(prompt.strip())
    if char_count == 0:
        length_score = 0.0
    elif char_count < 50:
        length_score = char_count / 50.0 * 0.5
    elif 100 <= char_count <= 1000:
        length_score = 1.0
    elif char_count < 100:
        length_score = 0.5 + (char_count - 50) / 100.0
    else:
        # Gradually penalize very long prompts
        length_score = max(0.3, 1.0 - (char_count - 1000) / 5000.0)

    # Structure score: check for key prompt engineering elements
    prompt_lower = prompt.lower()
    elements_found = 0
    total_elements = 5

    # Role/persona definition
    if any(kw in prompt_lower for kw in ["you are", "act as", "role:", "persona"]):
        elements_found += 1

    # Task description
    if any(kw in prompt_lower for kw in ["task:", "your job", "you will", "classify", "analyze", "generate"]):
        elements_found += 1

    # Output format specification
    if any(kw in prompt_lower for kw in ["format:", "respond with", "output:", "return", "answer with"]):
        elements_found += 1

    # Examples or constraints
    if any(kw in prompt_lower for kw in ["example:", "for instance", "such as", "e.g.", "constraint"]):
        elements_found += 1

    # Clear delimiters or sections
    if any(marker in prompt for marker in ["---", "##", "```", "###"]):
        elements_found += 1

    structure_score = elements_found / total_elements

    # Specificity score: penalize vague language, reward concrete instructions
    vague_phrases = ["do your best", "try to", "if possible", "maybe", "sort of", "kind of", "etc"]
    specific_phrases = ["must", "always", "never", "exactly", "required", "format:", "step 1", "step 2"]

    vague_count = sum(1 for phrase in vague_phrases if phrase in prompt_lower)
    specific_count = sum(1 for phrase in specific_phrases if phrase in prompt_lower)

    # Start at 0.5, add for specific language, subtract for vague
    specificity_score = 0.5
    specificity_score += min(0.5, specific_count * 0.1)
    specificity_score -= min(0.4, vague_count * 0.1)
    specificity_score = max(0.0, min(1.0, specificity_score))

    return {
        "length_score": round(length_score, 4),
        "structure_score": round(structure_score, 4),
        "specificity_score": round(specificity_score, 4),
    }
