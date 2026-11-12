# Shared by the scripts in this directory.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${FLASHCARDS_DATA_DIR:-$HOME/Library/Application Support/Flashcards}"
PORT="${FLASHCARDS_PORT:-8444}"
CLI="$ROOT/backend/.venv/bin/flashcards"

bold() { printf '\033[1m%s\033[0m\n' "$1"; }
ok() { printf '  \033[32m✓\033[0m %s\n' "$1"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$1"; }
fail() { printf '  \033[31m✗\033[0m %s\n' "$1"; }

require_cli() {
  if [[ ! -x "$CLI" ]]; then
    echo "The backend is not installed. Run: make setup" >&2
    exit 1
  fi
}

app_hostname() {
  require_cli
  "$CLI" hostname
}
