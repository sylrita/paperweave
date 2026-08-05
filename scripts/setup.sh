#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

usage() {
  cat <<'EOF'
Usage: ./scripts/setup.sh

Prepare PaperWeave for local Ubuntu 24.04 use.

This creates .venv, installs Python dependencies, installs Playwright
Chromium, and runs npm install.
EOF
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi

require_command() {
  local name="$1"
  local hint="$2"
  if ! command -v "$name" >/dev/null 2>&1; then
    echo "Missing command: $name"
    echo "$hint"
    exit 1
  fi
}

cd "$ROOT_DIR"

require_command bash "Ubuntu 24.04 includes bash by default. Please run this from a normal terminal."
require_command python3 "Install Python with: sudo apt install python3 python3-venv python3-pip"
require_command npm "Install Node.js/npm first, then rerun this script."

if [[ ! -f .env && -f .env.example ]]; then
  cp .env.example .env
fi

if [[ ! -d .venv ]]; then
  echo "[1/5] Creating Python virtual environment at .venv"
  python3 -m venv .venv
else
  echo "[1/5] Reusing existing .venv"
fi

echo "[2/5] Updating pip"
.venv/bin/python -m pip install --upgrade pip

echo "[3/5] Installing Python dependencies"
.venv/bin/python -m pip install -e ".[dev]"

echo "[4/5] Installing Playwright Chromium"
.venv/bin/python -m playwright install chromium

echo "[5/5] Installing frontend dependencies"
npm install

echo
echo "Setup complete. Start PaperWeave with:"
echo "  ./scripts/start.sh"
