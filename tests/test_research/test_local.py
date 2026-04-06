"""Tests for researchlite.research.providers.local — local file search."""

from pathlib import Path

import pytest

from researchlite.research.providers.local import LocalFileProvider


class TestLocalFileProviderAvailability:
    def test_is_available_with_valid_dir(self, tmp_path):
        (tmp_path / "test.md").write_text("some content")
        provider = LocalFileProvider(tmp_path)
        assert provider.is_available() is True

    def test_is_available_with_empty_dir(self, tmp_path):
        provider = LocalFileProvider(tmp_path)
        assert provider.is_available() is False

    def test_is_available_with_nonexistent_dir(self, tmp_path):
        provider = LocalFileProvider(tmp_path / "nonexistent")
        assert provider.is_available() is False

    def test_is_available_with_only_unsupported_files(self, tmp_path):
        (tmp_path / "image.png").write_bytes(b"\x89PNG\r\n")
        provider = LocalFileProvider(tmp_path)
        assert provider.is_available() is False


class TestLocalFileProviderName:
    def test_name(self, tmp_path):
        provider = LocalFileProvider(tmp_path)
        assert provider.name == "local_files"


class TestLocalFileProviderSearch:
    def test_search_finds_matching_file(self, tmp_path):
        (tmp_path / "guide.md").write_text(
            "# Transformer Attention\n\nOptimizing attention mechanisms for speed."
        )
        (tmp_path / "unrelated.txt").write_text("This file is about cooking recipes.")

        provider = LocalFileProvider(tmp_path)
        results = provider.search("attention transformer")

        assert len(results) >= 1
        assert any("guide.md" in r.title for r in results)

    def test_relevance_scoring(self, tmp_path):
        (tmp_path / "high.md").write_text(
            "Python optimization best practices for python performance tuning"
        )
        (tmp_path / "low.md").write_text(
            "This document mentions python once"
        )

        provider = LocalFileProvider(tmp_path)
        results = provider.search("python optimization performance")

        # The file with more keyword matches should score higher
        assert len(results) >= 2
        high_result = [r for r in results if "high.md" in r.title][0]
        low_result = [r for r in results if "low.md" in r.title][0]
        assert high_result.relevance_score > low_result.relevance_score

    def test_file_type_filtering(self, tmp_path):
        (tmp_path / "doc.md").write_text("keyword match here")
        (tmp_path / "binary.exe").write_bytes(b"\x00keyword\x00")
        (tmp_path / "image.png").write_bytes(b"\x89PNGkeyword")

        provider = LocalFileProvider(tmp_path)
        results = provider.search("keyword")

        # Only .md should be found
        assert len(results) == 1
        assert "doc.md" in results[0].title

    def test_recursive_search(self, tmp_path):
        subdir = tmp_path / "sub" / "deep"
        subdir.mkdir(parents=True)
        (subdir / "nested.txt").write_text("target keyword deep in directory")

        provider = LocalFileProvider(tmp_path)
        results = provider.search("target keyword")

        assert len(results) == 1
        assert "nested.txt" in results[0].title

    def test_empty_query_returns_empty(self, tmp_path):
        (tmp_path / "doc.md").write_text("content")
        provider = LocalFileProvider(tmp_path)
        assert provider.search("") == []
        assert provider.search("   ") == []

    def test_no_matches_returns_empty(self, tmp_path):
        (tmp_path / "doc.md").write_text("some content about cooking")
        provider = LocalFileProvider(tmp_path)
        results = provider.search("quantum entanglement")
        assert results == []

    def test_max_results_respected(self, tmp_path):
        for i in range(20):
            (tmp_path / "file{}.txt".format(i)).write_text("target keyword content")

        provider = LocalFileProvider(tmp_path)
        results = provider.search("target keyword", max_results=5)
        assert len(results) <= 5

    def test_binary_files_skipped_gracefully(self, tmp_path):
        (tmp_path / "good.txt").write_text("keyword match")
        (tmp_path / "bad.txt").write_bytes(b"\x00\x01\x02keyword\x03\x04")

        provider = LocalFileProvider(tmp_path)
        # Should not crash
        results = provider.search("keyword")
        assert len(results) >= 1

    def test_supported_extensions(self, tmp_path):
        extensions = [".txt", ".md", ".py", ".json", ".yaml", ".yml", ".rst", ".html"]
        for ext in extensions:
            (tmp_path / "file{}".format(ext)).write_text("searchable keyword")

        provider = LocalFileProvider(tmp_path)
        results = provider.search("searchable keyword", max_results=20)
        assert len(results) == len(extensions)

    def test_snippet_contains_context(self, tmp_path):
        content = "prefix text " * 50 + "TARGET_KEYWORD" + " suffix text" * 50
        (tmp_path / "doc.txt").write_text(content)

        provider = LocalFileProvider(tmp_path)
        results = provider.search("target_keyword")

        assert len(results) == 1
        assert "TARGET_KEYWORD" in results[0].snippet or "target_keyword" in results[0].snippet.lower()

    def test_metadata_contains_provider(self, tmp_path):
        (tmp_path / "doc.md").write_text("keyword")
        provider = LocalFileProvider(tmp_path)
        results = provider.search("keyword")
        assert results[0].metadata["provider"] == "local_files"

    def test_max_files_cap(self, tmp_path):
        """Test that the provider handles many files without crashing."""
        # We don't create 1000+ files in a test, but we verify the logic works
        # with a reasonable number
        for i in range(50):
            (tmp_path / "file{}.txt".format(i)).write_text("keyword {}".format(i))

        provider = LocalFileProvider(tmp_path)
        results = provider.search("keyword", max_results=10)
        assert len(results) <= 10
