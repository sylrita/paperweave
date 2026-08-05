#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

usage() {
  cat <<'EOF'
Usage: ./scripts/build-deb.sh

Build a local Ubuntu/Debian .deb package for PaperWeave.

The package installs application files to /opt/paperweave and a launcher to
/usr/bin/paperweave. It does not include local data, node_modules, or .venv.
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
    echo "Missing command: $name" >&2
    echo "$hint" >&2
    exit 1
  fi
}

project_version() {
  python3 - <<'PY'
import tomllib
from pathlib import Path

data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
print(data["project"]["version"])
PY
}

copy_tree() {
  local source="$1"
  local target="$2"
  mkdir -p "$(dirname "$target")"
  cp -R "$source" "$target"
}

cd "$ROOT_DIR"

require_command python3 "Install Python 3.11+ first."
require_command npm "Install Node.js/npm first."
require_command dpkg-deb "Install dpkg-dev or dpkg tooling first."

VERSION="$(project_version)"
ARCH="$(dpkg --print-architecture 2>/dev/null || printf 'amd64')"
PACKAGE_NAME="paperweave_${VERSION}_${ARCH}"
BUILD_ROOT="$ROOT_DIR/build/deb/$PACKAGE_NAME"
OUTPUT_DIR="$ROOT_DIR/build/packages"
OUTPUT_DEB="$OUTPUT_DIR/${PACKAGE_NAME}.deb"

if [[ -d "$BUILD_ROOT" ]]; then
  rm -r "$BUILD_ROOT"
fi
mkdir -p "$BUILD_ROOT/DEBIAN" "$BUILD_ROOT/opt/paperweave" "$BUILD_ROOT/usr/bin" \
  "$BUILD_ROOT/usr/share/applications" "$BUILD_ROOT/usr/share/doc/paperweave" \
  "$BUILD_ROOT/etc/paperweave" "$OUTPUT_DIR"

if [[ ! -d node_modules ]]; then
  npm ci
fi
npm run build

copy_tree backend "$BUILD_ROOT/opt/paperweave/backend"
copy_tree dist "$BUILD_ROOT/opt/paperweave/dist"
if [[ -d "$BUILD_ROOT/opt/paperweave/backend/tests" ]]; then
  rm -r "$BUILD_ROOT/opt/paperweave/backend/tests"
fi
find "$BUILD_ROOT/opt/paperweave/backend" -type d -name "__pycache__" -prune -exec rm -r {} +
find "$BUILD_ROOT/opt/paperweave/backend" -type d -name "*.egg-info" -prune -exec rm -r {} +
find "$BUILD_ROOT/opt/paperweave/backend" -type f -name "*.pyc" -delete
cp pyproject.toml README.md "$BUILD_ROOT/opt/paperweave/"
cp LICENSE "$BUILD_ROOT/usr/share/doc/paperweave/copyright"
cp packaging/deb/paperweave "$BUILD_ROOT/usr/bin/paperweave"
cp packaging/deb/paperweave.desktop "$BUILD_ROOT/usr/share/applications/paperweave.desktop"
cp packaging/deb/paperweave.env "$BUILD_ROOT/etc/paperweave/paperweave.env"

sed \
  -e "s/@VERSION@/$VERSION/g" \
  -e "s/@ARCH@/$ARCH/g" \
  packaging/deb/control.in > "$BUILD_ROOT/DEBIAN/control"

cat > "$BUILD_ROOT/DEBIAN/conffiles" <<'EOF'
/etc/paperweave/paperweave.env
EOF

find "$BUILD_ROOT" -type d -exec chmod 0755 {} +
find "$BUILD_ROOT" -type f -exec chmod 0644 {} +
chmod 0755 "$BUILD_ROOT/usr/bin/paperweave"

dpkg-deb --root-owner-group --build "$BUILD_ROOT" "$OUTPUT_DEB"

echo
echo "Built package:"
echo "  $OUTPUT_DEB"
