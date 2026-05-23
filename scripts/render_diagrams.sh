#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIAGRAM_DIR="$ROOT_DIR/assets/diagrams"
MERMAID_CLI_PACKAGE="${MERMAID_CLI_PACKAGE:-@mermaid-js/mermaid-cli@11.15.0}"

if [[ ! -d "$ROOT_DIR/frontend/node_modules/@playwright/test" ]]; then
  pnpm --dir "$ROOT_DIR/frontend" install --frozen-lockfile
fi

CHROMIUM_PATH="$(
  cd "$ROOT_DIR/frontend"
  pnpm exec node -e "const { chromium } = require('@playwright/test'); process.stdout.write(chromium.executablePath())"
)"

if [[ ! -x "$CHROMIUM_PATH" ]]; then
  pnpm --dir "$ROOT_DIR/frontend" exec playwright install chromium
fi

PUPPETEER_CONFIG="$(mktemp)"
trap 'rm -f "$PUPPETEER_CONFIG"' EXIT
python3 - "$CHROMIUM_PATH" "$PUPPETEER_CONFIG" <<'PY'
import json
import sys
from pathlib import Path

chromium_path = sys.argv[1]
config_path = Path(sys.argv[2])
config_path.write_text(
    json.dumps(
        {
            "executablePath": chromium_path,
            "args": ["--no-sandbox", "--disable-setuid-sandbox"],
        }
    )
)
PY

for src in "$DIAGRAM_DIR"/*.mmd; do
  out="${src%.mmd}.svg"
  npx --yes --package "$MERMAID_CLI_PACKAGE" mmdc -p "$PUPPETEER_CONFIG" -i "$src" -o "$out"
done
