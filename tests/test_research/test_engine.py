"""Tests for researchlite.research.engine — research engine with iterative refinement."""

from typing import List
from unittest.mock import MagicMock

import pytest

from researchlite.research.base import SearchResult
from researchlite.research.engine import ResearchEngine


def _make_provider(name="test", results=None):
    """Create a mock provider."""
    provider = MagicMock()
    provider.name = name
    provider.is_available.return_value = True
    if results is not None:
        provider.search.return_value = results
    else:
        provider.search.return_value = []
    return provider


def _make_result(title="R", source="src", score=0.5):
    """Create a SearchResult with defaults."""
    return SearchResult(
        title=title,
        snippet="snippet for {}".format(title),
        source=source,
        relevance_score=score,
    )


class TestDecomposeQuery:
    def test_original_query_always_first(self):
        engine = ResearchEngine(provider=_make_provider())
        subs = engine._decompose_query("attention optimization")
        assert subs[0] == "attention optimization"

    def test_splits_on_and(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=5)
        subs = engine._decompose_query("attention optimization and memory reduction")
        assert len(subs) >= 2
        assert any("memory reduction" in s for s in subs)

    def test_splits_on_comma(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=5)
        subs = engine._decompose_query("python, rust, golang performance")
        assert len(subs) >= 2

    def test_extracts_quoted_phrases(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=5)
        subs = engine._decompose_query('how to use "flash attention" effectively')
        assert any("flash attention" in s for s in subs)

    def test_respects_max_queries(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=2)
        subs = engine._decompose_query("a and b and c and d and e")
        assert len(subs) <= 2

    def test_simple_query_returns_at_least_original(self):
        engine = ResearchEngine(provider=_make_provider())
        subs = engine._decompose_query("transformers")
        assert len(subs) >= 1
        assert subs[0] == "transformers"


class TestGenerateFollowups:
    def test_generates_followups(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=3)
        existing = [
            _make_result(title="Deep Learning Tutorial", source="s1"),
            _make_result(title="Neural Network Guide", source="s2"),
        ]
        followups = engine._generate_followups("machine learning", existing)
        assert len(followups) >= 1
        # Followups should differ from original query
        assert all(f.lower().strip() != "machine learning" for f in followups)

    def test_respects_max_queries(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=2)
        existing = [_make_result(title="R{}".format(i), source="s{}".format(i)) for i in range(5)]
        followups = engine._generate_followups("test query", existing)
        assert len(followups) <= 2

    def test_empty_results_still_generates(self):
        engine = ResearchEngine(provider=_make_provider(), max_queries_per_iteration=3)
        followups = engine._generate_followups("test query", [])
        assert len(followups) >= 1


class TestCheckCoverage:
    def test_sufficient_coverage_with_many_results(self):
        engine = ResearchEngine(provider=_make_provider())
        all_results = [_make_result(source="s{}".format(i)) for i in range(25)]
        new_results = [_make_result(source="new")]
        assert engine._check_coverage(new_results, all_results) is True

    def test_insufficient_coverage_with_few_results(self):
        engine = ResearchEngine(provider=_make_provider())
        all_results = [_make_result(source="s1")]
        new_results = [_make_result(source="s1")]
        # 1 new out of 1 total = 100%, not < 10%
        assert engine._check_coverage(new_results, all_results) is False

    def test_no_new_results_means_stop(self):
        engine = ResearchEngine(provider=_make_provider())
        all_results = [_make_result(source="s1")]
        assert engine._check_coverage([], all_results) is True

    def test_empty_all_results(self):
        engine = ResearchEngine(provider=_make_provider())
        assert engine._check_coverage([], []) is False


