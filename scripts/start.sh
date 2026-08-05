#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
BACKEND_PID=""
FRONTEND_PID=""

usage() {
  cat <<'EOF'
Usage: ./scripts/start.sh

Start PaperWeave locally from one terminal.

The script starts the FastAPI backend and Vite frontend, chooses free local
ports when defaults are occupied, and stops both processes when you press Ctrl-C.
EOF
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi

require_file() {
  local path="$1"
  local message="$2"
  if [[ ! -e "$path" ]]; then
    echo "$message"
    exit 1
  fi
}

port_is_free() {
  local port="$1"
  "$ROOT_DIR/.venv/bin/python" - "$port" <<'PY'
import socket
import sys

port = int(sys.argv[1])
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        raise SystemExit(1)
PY
}

find_free_port() {
  local port="$1"
  while ! port_is_free "$port"; do
    port=$((port + 1))
  done
  printf '%s' "$port"
}

stop_process_tree() {
  local pid="$1"
  local child_pid

  while IFS= read -r child_pid; do
    stop_process_tree "$child_pid"
  done < <(pgrep -P "$pid" 2>/dev/null || true)

  kill "$pid" >/dev/null 2>&1 || true
}

cleanup() {
  if [[ -n "$FRONTEND_PID" ]] && kill -0 "$FRONTEND_PID" >/dev/null 2>&1; then
    stop_process_tree "$FRONTEND_PID"
  fi
  if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" >/dev/null 2>&1; then
    stop_process_tree "$BACKEND_PID"
  fi
  wait "$FRONTEND_PID" "$BACKEND_PID" 2>/dev/null || true
}

cd "$ROOT_DIR"

require_file ".venv/bin/python" "Missing .venv. Run ./scripts/setup.sh first."
require_file "backend/paperweave/main.py" "Run this script from the PaperWeave repository."
if ! command -v npm >/dev/null 2>&1; then
  echo "Missing command: npm"
  echo "Install Node.js/npm first, then rerun ./scripts/setup.sh."
  exit 1
fi

if [[ -f .env ]]; then
  set -a
  # .env is a local, user-controlled shell-compatible configuration file.
  . ./.env
  set +a
fi

BACKEND_PORT="$(find_free_port "${PAPERWEAVE_BACKEND_PORT:-8765}")"
FRONTEND_PORT="$(find_free_port "${PAPERWEAVE_FRONTEND_PORT:-5173}")"
API_URL="http://127.0.0.1:${BACKEND_PORT}"
APP_URL="http://127.0.0.1:${FRONTEND_PORT}/"

trap cleanup EXIT INT TERM

echo "Starting PaperWeave backend on ${API_URL}"
PYTHONPATH=backend .venv/bin/python -m uvicorn paperweave.main:app \
  --host 127.0.0.1 \
  --port "$BACKEND_PORT" \
  --reload-dir "$ROOT_DIR/backend" \
  --reload &
BACKEND_PID="$!"

echo "Starting PaperWeave frontend on ${APP_URL}"
PAPERWEAVE_API_URL="$API_URL" npm run dev -- \
  --host 127.0.0.1 \
  --port "$FRONTEND_PORT" \
  --strictPort &
FRONTEND_PID="$!"

echo
echo "PaperWeave is starting. Open:"
echo "  ${APP_URL}"
echo
echo "Press Ctrl-C here to stop PaperWeave."

wait "$BACKEND_PID" "$FRONTEND_PID"
