"""High-quality web search via Tavily API. Requires API key."""

import logging
import os
from typing import List, Optional

from researchlite.research.base import SearchResult

logger = logging.getLogger(__name__)


class TavilyProvider:
    """High-quality web search via Tavily API. Requires API key."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        """Initialize with an API key.

        Args:
            api_key: Tavily API key. Falls back to TAVILY_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("TAVILY_API_KEY", "")

    @property
    def name(self) -> str:
        """Human-readable provider name."""
        return "tavily"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Run a search query via Tavily and return results.

        Args:
            query: The search query string.
            max_results: Maximum number of results to return.

        Returns:
            List of SearchResult objects, sorted by relevance_score descending.
        """
        if not query or not query.strip():
            return []

        if not self.is_available():
            return []

        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=self.api_key)
            response = client.search(query, max_results=max_results)
        except Exception as exc:
            logger.warning("Tavily search error: %s", exc)
            return [
                SearchResult(
                    title="Search Error",
                    snippet="Tavily search failed: {}".format(str(exc)),
                    source="",
                    relevance_score=0.0,
                    metadata={"error": str(exc), "provider": self.name},
                )
            ]

        results = []
        raw_results = response.get("results", [])
        for item in raw_results:
            score = item.get("score", 0.5)
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    snippet=item.get("content", ""),
                    source=item.get("url", ""),
                    relevance_score=float(score),
                    metadata={"provider": self.name},
                )
            )

        # Sort by relevance descending
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results

    def is_available(self) -> bool:
        """Check if Tavily is configured and the library is installed.

        Returns:
            True if the library is importable and an API key is set.
        """
        if not self.api_key:
            return False
        try:
            import tavily  # noqa: F401

            return True
        except ImportError:
            return False