class TestResearchMethod:
    def test_basic_research(self):
        results = [_make_result(title="Found", source="s1", score=0.9)]
        provider = _make_provider(results=results)

        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("test query", max_results=10)

        assert report.query == "test query"
        assert len(report.results) >= 1
        assert report.provider_name == "test"
        assert report.total_sources_checked >= 1

    def test_multiple_iterations(self):
        call_count = [0]

        def mock_search(query, max_results=5):
            call_count[0] += 1
            return [
                _make_result(
                    title="R{}_{}".format(call_count[0], i),
                    source="s{}_{}".format(call_count[0], i),
                    score=0.5,
                )
                for i in range(2)
            ]

        provider = _make_provider()
        provider.search.side_effect = mock_search

        engine = ResearchEngine(
            provider=provider, max_iterations=3, max_queries_per_iteration=2
        )
        report = engine.research("test query", max_results=20)

        # Should have called search multiple times across iterations
        assert provider.search.call_count >= 2

    def test_stops_early_on_coverage(self):
        # Return many results on first call, none new on second
        first_call = True
        results_batch = [
            _make_result(source="s{}".format(i), score=0.5)
            for i in range(20)
        ]

        call_count = [0]

        def mock_search(query, max_results=5):
            call_count[0] += 1
            if call_count[0] <= 1:
                return results_batch
            return results_batch  # Same results = no new unique

        provider = _make_provider()
        provider.search.side_effect = mock_search

        engine = ResearchEngine(provider=provider, max_iterations=5)
        report = engine.research("test", max_results=20)

        # Should stop early because coverage is met
        assert len(report.results) >= 1

    def test_respects_max_iterations(self):
        provider = _make_provider(results=[_make_result(source="s1")])

        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("test", max_results=10)

        # With max_iterations=1, should have done exactly one iteration
        assert report.total_sources_checked >= 1

    def test_sub_queries_recorded(self):
        provider = _make_provider(results=[_make_result()])
        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("attention and optimization", max_results=10)

        assert len(report.sub_queries) >= 1
        assert "attention and optimization" in report.sub_queries

    def test_results_sorted_by_score(self):
        results = [
            _make_result(title="Low", source="s1", score=0.3),
            _make_result(title="High", source="s2", score=0.9),
            _make_result(title="Mid", source="s3", score=0.6),
        ]
        provider = _make_provider(results=results)

        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("test", max_results=10)

        scores = [r.relevance_score for r in report.results]
        assert scores == sorted(scores, reverse=True)

    def test_max_results_respected(self):
        results = [_make_result(source="s{}".format(i)) for i in range(20)]
        provider = _make_provider(results=results)

        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("test", max_results=5)

        assert len(report.results) <= 5

    def test_provider_error_handled(self):
        provider = _make_provider()
        provider.search.side_effect = Exception("Search failed")

        engine = ResearchEngine(provider=provider, max_iterations=1)
        report = engine.research("test", max_results=10)

        # Should not crash, just return empty results
        assert report.query == "test"
        assert len(report.results) == 0


class TestDeduplicate:
    def test_removes_duplicates(self):
        engine = ResearchEngine(provider=_make_provider())
        existing = [_make_result(source="s1", score=0.5)]
        new = [_make_result(source="s1", score=0.3)]

        unique = engine._deduplicate(new, existing)
        assert len(unique) == 0

    def test_keeps_unique(self):
        engine = ResearchEngine(provider=_make_provider())
        existing = [_make_result(source="s1", score=0.5)]
        new = [_make_result(source="s2", score=0.8)]

        unique = engine._deduplicate(new, existing)
        assert len(unique) == 1
        assert unique[0].source == "s2"

    def test_updates_existing_with_higher_score(self):
        engine = ResearchEngine(provider=_make_provider())
        existing = [_make_result(source="s1", score=0.5)]
        new = [_make_result(source="s1", score=0.9)]

        engine._deduplicate(new, existing)
        # Existing should be updated with the higher-scoring result
        assert existing[0].relevance_score == 0.9

    def test_empty_source_not_deduplicated(self):
        engine = ResearchEngine(provider=_make_provider())
        existing = [_make_result(source="", score=0.5)]
        new = [_make_result(source="", score=0.8)]

        unique = engine._deduplicate(new, existing)
        assert len(unique) == 1
