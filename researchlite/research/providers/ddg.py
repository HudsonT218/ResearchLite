"""Web search via DuckDuckGo. Free, no API key required."""

import logging
from typing import List

from researchlite.research.base import SearchResult

logger = logging.getLogger(__name__)


class DuckDuckGoProvider:
    """Web search via DuckDuckGo. Free, no API key required."""

    @property
    def name(self) -> str:
        """Human-readable provider name."""
        return "duckduckgo"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Run a search query via DuckDuckGo and return results.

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
            from duckduckgo_search import DDGS

            raw_results = DDGS().text(query, max_results=max_results)
        except Exception as exc:
            logger.warning("DuckDuckGo search error: %s", exc)
            return [
                SearchResult(
                    title="Search Error",
                    snippet="DuckDuckGo search failed: {}".format(str(exc)),
                    source="",
                    relevance_score=0.0,
                    metadata={"error": str(exc), "provider": self.name},
                )
            ]

        results = []
        for i, item in enumerate(raw_results):
            score = max(1.0 - i * 0.1, 0.3)
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    snippet=item.get("body", ""),
                    source=item.get("href", ""),
                    relevance_score=score,
                    metadata={"provider": self.name},
                )
            )

        return results

    def is_available(self) -> bool:
        """Check if duckduckgo-search library is installed.

        Returns:
            True if the library is importable.
        """
        try:
            import duckduckgo_search  # noqa: F401

            return True
        except ImportError:
            return False
