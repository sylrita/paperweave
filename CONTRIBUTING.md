# Contributing to PaperWeave

## Ways to Contribute

Contributions can improve documentation, tests, import reliability, the local user experience, accessibility, and focused bug fixes. Keep proposals aligned with PaperWeave's local-first design and open an issue before beginning a large behavioral or architectural change.

## Development Setup

PaperWeave currently targets Ubuntu 24.04, Python 3.11 or newer, and Node.js 24 LTS with `npm`. From the repository root, install the development dependencies:

```bash
./scripts/setup.sh
```

Start the local development servers with:

```bash
./scripts/start.sh
```

## Before Opening a Pull Request

Run every required check from the repository root:

```bash
.venv/bin/python -m ruff check backend
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -q
npm test -- --run
npm run build
```

Update tests and public documentation when behavior changes. Keep each change focused, and review the diff for generated files or private data before committing.

## Pull Requests

Describe the problem, the approach, and the checks you ran. Call out user-visible behavior, data migrations, or privacy implications. Prefer small, reviewable commits and respond to review findings with follow-up commits when practical.

Do not assume a proposed feature is available until it is merged into the latest `master` revision.

## Privacy

Never commit `.env`, SQLite databases, imported papers, backup archives, or real private research notes. Use synthetic fixtures in tests and examples, and inspect screenshots and logs for paper contents, local paths, credentials, or other sensitive information before sharing them.
