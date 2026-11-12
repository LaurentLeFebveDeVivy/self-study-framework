#!/usr/bin/env bash
# Walks through installing the app on an iPhone.
set -euo pipefail
source "$(dirname "$0")/common.sh"

HOST="$(app_hostname)"
URL="https://$HOST:$PORT"

bold "Install Flashcards on your iPhone"
echo
echo "The iPhone must be on the same Wi-Fi as this Mac."
echo

bold "1. Check the Mac"
if curl --silent --fail --max-time 3 "$URL/api/v1/health" >/dev/null; then
  ok "The server is running at $URL"
else
  fail "The server is not reachable at $URL"
  echo "    Run this first, then run this command again:"
  echo "      make install"
  exit 1
fi
echo

bold "2. Trust the certificate (once per iPhone)"
echo "  Skip this step if the iPhone already trusts this Mac's certificate, for example"
echo "  because another app from this Mac is installed. Otherwise:"
CA="$(mkcert -CAROOT)/rootCA.pem"
echo "  a. AirDrop this file to your iPhone. Finder is opening it for you:"
echo "     $CA"
echo "     If AirDrop is not an option, run: make phone-ca-serve"
echo "  b. On the iPhone, open Settings > Profile Downloaded > Install."
echo "  c. Open Settings > General > About > Certificate Trust Settings,"
echo "     and turn on full trust for the mkcert certificate."
[[ "${OSTYPE:-}" == darwin* ]] && open -R "$CA" || true
echo

bold "3. Install the app"
echo "  a. Open this in Safari on the iPhone, or scan it with the camera:"
echo "     $URL"
echo
"$CLI" phone-url | tail -n +3
echo
echo "  b. Tap Share > Add to Home Screen > Open as Web App > Add."
echo "  c. Open Flashcards from the Home Screen, not from Safari."
echo

bold "4. Pair the app"
echo "  a. On the Mac, run: make device name=iphone"
echo "  b. In the app, open Settings and paste the token."
echo "     It must be done inside the installed app, because it does not share data with Safari."
echo "  c. Your decks appear on the Study tab after the first sync."
echo

bold "5. Test it offline"
echo "  Turn on airplane mode, force-quit the app, reopen it, and study a card."
echo "  The full checklist is in flashcard_app/docs/phone_checklist.md."
