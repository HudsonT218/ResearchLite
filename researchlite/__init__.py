"""
ResearchLite — A general-purpose research and improvement loop for AI agents.

The agent brings the brain. This tool brings the process.
"""

__version__ = "0.1.0"

from researchlite.config import LoopConfig, load_config
from researchlite.contracts import read_goal, read_progress, read_results
from researchlite.loop import (
    generate_report,
    get_loop_status,
    revert_to_best,
    run_iteration,
)
