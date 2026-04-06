"""Research engine that orchestrates queries with iterative refinement."""

import logging
import re
import string
from typing import List, Set

from researchlite.research.base import ResearchProvider, ResearchReport, SearchResult

logger = logging.getLogger(__name__)


def _tokenize_simple(text: str) -> List[str]:
    """Tokenize text into lowercase words, stripping punctuation.

    Args:
        text: Input text.

    Returns:
        List of lowercase word strings.
    """
    translator = str.maketrans("", "", string.punctuation)
    return [w for w in text.lower().translate(translator).split() if len(w) > 1]


class ResearchEngine:
    """Orchestrates research queries with optional iterative refinement."""

    def __init__(
        self,
        provider: ResearchProvider,
        max_iterations: int = 2,
        max_queries_per_iteration: int = 3,
    ) -> None:
        """Initialize the research engine.

        Args:
            provider: The research provider to use for searches.
            max_iterations: Maximum number of search-refine iterations.
            max_queries_per_iteration: Maximum sub-queries per iteration.
        """
        self.provider = provider
        self.max_iterations = max_iterations
        self.max_queries_per_iteration = max_queries_per_iteration

    def research(self, query: str, max_results: int = 10) -> ResearchReport:
        """Run a full research cycle on a query.

        Decomposes the query, searches iteratively, and collects results
        until coverage is sufficient or max_iterations is reached.

        Args:
            query: The research query string.
            max_results: Maximum number of results to return.

        Returns:
            A ResearchReport with all collected results.
        """
        all_results = []  # type: List[SearchResult]
        all_sub_queries = []  # type: List[str]
        total_sources_checked = 0

        # Initial sub-queries from decomposition
        sub_queries = self._decompose_query(query)
        all_sub_queries.extend(sub_queries)

        for iteration in range(self.max_iterations):
            new_results = []  # type: List[SearchResult]

            for sub_query in sub_queries:
                try:
                    results = self.provider.search(
                        sub_query, max_results=max_results
                    )
                    new_results.extend(results)
                    total_sources_checked += len(results)
                except Exception as exc:
                    logger.warning(
                        "Search failed for sub-query '%s': %s", sub_query, exc
                    )

            # Deduplicate new results against existing
            new_unique = self._deduplicate(new_results, all_results)
            all_results.extend(new_unique)

            # Check if we have enough coverage to stop
            if self._check_coverage(new_unique, all_results):
                break

            # Don't generate follow-ups on the last iteration
            if iteration < self.max_iterations - 1:
                sub_queries = self._generate_followups(query, all_results)
                if sub_queries:
                    all_sub_queries.extend(sub_queries)
                else:
                    break

        # Final sort and trim
        all_results.sort(key=lambda r: r.relevance_score, reverse=True)
        all_results = all_results[:max_results]

        return ResearchReport(
            query=query,
            results=all_results,
            total_sources_checked=total_sources_checked,
            provider_name=self.provider.name,
            sub_queries=all_sub_queries,
            summary="",
        )

    def _decompose_query(self, query: str) -> List[str]:
        """Break a query into sub-queries using heuristics.

        Strategies:
        - Keep original query as first sub-query always
        - Split on 'and', 'or', commas for compound queries
        - Extract quoted phrases
        - Add "how to" / "what is" / "best practices" variants

        Args:
            query: The original query string.

        Returns:
            List of sub-query strings, at most max_queries_per_iteration.
        """
        sub_queries = [query]
        seen = {query.lower().strip()}

        def _add(q: str) -> None:
            normalized = q.lower().strip()
            if normalized and normalized not in seen and len(normalized) > 3:
                sub_queries.append(q.strip())
                seen.add(normalized)

        # Extract quoted phrases
        quoted = re.findall(r'"([^"]+)"', query)
        for phrase in quoted:
            _add(phrase)

        # Split on connectors
        parts = re.split(r"\b(?:and|or)\b|,", query, flags=re.IGNORECASE)
        for part in parts:
            part = part.strip()
            if part and part.lower() != query.lower():
                _add(part)

        # Add variants if we have room
        if len(sub_queries) < self.max_queries_per_iteration:
            # Remove common question prefixes for variant generation
            core = re.sub(
                r"^(?:how to|what is|what are|best practices for|explain)\s+",
                "",
                query,
                flags=re.IGNORECASE,
            ).strip()
            if core and core.lower() != query.lower():
                _add(core)

        return sub_queries[: self.max_queries_per_iteration]

    def _generate_followups(
        self, query: str, existing_results: List[SearchResult]
    ) -> List[str]:
        """Generate follow-up queries based on gaps in existing results.

        Strategies:
        - Extract key terms from result titles not in original query
        - Add specificity modifiers (tutorial, example, guide)
        - If few results, broaden; if many, narrow

        Args:
            query: The original query string.
            existing_results: Results collected so far.

        Returns:
            List of follow-up query strings, at most max_queries_per_iteration.
        """
        followups = []  # type: List[str]
        seen = {query.lower().strip()}

        def _add(q: str) -> None:
            normalized = q.lower().strip()
            if normalized and normalized not in seen and len(normalized) > 3:
                followups.append(q.strip())
                seen.add(normalized)

        query_tokens = set(_tokenize_simple(query))

        # Extract novel terms from result titles/snippets
        novel_terms = []  # type: List[str]
        stop_words = {
            "the", "is", "at", "which", "on", "in", "to", "for", "of",
            "and", "or", "with", "by", "from", "an", "as", "it", "be",
            "this", "that", "are", "was", "were", "been", "has", "have",
            "had", "do", "does", "did", "but", "not", "you", "we", "they",
            "can", "will", "just", "how", "what", "when", "where", "why",
        }

        for result in existing_results[:5]:
            title_tokens = _tokenize_simple(result.title)
            for token in title_tokens:
                if token not in query_tokens and token not in stop_words:
                    novel_terms.append(token)

        # Use novel terms to build refined queries
        if novel_terms:
            # Take the most common novel terms
            term_counts = {}  # type: dict
            for term in novel_terms:
                term_counts[term] = term_counts.get(term, 0) + 1
            sorted_terms = sorted(term_counts, key=term_counts.get, reverse=True)
            top_terms = sorted_terms[:3]
            refined = "{} {}".format(query, " ".join(top_terms))
            _add(refined)

        # Add specificity modifiers
        if len(existing_results) < 3:
            # Few results — broaden
            modifiers = ["tutorial", "guide", "overview"]
        else:
            # Enough results — narrow
            modifiers = ["example", "best practices", "implementation"]

        for mod in modifiers:
            _add("{} {}".format(query, mod))
            if len(followups) >= self.max_queries_per_iteration:
                break

        return followups[: self.max_queries_per_iteration]

    def _check_coverage(
        self, new_results: List[SearchResult], all_results: List[SearchResult]
    ) -> bool:
        """Check if we have sufficient coverage and should stop iterating.

        Stop conditions:
        - new_results adds < 10% unique sources compared to all_results
        - all_results already has many items

        Args:
            new_results: Results from the latest iteration (already deduplicated).
            all_results: All results collected so far (including new_results).

        Returns:
            True if coverage is sufficient and we should stop.
        """
        if not all_results:
            return False

        if len(all_results) >= 20:
            return True

        if not new_results:
            return True

        # Check if new results add less than 10% unique sources
        ratio = len(new_results) / max(len(all_results), 1)
        return ratio < 0.1

    def _deduplicate(
        self,
        new_results: List[SearchResult],
        existing_results: List[SearchResult],
    ) -> List[SearchResult]:
        """Remove results from new_results that share a source with existing_results.

        When a duplicate is found, keep the one with the higher score in
        existing_results (by updating it) and exclude from the returned list.

        Args:
            new_results: New results to check.
            existing_results: Previously collected results.

        Returns:
            List of results from new_results that are genuinely new.
        """
        existing_sources = {}  # type: dict
        for i, result in enumerate(existing_results):
            if result.source:
                existing_sources[result.source] = i

        seen_new = set()  # type: Set[str]
        unique = []  # type: List[SearchResult]
        for result in new_results:
            if not result.source:
                unique.append(result)
                continue

            if result.source in existing_sources:
                # Update existing if new score is higher
                idx = existing_sources[result.source]
                if result.relevance_score > existing_results[idx].relevance_score:
                    existing_results[idx] = result
            elif result.source in seen_new:
                # Already added from this batch — skip
                pass
            else:
                unique.append(result)
                seen_new.add(result.source)

        return unique
