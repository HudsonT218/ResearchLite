"""Tests for researchlite.research.providers.composite — composite provider."""

from typing import List
from unittest.mock import MagicMock

import pytest

from researchlite.research.base import SearchResult
from researchlite.research.providers.composite import CompositeProvider


def _make_provider(name, available=True, results=None, raises=False):
    """Create a mock provider with configurable behavior."""
    provider = MagicMock()
    provider.name = name
    provider.is_available.return_value = available

    if raises:
        provider.search.side_effect = Exception("Provider {} crashed".format(name))
    elif results is not None:
        provider.search.return_value = results
    else:
        provider.search.return_value = []

    return provider


class TestCompositeProviderName:
    def test_name_reflects_available_providers(self):
        p1 = _make_provider("alpha", available=True)
        p2 = _make_provider("beta", available=False)
        p3 = _make_provider("gamma", available=True)

        composite = CompositeProvider([p1, p2, p3])
        assert composite.name == "composite(alpha, gamma)"

    def test_name_with_no_available(self):
        p1 = _make_provider("alpha", available=False)
        composite = CompositeProvider([p1])
        assert composite.name == "composite()"

    def test_name_empty_providers(self):
        composite = CompositeProvider([])
        assert composite.name == "composite()"


class TestCompositeProviderAvailability:
    def test_available_when_some_providers_available(self):
        p1 = _make_provider("a", available=False)
        p2 = _make_provider("b", available=True)
        composite = CompositeProvider([p1, p2])
        assert composite.is_available() is True

    def test_not_available_when_none_available(self):
        p1 = _make_provider("a", available=False)
        p2 = _make_provider("b", available=False)
        composite = CompositeProvider([p1, p2])
        assert composite.is_available() is False

    def test_not_available_when_empty(self):
        composite = CompositeProvider([])
        assert composite.is_available() is False


class TestCompositeProviderSearch:
    def test_merges_results_from_multiple_providers(self):
        r1 = SearchResult(title="From A", snippet="s1", source="src1", relevance_score=0.9)
        r2 = SearchResult(title="From B", snippet="s2", source="src2", relevance_score=0.8)

        p1 = _make_provider("a", results=[r1])
        p2 = _make_provider("b", results=[r2])

        composite = CompositeProvider([p1, p2])
        results = composite.search("test query", max_results=10)

        assert len(results) == 2
        # Should be sorted by score
        assert results[0].relevance_score == 0.9
        assert results[1].relevance_score == 0.8

    def test_deduplication_keeps_higher_score(self):
        r1 = SearchResult(title="From A", snippet="s1", source="https://same.com", relevance_score=0.7)
        r2 = SearchResult(title="From B", snippet="s2", source="https://same.com", relevance_score=0.9)

        p1 = _make_provider("a", results=[r1])
        p2 = _make_provider("b", results=[r2])

        composite = CompositeProvider([p1, p2])
        results = composite.search("test", max_results=10)

        assert len(results) == 1
        assert results[0].relevance_score == 0.9
        assert results[0].title == "From B"

    def test_failed_provider_doesnt_crash(self):
        r1 = SearchResult(title="OK", snippet="s", source="src", relevance_score=0.8)
        p1 = _make_provider("good", results=[r1])
        p2 = _make_provider("bad", raises=True)

        composite = CompositeProvider([p1, p2])
        results = composite.search("test", max_results=10)

        assert len(results) == 1
        assert results[0].title == "OK"

    def test_unavailable_provider_skipped(self):
        r1 = SearchResult(title="A", snippet="s", source="src", relevance_score=0.5)
        p1 = _make_provider("avail", available=True, results=[r1])
        p2 = _make_provider("unavail", available=False, results=[
            SearchResult(title="B", snippet="s", source="src2", relevance_score=0.9)
        ])

        composite = CompositeProvider([p1, p2])
        results = composite.search("test", max_results=10)

        assert len(results) == 1
        assert results[0].title == "A"
        # The unavailable provider should not have been called
        p2.search.assert_not_called()

    def test_max_results_respected(self):
        results_list = [
            SearchResult(
                title="R{}".format(i),
                snippet="s{}".format(i),
                source="src{}".format(i),
                relevance_score=1.0 - i * 0.1,
            )
            for i in range(10)
        ]

        p1 = _make_provider("big", results=results_list)
        composite = CompositeProvider([p1])
        results = composite.search("test", max_results=3)

        assert len(results) == 3

    def test_results_sorted_by_relevance(self):
        r1 = SearchResult(title="Low", snippet="s", source="s1", relevance_score=0.3)
        r2 = SearchResult(title="High", snippet="s", source="s2", relevance_score=0.9)
        r3 = SearchResult(title="Mid", snippet="s", source="s3", relevance_score=0.6)

        p1 = _make_provider("p", results=[r1, r2, r3])
        composite = CompositeProvider([p1])
        results = composite.search("test", max_results=10)

        assert results[0].relevance_score == 0.9
        assert results[1].relevance_score == 0.6
        assert results[2].relevance_score == 0.3

    def test_metadata_provider_tag(self):
        r1 = SearchResult(title="R", snippet="s", source="src", relevance_score=0.5, metadata={})
        p1 = _make_provider("tagged", results=[r1])

        composite = CompositeProvider([p1])
        results = composite.search("test", max_results=10)

        assert results[0].metadata.get("provider") == "tagged"

    def test_empty_source_results_not_deduplicated(self):
        r1 = SearchResult(title="A", snippet="s1", source="", relevance_score=0.9)
        r2 = SearchResult(title="B", snippet="s2", source="", relevance_score=0.8)

        p1 = _make_provider("p", results=[r1, r2])
        composite = CompositeProvider([p1])
        results = composite.search("test", max_results=10)

        assert len(results) == 2
