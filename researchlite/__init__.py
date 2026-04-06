"""
ResearchLite — A general-purpose research and improvement loop for AI agents.

The agent brings the brain. This tool brings the process.
"""

__version__ = "0.2.0"

from researchlite.config import LoopConfig, load_config
from researchlite.contracts import read_goal, read_progress, read_results
from researchlite.loop import (
    generate_report,
    get_loop_status,
    revert_to_best,
    run_iteration,
)
from researchlite.critic import CriticVerdict, run_critic
from researchlite.hypotheses import (
    get_next_hypothesis,
    mark_tested,
    read_hypotheses,
    write_hypothesis,
)
from researchlite.research import ResearchProvider, ResearchReport, SearchResult
