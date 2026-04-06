"""Tests for researchlite.research.providers.ddg — DuckDuckGo provider."""

from unittest.mock import MagicMock, patch

import pytest

from researchlite.research.providers.ddg import DuckDuckGoProvider


class TestDuckDuckGoProviderAvailability:
    def test_is_available_when_installed(self):
        provider = DuckDuckGoProvider()
        with patch.dict("sys.modules", {"duckduckgo_search": MagicMock()}):
            assert provider.is_available() is True

    def test_is_available_when_not_installed(self):
        provider = DuckDuckGoProvider()
        with patch.dict("sys.modules", {"duckduckgo_search": None}):
            # When the module is set to None in sys.modules, import raises ImportError
            import sys
            original = sys.modules.get("duckduckgo_search")
            sys.modules["duckduckgo_search"] = None
            try:
                assert provider.is_available() is False
            finally:
                if original is not None:
                    sys.modules["duckduckgo_search"] = original
                else:
                    sys.modules.pop("duckduckgo_search", None)


class TestDuckDuckGoProviderName:
    def test_name(self):
        provider = DuckDuckGoProvider()
        assert provider.name == "duckduckgo"


class TestDuckDuckGoProviderSearch:
    def test_search_returns_results(self):
        provider = DuckDuckGoProvider()

        mock_ddgs_instance = MagicMock()
        mock_ddgs_instance.text.return_value = [
            {"title": "Result 1", "body": "Snippet 1", "href": "https://example.com/1"},
            {"title": "Result 2", "body": "Snippet 2", "href": "https://example.com/2"},
            {"title": "Result 3", "body": "Snippet 3", "href": "https://example.com/3"},
        ]

        mock_ddgs_class = MagicMock(return_value=mock_ddgs_instance)
        mock_module = MagicMock()
        mock_module.DDGS = mock_ddgs_class

        with patch.dict("sys.modules", {"duckduckgo_search": mock_module}):
            with patch("researchlite.research.providers.ddg.DuckDuckGoProvider.is_available", return_value=True):
                results = provider.search("test query", max_results=3)

        assert len(results) == 3
        assert results[0].title == "Result 1"
        assert results[0].snippet == "Snippet 1"
        assert results[0].source == "https://example.com/1"

    def test_relevance_score_decay(self):
        provider = DuckDuckGoProvider()

        mock_ddgs_instance = MagicMock()
        mock_ddgs_instance.text.return_value = [
            {"title": "R{}".format(i), "body": "S{}".format(i), "href": "https://example.com/{}".format(i)}
            for i in range(10)
        ]

        mock_ddgs_class = MagicMock(return_value=mock_ddgs_instance)
        mock_module = MagicMock()
        mock_module.DDGS = mock_ddgs_class

        with patch.dict("sys.modules", {"duckduckgo_search": mock_module}):
            with patch("researchlite.research.providers.ddg.DuckDuckGoProvider.is_available", return_value=True):
                results = provider.search("test", max_results=10)

        assert results[0].relevance_score == 1.0
        assert results[1].relevance_score == 0.9
        assert results[2].relevance_score == 0.8
        # Score floors at 0.3
        assert results[-1].relevance_score == 0.3

    def test_empty_query_returns_empty(self):
        provider = DuckDuckGoProvider()
        assert provider.search("") == []
        assert provider.search("   ") == []

    def test_network_error_returns_error_result(self):
        provider = DuckDuckGoProvider()

        mock_module = MagicMock()
        mock_ddgs_instance = MagicMock()
        mock_ddgs_instance.text.side_effect = Exception("Network timeout")
        mock_module.DDGS.return_value = mock_ddgs_instance

        with patch.dict("sys.modules", {"duckduckgo_search": mock_module}):
            with patch("researchlite.research.providers.ddg.DuckDuckGoProvider.is_available", return_value=True):
                results = provider.search("test query")

        assert len(results) == 1
        assert results[0].title == "Search Error"
        assert "Network timeout" in results[0].snippet
        assert results[0].relevance_score == 0.0
        assert "error" in results[0].metadata

    def test_search_when_not_available_returns_empty(self):
        provider = DuckDuckGoProvider()
        with patch.object(provider, "is_available", return_value=False):
            results = provider.search("test query")
        assert results == []

    def test_metadata_contains_provider(self):
        provider = DuckDuckGoProvider()

        mock_ddgs_instance = MagicMock()
        mock_ddgs_instance.text.return_value = [
            {"title": "R1", "body": "S1", "href": "https://example.com/1"},
        ]

        mock_ddgs_class = MagicMock(return_value=mock_ddgs_instance)
        mock_module = MagicMock()
        mock_module.DDGS = mock_ddgs_class

        with patch.dict("sys.modules", {"duckduckgo_search": mock_module}):
            with patch("researchlite.research.providers.ddg.DuckDuckGoProvider.is_available", return_value=True):
                results = provider.search("test")

        assert results[0].metadata["provider"] == "duckduckgo"
