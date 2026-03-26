# Contributing to AgentForge

Thank you for your interest in contributing to AgentForge! This document provides guidelines and instructions for contributing.

## Getting Started

### Prerequisites

- Python 3.12 or higher
- Docker and Docker Compose (for running services locally)
- Git

### Setting Up the Development Environment

1. **Clone the repository:**

   ```bash
   git clone <repository-url>
   cd agent-forge
   ```

2. **Create a virtual environment:**

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   pip install ruff mypy pytest
   ```

4. **Copy the environment file:**

   ```bash
   cp .env.example .env
   ```

5. **Run the application:**

   ```bash
   docker-compose up
   ```

## Coding Standards

- **Linting**: We use [Ruff](https://docs.astral.sh/ruff/) for linting. Run `ruff check .` before committing.
- **Type Checking**: We use [mypy](https://mypy-lang.org/) for static type analysis. Run `mypy .` to check types.
- **Testing**: We use [pytest](https://pytest.org/) for testing. Run `pytest` to execute the test suite.
- **Code Style**: Follow PEP 8 conventions. Ruff enforces most of these automatically.
- **Type Hints**: All new functions and methods must include type annotations.
- **Docstrings**: Use Google-style docstrings for all public modules, classes, and functions.

## Pull Request Process

1. **Create a branch** from `main` with a descriptive name:
   - `feature/add-new-tool`
   - `fix/memory-leak-in-executor`
   - `docs/update-agent-api`

2. **Make your changes** following the coding standards above.

3. **Write tests** for any new functionality or bug fixes.

4. **Run the full CI checks locally:**

   ```bash
   ruff check .
   mypy .
   pytest
   ```

5. **Commit your changes** with clear, descriptive commit messages.

6. **Open a pull request** against `main` and fill out the PR template completely.

7. **Address review feedback** promptly. All PRs require at least one approving review before merging.

## Issue Guidelines

- **Search first**: Before opening a new issue, check if a similar issue already exists.
- **Use templates**: Use the provided issue templates for bug reports and feature requests.
- **Be specific**: Include as much detail as possible, especially for bug reports (steps to reproduce, environment details, error messages).
- **One issue per report**: Keep each issue focused on a single bug or feature request.

## Code of Conduct

Be respectful and constructive in all interactions. We are committed to providing a welcoming and inclusive experience for everyone.
