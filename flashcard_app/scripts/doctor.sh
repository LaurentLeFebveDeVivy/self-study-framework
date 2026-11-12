#!/usr/bin/env bash
# Checks everything the app needs, and says how to fix what is missing.
set -uo pipefail
source "$(dirname "$0")/common.sh"

problems=0
check() {
  local description="$1" fix="$2"
  shift 2
  if "$@" >/dev/null 2>&1; then
    ok "$description"
  else
    fail "$description  ->  $fix"
    problems=$((problems + 1))
  fi
}

bold "Tools"
check "uv is installed" "make setup" command -v uv
check "Node 24 is available" "make setup" test -x "$(brew --prefix node@24 2>/dev/null)/bin/node"
check "mkcert is installed" "make setup" command -v mkcert
check "Backend dependencies are installed" "make setup" test -x "$CLI"
check "Frontend dependencies are installed" "make setup" test -d "$ROOT/frontend/node_modules"
echo

bold "App"
check "The frontend is built" "make build" test -f "$ROOT/frontend/dist/index.html"
check "The database exists" "make init" test -f "$DATA_DIR/flashcards.db"
check "A server certificate exists" "make certs" test -f "$DATA_DIR/certs/server.pem"
if [[ -f "$DATA_DIR/certs/server.pem" ]]; then
  check "The certificate is valid for 60 more days" "make certs" \
    openssl x509 -checkend 5184000 -noout -in "$DATA_DIR/certs/server.pem"
  HOST="$("$CLI" hostname 2>/dev/null)"
  check "The certificate covers $HOST" "make certs" \
    bash -c "openssl x509 -in '$DATA_DIR/certs/server.pem' -noout -ext subjectAltName | grep -qi '$HOST'"
fi
if [[ -x "$CLI" && -f "$DATA_DIR/flashcards.db" ]]; then
  if "$CLI" status 2>/dev/null | grep -q "^Deck error"; then
    fail "Every deck can be read  ->  make ingest, then make lint"
    problems=$((problems + 1))
  else
    ok "Every deck can be read"
  fi
fi
echo

bold "Server"
"$ROOT/scripts/service.sh" status
if [[ -x "$CLI" ]]; then
  URL="https://$("$CLI" hostname):$PORT"
  check "The server answers at $URL" "make service-install" \
    curl --silent --fail --max-time 3 "$URL/api/v1/health"
fi
FIREWALL=/usr/libexec/ApplicationFirewall/socketfilterfw
if "$FIREWALL" --getglobalstate 2>/dev/null | grep -q enabled; then
  if [[ -x "$ROOT/backend/.venv/bin/python" ]]; then
    PYTHON="$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$ROOT/backend/.venv/bin/python")"
    check "The firewall allows the server" "make firewall-allow" \
      bash -c "'$FIREWALL' --getappblocked '$PYTHON' | grep -qi 'permitted'"
  fi
else
  ok "The firewall is off"
fi
echo

bold "Backups"
check "A Git remote is configured" "git remote add origin ..." git -C "$ROOT" remote get-url origin
if [[ -f "$DATA_DIR/backup-worktree/flashcards.db" ]]; then
  ok "Last backup: $(git -C "$DATA_DIR/backup-worktree" log -1 --format=%cd --date=local)"
else
  warn "No backup yet. Run: make backup"
fi
echo

if ((problems > 0)); then
  echo "$problems problem(s) found."
  exit 1
fi
echo "Everything looks good."
