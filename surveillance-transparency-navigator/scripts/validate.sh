#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

python -m py_compile $(find "$ROOT_DIR/backend" -name "*.py" -type f)

if [ -d "$ROOT_DIR/frontend/node_modules" ]; then
  (cd "$ROOT_DIR/frontend" && npm run build)
else
  echo "frontend/node_modules missing; run npm install first"
fi
