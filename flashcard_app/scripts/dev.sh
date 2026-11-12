#!/usr/bin/env bash
# Runs the backend and the Vite dev server together, against a separate development database.
set -euo pipefail
source "$(dirname "$0")/common.sh"

export FLASHCARDS_DATA_DIR="$ROOT/.dev-data"
export FLASHCARDS_HOST=127.0.0.1
export FLASHCARDS_PORT=8000
# Development reads the real decks, but must never add requests to the real request file.
export FLASHCARDS_CHANGE_REQUESTS="$ROOT/.dev-data/change_requests.jsonl"

# Direct children only: signalling the whole process group would also hit whatever launched this.
trap 'pkill -P $$ || true' EXIT INT TERM
(cd "$ROOT/backend" && exec uv run --quiet flashcards serve --no-tls) &
(cd "$ROOT/frontend" && exec node_modules/.bin/vite) &
wait
