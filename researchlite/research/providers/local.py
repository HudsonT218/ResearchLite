"""Search local files using keyword matching. No external dependencies."""

import logging
import re
from pathlib import Path
from typing import List, Set

from researchlite.research.base import SearchResult

logger = logging.getLogger(__name__)

# File extensions that are safe to read as text
SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".yaml", ".yml", ".rst", ".html",
}

# Maximum number of files to scan to prevent slowdowns on large directories
MAX_FILES_SCANNED = 1000


def _tokenize(text: str) -> List[str]:
    """Tokenize text into lowercase keywords, splitting on punctuation and whitespace.

    Underscores and hyphens are treated as word separators.

    Args:
        text: Input text to tokenize.

    Returns:
        List of lowercase keyword strings.
    """
    # Replace punctuation (including underscores/hyphens) with spaces, then split
    cleaned = re.sub(r"[^\w\s]|_", " ", text.lower())
    return [w for w in cleaned.split() if len(w) > 1]


def _extract_snippet(text: str, keywords: Set[str], context_chars: int = 200) -> str:
    """Extract a snippet around the first keyword match in text.

    Args:
        text: The full file text.
        keywords: Set of keywords to search for.
        context_chars: Number of characters of context to include around the match.

    Returns:
        A snippet string with surrounding context, or the first context_chars
        of the file if no keyword match is found.
    """
    text_lower = text.lower()
    best_pos = len(text)

    for kw in keywords:
        pos = text_lower.find(kw)
        if pos != -1 and pos < best_pos:
            best_pos = pos

    if best_pos == len(text):
        # No match found, return start of file
        return text[:context_chars].strip()

    start = max(0, best_pos - context_chars // 2)
    end = min(len(text), best_pos + context_chars // 2)
    snippet = text[start:end].strip()

    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."

    return snippet


class LocalFileProvider:
    """Search local files using keyword matching. No external dependencies."""

    def __init__(self, search_dir: Path) -> None:
        """Initialize with a directory to search.

        Args:
            search_dir: Path to the directory to search recursively.
        """
        self.search_dir = Path(search_dir)

    @property
    def name(self) -> str:
        """Human-readable provider name."""
        return "local_files"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        """Search local files for keyword matches.

        Uses simple keyword matching with position-weighted scoring.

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

        keywords = _tokenize(query)
        if not keywords:
            return []

        keyword_set = set(keywords)
        scored = []
        files_scanned = 0
        hit_limit = False

        for file_path in self.search_dir.rglob("*"):
            if files_scanned >= MAX_FILES_SCANNED:
                hit_limit = True
                break

            if not file_path.is_file():
                continue

            if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            files_scanned += 1

            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
            except (OSError, UnicodeDecodeError):
                continue

            content_lower = content.lower()
            matches = sum(1 for kw in keyword_set if kw in content_lower)
            if matches == 0:
                continue

            # Base score: fraction of keywords matched
            base_score = matches / len(keyword_set)

            # Bonus for matches in first 500 chars (title/header area)
            early_content = content_lower[:500]
            early_matches = sum(1 for kw in keyword_set if kw in early_content)
            early_bonus = early_matches / len(keyword_set) * 0.2

            score = min(base_score + early_bonus, 1.0)

            snippet = _extract_snippet(content, keyword_set)
            rel_path = str(file_path)
            try:
                rel_path = str(file_path.relative_to(self.search_dir))
            except ValueError:
                pass

            metadata = {"provider": self.name}
            if hit_limit:
                metadata["warning"] = (
                    "File scan limit ({}) reached; results may be incomplete".format(
                        MAX_FILES_SCANNED
                    )
                )

            scored.append(
                SearchResult(
                    title=rel_path,
                    snippet=snippet,
                    source=str(file_path),
                    relevance_score=round(score, 4),
                    metadata=metadata,
                )
            )

        # Sort by relevance descending
        scored.sort(key=lambda r: r.relevance_score, reverse=True)

        # Add warning to all results if limit was hit
        if hit_limit:
            for result in scored:
                result.metadata["warning"] = (
                    "File scan limit ({}) reached; results may be incomplete".format(
                        MAX_FILES_SCANNED
                    )
                )

        return scored[:max_results]

    def is_available(self) -> bool:
        """Check if the search directory exists and contains readable files.

        Returns:
            True if the directory exists and has at least one supported file.
        """
        if not self.search_dir.is_dir():
            return False

        for file_path in self.search_dir.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                return True

        return False
