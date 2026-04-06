"""Combines multiple research providers and deduplicates results."""

import logging
from typing import List

from researchlite.research.base import ResearchProvider, SearchResult

logger = logging.getLogger(__name__)


class CompositeProvider:
    """Combines multiple providers and deduplicates results."""

    def __init__(self, providers: List[ResearchProvider]) -> None:
        """Initialize with a list of providers to query.

        Args:
            providers: List of ResearchProvider instances.
        """
        self.providers = providers

    @property
    def name(self) -> str:
        """Human-readable provider name reflecting available sub-providers."""
        available = [p.name for p in self.providers if p.is_available()]
        return "composite({})".format(", ".join(available))

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Query all available providers, merge, deduplicate, and sort results.

        Args:
            query: The search query string.
            max_results: Maximum number of results to return.

        Returns:
            Deduplicated list of SearchResult objects, sorted by relevance_score
            descending.
        """
        all_results = []  # type: List[SearchResult]

        for provider in self.providers:
            if not provider.is_available():
                continue

            try:
                results = provider.search(query, max_results=max_results)
                # Tag each result with its provider name
                for result in results:
                    if "provider" not in result.metadata:
                        result.metadata["provider"] = provider.name
                all_results.extend(results)
            except Exception as exc:
                logger.warning(
                    "Provider %s raised an exception: %s", provider.name, exc
                )
                continue

        # Deduplicate by source — keep the result with the higher score
        seen = {}  # type: dict
        for result in all_results:
            source = result.source
            if not source:
                # No source to deduplicate on — keep all such results
                seen[id(result)] = result
                continue

            if source in seen:
                if result.relevance_score > seen[source].relevance_score:
                    seen[source] = result
            else:
                seen[source] = result

        deduped = list(seen.values())
        deduped.sort(key=lambda r: r.relevance_score, reverse=True)

        return deduped[:max_results]

    def is_available(self) -> bool:
        """Check if at least one sub-provider is available.

        Returns:
            True if any provider is available.
        """
        return any(p.is_available() for p in self.providers)
