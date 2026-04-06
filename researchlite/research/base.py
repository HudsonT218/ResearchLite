"""Base interface for research providers."""

from dataclasses import dataclass, field
from typing import List, Protocol, runtime_checkable


@dataclass
class SearchResult:
    """A single search result from a research provider."""

    title: str
    snippet: str
    source: str
    relevance_score: float
    metadata: dict = field(default_factory=dict)


@dataclass
class ResearchReport:
    """Structured output from a research query."""

    query: str
    results: List[SearchResult]
    total_sources_checked: int
    provider_name: str
    sub_queries: List[str] = field(default_factory=list)
    summary: str = ""


@runtime_checkable
class ResearchProvider(Protocol):
    """Protocol that all research providers must implement."""

    @property
    def name(self) -> str:
        """Human-readable provider name."""
        ...

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Run a search query and return results.

        Args:
            query: The search query string.
            max_results: Maximum number of results to return.

        Returns:
            List of SearchResult objects, sorted by relevance_score descending.
        """
        ...

    def is_available(self) -> bool:
        """Check if this provider is properly configured and ready to use.

        Returns:
            True if the provider can accept search queries.
        """
        ...
