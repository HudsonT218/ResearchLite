# Research Guide

How to configure and use ResearchLite's research providers.

## Why Agents Need Research Tools

Many agents (especially simple ones or agents on frameworks without built-in tools) can't search the web or read documentation. ResearchLite's research providers fill that gap, giving any agent the ability to look things up during the improvement loop.

Without research, your agent can only work with what it already knows. With research, it can discover new techniques, find relevant examples, and make better-informed decisions.

## Quick Setup

```bash
# Interactive setup (recommended for first time)
researchlite setup --working-dir ./my-loop

# Or non-interactive
researchlite setup --working-dir ./my-loop --non-interactive --provider duckduckgo --depth standard
```

## Available Providers

### DuckDuckGo (Recommended Default)

Free web search with no API key required. Works immediately after installation.

```bash
pip install researchlite[research]
```

- **Cost:** Free
- **Quality:** Good for general queries
- **Rate limits:** Occasional throttling on heavy use
- **Best for:** General web research, finding tutorials and documentation

### Local File Search

Searches a local folder of documents using keyword matching. Pure Python, no external dependencies.

- **Cost:** Free
- **Quality:** Depends on your document collection
- **Supported files:** `.txt`, `.md`, `.py`, `.json`, `.yaml`, `.yml`, `.rst`, `.html`
- **Best for:** Codebases, internal documentation, curated knowledge bases

```yaml
# config.yaml
research:
  provider: local
  local_dir: /path/to/docs
```

### Tavily

AI-optimized web search designed for agent use. Higher quality results but requires an API key.

```bash
pip install researchlite[tavily]
```

Get a free API key at [tavily.com](https://tavily.com).

- **Cost:** Free tier available (1000 searches/month)
- **Quality:** Best results, optimized for AI agents
- **Best for:** Production use, when result quality matters most

### Composite (All Available)

Uses every installed provider together, merges results, and deduplicates. This is the default when `provider: auto` is set.

## Research Depth and Cost Tiers

Research depth controls how many iterations the research engine runs when looking things up.

| Tier | Iterations | Searches | Speed | Quality |
|------|-----------|----------|-------|---------|
| Economy (Light) | 1 | ~2 | Fastest | Basic |
| Standard | 2 | ~6 | Balanced | Good |
| Quality (Deep) | 3 | ~15 | Slowest | Best |

Configure via setup or directly in `config.yaml`:

```yaml
research:
  max_iterations: 2
  max_queries_per_iteration: 3
cost:
  tier: standard
```

## The Research Engine

When you run `researchlite research "query"`, the engine does more than a single search:

1. **Decompose** the query into sub-queries (split on "and"/"or", extract quoted phrases)
2. **Search** each sub-query via the configured provider(s)
3. **Collect** and deduplicate results
4. **Check coverage** — if new results add less than 10% unique sources, stop
5. **Generate follow-ups** from gaps in existing results
6. **Repeat** for `max_iterations`

This mini-ReAct loop finds more relevant results than a single search, especially for complex queries.

## CLI Usage

```bash
# Basic search
researchlite research "efficient attention mechanisms" --working-dir ./my-loop

# JSON output for parsing
researchlite research "query" --working-dir ./my-loop --format json

# Skip refinement (single pass)
researchlite research "query" --working-dir ./my-loop --no-refine

# Force a specific provider
researchlite research "query" --working-dir ./my-loop --provider local
```

## Writing Custom Research Providers

Implement the `ResearchProvider` protocol:

```python
from researchlite.research.base import ResearchProvider, SearchResult
from typing import List

class MyAPIProvider:
    """Custom provider that searches a proprietary API."""

    @property
    def name(self) -> str:
        return "my_api"

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        # Call your API here
        raw_results = my_api_client.search(query, limit=max_results)

        return [
            SearchResult(
                title=r["title"],
                snippet=r["summary"],
                source=r["url"],
                relevance_score=r.get("score", 0.5),
                metadata={"provider": self.name},
            )
            for r in raw_results
        ]

    def is_available(self) -> bool:
        # Check if API client is configured
        return my_api_client is not None
```

Use it with the `CompositeProvider` to combine with built-in providers:

```python
from researchlite.research.providers.composite import CompositeProvider
from researchlite.research.providers.ddg import DuckDuckGoProvider

provider = CompositeProvider([MyAPIProvider(), DuckDuckGoProvider()])
results = provider.search("my query")
```

## Configuration Reference

```yaml
research:
  provider: auto          # auto, duckduckgo, local, tavily, none
  local_dir: ""           # Path for local file search
  tavily_api_key: ""      # Tavily API key (or set TAVILY_API_KEY env var)
  max_iterations: 2       # Research iterations per query
  max_queries_per_iteration: 3  # Searches per iteration

cost:
  tier: standard          # economy, standard, quality
```
