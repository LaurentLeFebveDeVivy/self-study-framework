#!/usr/bin/env bash
# Creates the private root CA and the server certificate for the app's origin.
set -euo pipefail
source "$(dirname "$0")/common.sh"

if ! command -v mkcert >/dev/null; then
  echo "mkcert is not installed. Run: make setup" >&2
  exit 1
fi

if [[ "${1:-}" != "--no-trust-store" ]]; then
  # Asks for your password once, to make the Mac's own browsers trust the CA.
  mkcert -install
fi

HOSTNAME_LOCAL="$(app_hostname)"
CERTS="$DATA_DIR/certs"
mkdir -p "$CERTS"
mkcert \
  -cert-file "$CERTS/server.pem" \
  -key-file "$CERTS/server-key.pem" \
  "$HOSTNAME_LOCAL" localhost 127.0.0.1 ::1 >/dev/null 2>&1
chmod 600 "$CERTS/server-key.pem"

echo "Certificate for $HOSTNAME_LOCAL written to $CERTS"
openssl x509 -in "$CERTS/server.pem" -noout -enddate
echo
echo "Never share or commit this file. It could impersonate any website to a device that trusts it:"
echo "  $(mkcert -CAROOT)/rootCA-key.pem"
