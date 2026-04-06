"""Tests for researchlite.research.providers.tavily — Tavily provider."""

import sys
from unittest.mock import MagicMock, patch

import pytest

from researchlite.research.providers.tavily import TavilyProvider


class TestTavilyProviderAvailability:
    def test_is_available_with_key_and_library(self):
        provider = TavilyProvider(api_key="test-key")
        mock_module = MagicMock()
        with patch.dict("sys.modules", {"tavily": mock_module}):
            assert provider.is_available() is True

    def test_is_available_without_api_key(self):
        provider = TavilyProvider(api_key="")
        assert provider.is_available() is False

    def test_is_available_without_library(self):
        provider = TavilyProvider(api_key="test-key")
        original = sys.modules.get("tavily")
        sys.modules["tavily"] = None
        try:
            assert provider.is_available() is False
        finally:
            if original is not None:
                sys.modules["tavily"] = original
            else:
                sys.modules.pop("tavily", None)

    def test_reads_env_var(self):
        with patch.dict("os.environ", {"TAVILY_API_KEY": "env-key"}):
            provider = TavilyProvider()
            assert provider.api_key == "env-key"

    def test_explicit_key_overrides_env(self):
        with patch.dict("os.environ", {"TAVILY_API_KEY": "env-key"}):
            provider = TavilyProvider(api_key="explicit-key")
            assert provider.api_key == "explicit-key"


class TestTavilyProviderName:
    def test_name(self):
        provider = TavilyProvider(api_key="test")
        assert provider.name == "tavily"


class TestTavilyProviderSearch:
    def test_search_maps_results_correctly(self):
        provider = TavilyProvider(api_key="test-key")

        mock_client_instance = MagicMock()
        mock_client_instance.search.return_value = {
            "results": [
                {
                    "title": "Tavily Result 1",
                    "content": "Content from Tavily",
                    "url": "https://example.com/tavily1",
                    "score": 0.95,
                },
                {
                    "title": "Tavily Result 2",
                    "content": "More content",
                    "url": "https://example.com/tavily2",
                    "score": 0.80,
                },
            ]
        }

        mock_tavily_module = MagicMock()
        mock_tavily_module.TavilyClient.return_value = mock_client_instance

        with patch.dict("sys.modules", {"tavily": mock_tavily_module}):
            with patch.object(provider, "is_available", return_value=True):
                results = provider.search("test query", max_results=5)

        assert len(results) == 2
        assert results[0].title == "Tavily Result 1"
        assert results[0].snippet == "Content from Tavily"
        assert results[0].source == "https://example.com/tavily1"
        assert results[0].relevance_score == 0.95
        assert results[0].metadata["provider"] == "tavily"

    def test_results_sorted_by_relevance(self):
        provider = TavilyProvider(api_key="test-key")

        mock_client_instance = MagicMock()
        mock_client_instance.search.return_value = {
            "results": [
                {"title": "Low", "content": "c", "url": "u1", "score": 0.3},
                {"title": "High", "content": "c", "url": "u2", "score": 0.9},
                {"title": "Mid", "content": "c", "url": "u3", "score": 0.6},
            ]
        }

        mock_tavily_module = MagicMock()
        mock_tavily_module.TavilyClient.return_value = mock_client_instance

        with patch.dict("sys.modules", {"tavily": mock_tavily_module}):
            with patch.object(provider, "is_available", return_value=True):
                results = provider.search("test")

        assert results[0].relevance_score == 0.9
        assert results[1].relevance_score == 0.6
        assert results[2].relevance_score == 0.3

    def test_empty_query_returns_empty(self):
        provider = TavilyProvider(api_key="test-key")
        assert provider.search("") == []

    def test_api_error_returns_error_result(self):
        provider = TavilyProvider(api_key="bad-key")

        mock_tavily_module = MagicMock()
        mock_tavily_module.TavilyClient.return_value.search.side_effect = Exception(
            "Invalid API key"
        )

        with patch.dict("sys.modules", {"tavily": mock_tavily_module}):
            with patch.object(provider, "is_available", return_value=True):
                results = provider.search("test query")

        assert len(results) == 1
        assert results[0].title == "Search Error"
        assert "Invalid API key" in results[0].snippet
        assert results[0].relevance_score == 0.0

    def test_search_when_not_available(self):
        provider = TavilyProvider(api_key="")
        results = provider.search("test query")
        assert results == []
