#!/usr/bin/env bash
# Manages the launchd agents that run the server and the daily backup.
set -euo pipefail
source "$(dirname "$0")/common.sh"

PREFIX="${FLASHCARDS_SERVICE_PREFIX:-com.flashcards}"
AGENTS="${FLASHCARDS_AGENTS_DIR:-$HOME/Library/LaunchAgents}"
DOMAIN="gui/$(id -u)"
LOGS="$DATA_DIR/logs"

label() { echo "$PREFIX.$1"; }
plist() { echo "$AGENTS/$(label "$1").plist"; }
is_loaded() { launchctl print "$DOMAIN/$(label "$1")" >/dev/null 2>&1; }

xml_escape() {
  local value="$1"
  value="${value//&/&amp;}"
  value="${value//</&lt;}"
  value="${value//>/&gt;}"
  printf '%s' "$value"
}

write_plist() {
  local name="$1" command="$2" schedule="$3"
  mkdir -p "$AGENTS" "$LOGS"
  cat >"$(plist "$name")" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$(label "$name")</string>
  <key>ProgramArguments</key>
  <array>
    <string>$(xml_escape "$CLI")</string>
    <string>$command</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$(xml_escape "$ROOT")</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>FLASHCARDS_DATA_DIR</key>
    <string>$(xml_escape "$DATA_DIR")</string>
    <key>FLASHCARDS_PORT</key>
    <string>$PORT</string>
  </dict>
  <key>StandardOutPath</key>
  <string>$(xml_escape "$LOGS/$name.log")</string>
  <key>StandardErrorPath</key>
  <string>$(xml_escape "$LOGS/$name.log")</string>
$schedule
</dict>
</plist>
PLIST
  plutil -lint -s "$(plist "$name")"
}

load() {
  local name="$1"
  if is_loaded "$name"; then
    launchctl bootout "$DOMAIN/$(label "$name")" 2>/dev/null || true
    # bootout returns before the job has fully gone.
    for _ in {1..50}; do is_loaded "$name" || break; sleep 0.1; done
  fi
  launchctl bootstrap "$DOMAIN" "$(plist "$name")"
}

# launchd delays RunAtLoad while the login session is in "on-demand-only" mode, for example
# with a locked screen. An explicit start always runs, so installing takes effect right away.
start_now() {
  launchctl kickstart "$DOMAIN/$(label "$1")"
}

unload() {
  local name="$1"
  if is_loaded "$name"; then
    launchctl bootout "$DOMAIN/$(label "$name")" || true
  fi
  rm -f "$(plist "$name")"
}

install_server() {
  require_cli
  if [[ ! -f "$DATA_DIR/certs/server.pem" ]]; then
    echo "No certificate yet. Run: make certs" >&2
    exit 1
  fi
  if [[ ! -f "$ROOT/frontend/dist/index.html" ]]; then
    echo "The frontend is not built. Run: make build" >&2
    exit 1
  fi
  write_plist server serve "  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>ThrottleInterval</key>
  <integer>10</integer>"
  load server
  start_now server
  echo "Server installed. It starts at login and restarts if it fails."
  echo "App: https://$(app_hostname):$PORT"
}

install_backup() {
  require_cli
  # launchd runs a missed job when the Mac wakes, so a sleeping Mac still gets its backup.
  write_plist backup backup "  <key>RunAtLoad</key>
  <true/>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>21</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>"
  load backup
  start_now backup
  echo "Daily backup installed. It also runs each time you log in."
}

status() {
  for name in server backup; do
    if is_loaded "$name"; then
      ok "$(label "$name") is loaded"
    else
      warn "$(label "$name") is not installed"
    fi
  done
}

case "${1:-}" in
  install-server) install_server ;;
  uninstall-server) unload server; echo "Server service removed." ;;
  restart-server)
    if ! is_loaded server; then
      echo "The server service is not installed. Run: make service-install" >&2
      exit 1
    fi
    launchctl kickstart -k "$DOMAIN/$(label server)"
    echo "Server restarted."
    ;;
  install-backup) install_backup ;;
  uninstall-backup) unload backup; echo "Daily backup removed." ;;
  status) status ;;
  *)
    echo "Usage: $0 {install-server|uninstall-server|restart-server|install-backup|uninstall-backup|status}" >&2
    exit 2
    ;;
esac
