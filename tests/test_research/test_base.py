"""Tests for researchlite.research.base — dataclasses and protocol."""

from typing import List

import pytest

from researchlite.research.base import (
    ResearchProvider,
    ResearchReport,
    SearchResult,
)


class TestSearchResult:
    def test_creation(self):
        result = SearchResult(
            title="Test Title",
            snippet="Test snippet text",
            source="https://example.com",
            relevance_score=0.95,
        )
        assert result.title == "Test Title"
        assert result.snippet == "Test snippet text"
        assert result.source == "https://example.com"
        assert result.relevance_score == 0.95
        assert result.metadata == {}

    def test_creation_with_metadata(self):
        result = SearchResult(
            title="Test",
            snippet="Snippet",
            source="source",
            relevance_score=0.5,
            metadata={"provider": "test", "extra": 42},
        )
        assert result.metadata["provider"] == "test"
        assert result.metadata["extra"] == 42

    def test_default_metadata_is_independent(self):
        r1 = SearchResult(title="A", snippet="", source="", relevance_score=0.0)
        r2 = SearchResult(title="B", snippet="", source="", relevance_score=0.0)
        r1.metadata["key"] = "value"
        assert "key" not in r2.metadata


class TestResearchReport:
    def test_creation(self):
        results = [
            SearchResult(
                title="Result 1",
                snippet="Snippet 1",
                source="src1",
                relevance_score=0.9,
            ),
        ]
        report = ResearchReport(
            query="test query",
            results=results,
            total_sources_checked=10,
            provider_name="test_provider",
        )
        assert report.query == "test query"
        assert len(report.results) == 1
        assert report.total_sources_checked == 10
        assert report.provider_name == "test_provider"
        assert report.sub_queries == []
        assert report.summary == ""

    def test_creation_with_optional_fields(self):
        report = ResearchReport(
            query="test",
            results=[],
            total_sources_checked=0,
            provider_name="test",
            sub_queries=["sub1", "sub2"],
            summary="A summary",
        )
        assert report.sub_queries == ["sub1", "sub2"]
        assert report.summary == "A summary"


class _MockProvider:
    """A minimal provider that satisfies the ResearchProvider protocol."""

    @property
    def name(self) -> str:
        return "mock"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        return [
            SearchResult(
                title="Mock Result",
                snippet="Mock snippet for: {}".format(query),
                source="mock://source",
                relevance_score=1.0,
            )
        ]

    def is_available(self) -> bool:
        return True


class TestResearchProviderProtocol:
    def test_mock_satisfies_protocol(self):
        provider = _MockProvider()
        assert isinstance(provider, ResearchProvider)

    def test_mock_search(self):
        provider = _MockProvider()
        results = provider.search("test query")
        assert len(results) == 1
        assert results[0].title == "Mock Result"

    def test_mock_is_available(self):
        provider = _MockProvider()
        assert provider.is_available() is True

    def test_mock_name(self):
        provider = _MockProvider()
        assert provider.name == "mock"
