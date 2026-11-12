#!/usr/bin/env bash
# Starts a real backend with an isolated database and decks, for the Playwright tests.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DATA="$ROOT/.e2e-data"
rm -rf "$DATA"
mkdir -p "$DATA"
# A copy, so tests can edit decks the way /create-flashcards would.
cp -R "$ROOT/frontend/e2e/fixtures/decks" "$DATA/decks"

export FLASHCARDS_DATA_DIR="$DATA"
export FLASHCARDS_DECKS_DIR="$DATA/decks"
export FLASHCARDS_CHANGE_REQUESTS="$DATA/decks/change_requests.jsonl"
export FLASHCARDS_HOST=127.0.0.1
export FLASHCARDS_PORT=8766
# A separate build, so that running tests never changes what the live server gives the phone.
export FLASHCARDS_FRONTEND_DIST="$ROOT/frontend/.e2e-dist"

cd "$ROOT/backend"
uv run --quiet flashcards init >/dev/null
for name in phone laptop; do
  uv run --quiet flashcards device add "$name" --token-only >"$DATA/$name.token"
done
exec uv run --quiet flashcards serve --no-tls
