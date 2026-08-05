# PaperWeave

PaperWeave is a local-first library for research papers, interpretations, notes, relationships, and portable backups.

## What PaperWeave Does

PaperWeave imports paper metadata and papers.cool Kimi interpretations, keeps personal reading notes, supports manual and AI-assisted paper relationships, and provides library backup export and import. Its library, search, and graph workbench are designed to run on your own machine.

## Architecture

- A React/Vite interface runs in the browser and talks to a local FastAPI service.
- FastAPI stores the library in SQLite and stores captured interpretation files below the local data directory.
- Paper records, notes, interpretations, and relation data remain in local data storage.
- Importing from papers.cool or arXiv requires network access. Optional AI relation analysis calls a local Ollama service.

No hosted database or graph service is required.

## Requirements

PaperWeave currently targets:

- Ubuntu 24.04
- Python 3.11 or newer, with `venv` support
- Node.js 24 LTS and `npm`

If Python virtual-environment support is missing, install it with:

```bash
sudo apt install python3 python3-venv python3-pip
```

Building a Debian package also requires `dpkg-deb` and `dpkg`.

## Quick Start

From the repository root, prepare the Python environment, Playwright Chromium, and frontend dependencies:

```bash
./scripts/setup.sh
```

Then start the local FastAPI and Vite development servers:

```bash
./scripts/start.sh
```

Open the URL printed by the start script, usually `http://127.0.0.1:5173/`. Press `Ctrl-C` in that terminal to stop both servers. The setup script creates `.env` from `.env.example` when `.env` does not already exist.

## Supported Imports

The import field accepts:

- an arXiv ID, with or without the `arxiv:` prefix
- an arXiv abstract or PDF URL
- a papers.cool single-paper URL
- a papers.cool search URL, using its first paper result

papers.cool interpretation capture and arXiv metadata lookup require network access.

## Configuration

Local development reads shell-compatible settings from `.env`. The example file contains these variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `PAPERWEAVE_AI_PROVIDER` | `ollama` | Selects the AI relation provider. Ollama is the only supported provider. |
| `PAPERWEAVE_OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Sets the local Ollama service URL. |
| `PAPERWEAVE_OLLAMA_MODEL` | `qwen3:14b` | Selects the Ollama model used for relation analysis. |
| `PAPERWEAVE_AI_RELATION_TOP_K` | `5` | Sets the default number of relation candidates to analyze. |
| `PAPERWEAVE_AI_RELATIONS_ENABLED` | `true` | Enables AI relation analysis in application settings. |
| `PAPERWEAVE_AI_AUTO_ANALYZE_ON_IMPORT` | `false` | Enables automatic relation analysis after a completed import. |

Restart PaperWeave after changing `.env`.

## Local AI Relation Analysis

Ollama is optional and runs locally. PaperWeave defaults to the `qwen3:14b` model at `http://127.0.0.1:11434`; no OpenAI API key is required. To use AI relation analysis, install Ollama separately, make the configured model available, and start Ollama before requesting analysis:

```bash
ollama serve
ollama show qwen3:14b
```

The paper library, notes, manual relationships, and backups remain usable without Ollama. Relation prompts and results are sent to the configured Ollama endpoint and stored in the local library.

## Data and Privacy

In a repository checkout, the default data directory is `data/`. It contains the SQLite database and captured paper interpretation files and is ignored by Git.

Backup export writes a portable zip below `data/exports/`. Backup import replaces the local library after creating a restore point in that directory. Treat exported backups as private because they can contain paper metadata, interpretations, notes, and relation data.

papers.cool and arXiv imports send requests to those services. Ollama requests use the configured endpoint, which is local by default.

## Development

Run the backend tests and Ruff checks from the repository root:

```bash
PYTHONPATH=backend .venv/bin/python -m pytest backend/tests -q
.venv/bin/python -m ruff check backend
```

Run the Vitest suite and production frontend build:

```bash
npm test -- --run
npm run build
```

Pull requests run the same Ruff, pytest, Vitest, and production-build checks in `.github/workflows/ci.yml`.

## Build a Debian Package

Build the package on Ubuntu 24.04:

```bash
./scripts/build-deb.sh
```

The package is written below `build/packages/`. For the current project version, install it with:

```bash
sudo apt install ./build/packages/paperweave_0.1.0_$(dpkg --print-architecture).deb
```

The package installs the application to `/opt/paperweave` and the `paperweave` launcher to `/usr/bin/paperweave`. Packaged user data defaults to `~/.local/share/paperweave/data`, and the first launch creates its Python runtime below `~/.local/share/paperweave/runtime`.

System-wide packaged defaults are read from `/etc/paperweave/paperweave.env`. Per-user overrides are read from `~/.config/paperweave/paperweave.env`.

## Known Limitations

- Ubuntu 24.04 is the currently targeted platform; other operating systems are not documented or tested here.
- Importing depends on live papers.cool and arXiv services. Source availability or page changes can prevent capture.
- AI relation analysis requires a running Ollama service and the configured local model.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and pull-request guidance. See [SECURITY.md](SECURITY.md) for private vulnerability-reporting guidance.

## License

PaperWeave is licensed under the [MIT License](LICENSE).
