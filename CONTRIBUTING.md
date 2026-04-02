# Contributing to ResearchLite

Thanks for your interest in contributing!

## Setup

```bash
git clone https://github.com/hudsonturansky/ResearchLite.git
cd ResearchLite
pip install -e ".[dev]"
```

## Running Tests

```bash
pytest tests/ -v
```

## Linting

```bash
ruff check researchlite/
ruff format researchlite/
```

## Submitting Changes

1. Fork the repository
2. Create a feature branch: `git checkout -b my-feature`
3. Make your changes with clear commit messages
4. Add tests for new functionality
5. Ensure all tests pass: `pytest tests/ -v`
6. Ensure linting passes: `ruff check researchlite/`
7. Open a pull request against `main`

## Guidelines

- Keep the core dependency-free (stdlib + pyyaml only)
- Use type hints on all public functions
- Write docstrings for all public functions
- Follow the existing code style
- One feature per PR

## Reporting Issues

Open an issue on GitHub with a clear description, steps to reproduce, and expected vs actual behavior.
