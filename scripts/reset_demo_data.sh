#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DB_PATH="$ROOT_DIR/demo.sqlite3"

if [[ -f "$DB_PATH" ]]; then
  rm "$DB_PATH"
  echo "Removed $DB_PATH"
else
  echo "No demo database found at $DB_PATH"
fi
