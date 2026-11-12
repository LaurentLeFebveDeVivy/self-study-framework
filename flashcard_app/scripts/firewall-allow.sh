#!/usr/bin/env bash
# Lets the iPhone reach the server through the macOS firewall, if it is enabled.
set -euo pipefail
source "$(dirname "$0")/common.sh"

FIREWALL=/usr/libexec/ApplicationFirewall/socketfilterfw
if ! "$FIREWALL" --getglobalstate | grep -q "enabled"; then
  echo "The macOS firewall is off, so nothing needs to change."
  exit 0
fi

# The firewall tracks the real interpreter, not the symlink in the virtual environment.
PYTHON="$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$ROOT/backend/.venv/bin/python")"
echo "Allowing incoming connections for:"
echo "  $PYTHON"
sudo "$FIREWALL" --add "$PYTHON"
sudo "$FIREWALL" --unblockapp "$PYTHON"
