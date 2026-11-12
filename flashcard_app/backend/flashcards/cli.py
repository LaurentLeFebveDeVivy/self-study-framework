"""Command line interface for operating the backend."""

import argparse
import contextlib
import hashlib
import json
import ssl
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import segno
import uvicorn
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from flashcards.auth import create_device
from flashcards.backup import BackupError, restore_snapshot, run_backup
from flashcards.config import Settings, load_settings, local_hostname
from flashcards.db.migrate import ensure_initialized
from flashcards.db.models import Device
from flashcards.db.session import IMMEDIATE, make_engine, make_session_factory
from flashcards.decks.ingest import IngestResult, deck_errors, ingest_if_changed
from flashcards.main import create_app
from flashcards.sync.service import count_records
from flashcards.timeutil import now_timestamp

_CERT_WARNING_SECONDS = 60 * 24 * 60 * 60


def _print_qr(content: str) -> None:
    segno.make(content, error="l").terminal(compact=True, border=2)


def _copy_to_clipboard(text: str) -> bool:
    try:
        return subprocess.run(["pbcopy"], input=text.encode()).returncode == 0
    except OSError:
        return False


def _cmd_init(settings: Settings, _args: argparse.Namespace) -> int:
    created = ensure_initialized(settings)
    print(
        f"Database ready at {settings.db_path}" + (" (new sync epoch created)" if created else "")
    )
    return 0


def _ingest(settings: Settings, *, force: bool) -> IngestResult:
    ensure_initialized(settings)
    engine = make_engine(settings.db_path)
    try:
        with make_session_factory(engine)() as db, db.begin():
            db.connection(execution_options=IMMEDIATE)
            return ingest_if_changed(db, settings.decks_dir, force=force)
    finally:
        engine.dispose()


def _cmd_ingest(settings: Settings, _args: argparse.Namespace) -> int:
    result = _ingest(settings, force=True)
    print(f"Decks in {settings.decks_dir}")
    print(result.summary())
    for error in result.errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if not result.errors:
        print("Devices receive the changes the next time they sync.")
    return 1 if result.errors else 0


def _warn_if_certificate_expiring(settings: Settings) -> None:
    result = subprocess.run(
        [
            "openssl",
            "x509",
            "-checkend",
            str(_CERT_WARNING_SECONDS),
            "-noout",
            "-in",
            str(settings.cert_file),
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        print(
            "WARNING: the server certificate expires within 60 days. Run: make certs",
            file=sys.stderr,
        )


def _cmd_serve(settings: Settings, args: argparse.Namespace) -> int:
    result = _ingest(settings, force=False)
    # Flushed, so the log shows it before the server's own output.
    print(f"Decks: {result.summary()}", flush=True)
    for error in result.errors:
        print(f"Deck error: {error}", file=sys.stderr, flush=True)
    cert_file: str | None = None
    key_file: str | None = None
    if not args.no_tls:
        if not settings.cert_file.is_file() or not settings.key_file.is_file():
            print(f"No TLS certificate in {settings.certs_dir}. Run: make certs", file=sys.stderr)
            return 1
        _warn_if_certificate_expiring(settings)
        cert_file = str(settings.cert_file)
        key_file = str(settings.key_file)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        ssl_certfile=cert_file,
        ssl_keyfile=key_file,
    )
    return 0


def _cmd_device_add(settings: Settings, args: argparse.Namespace) -> int:
    ensure_initialized(settings)
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db, db.begin():
        device, token = create_device(db, args.name)
        device_id = device.id
    engine.dispose()

    if args.token_only:
        print(token)
        return 0
    print(f"Device '{args.name}' created ({device_id}).")
    print("This token is shown only once. Paste it into Settings in the installed app:\n")
    print(f"  {token}\n")
    if _copy_to_clipboard(token):
        print(
            "It is on the clipboard, so it can be pasted on the iPhone with Universal Clipboard.\n"
        )
    print("Or scan this with the iPhone camera and copy the text:\n")
    _print_qr(token)
    return 0


def _cmd_device_list(settings: Settings, _args: argparse.Namespace) -> int:
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db:
        devices = db.scalars(select(Device).order_by(Device.created_at)).all()
        for device in devices:
            state = f"revoked {device.revoked_at}" if device.revoked_at else "active"
            print(f"{device.id}  {device.name}  created {device.created_at}  {state}")
        if not devices:
            print("No devices. Run: make device name=iphone")
    engine.dispose()
    return 0


def _cmd_device_revoke(settings: Settings, args: argparse.Namespace) -> int:
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db, db.begin():
        matches = db.scalars(
            select(Device).where((Device.name == args.device) | (Device.id == args.device))
        ).all()
        if len(matches) != 1:
            print(
                f"Expected one device matching '{args.device}', found {len(matches)}.",
                file=sys.stderr,
            )
            return 1
        matches[0].revoked_at = now_timestamp()
    engine.dispose()
    print(f"Revoked {args.device}.")
    return 0


def _cmd_backup(settings: Settings, _args: argparse.Namespace) -> int:
    try:
        result = run_backup(settings)
    except BackupError as error:
        print(f"Backup failed: {error}", file=sys.stderr)
        return 1
    print(result.message)
    return 1 if "Push failed" in result.message else 0


def _cmd_restore(settings: Settings, args: argparse.Namespace) -> int:
    try:
        epoch = restore_snapshot(settings, Path(args.snapshot))
    except BackupError as error:
        print(f"Restore failed: {error}", file=sys.stderr)
        return 1
    print(f"Restored {args.snapshot}. New sync epoch: {epoch}")
    print("Devices re-send newer reviews the next time they sync.")
    return 0


def _cmd_openapi(settings: Settings, _args: argparse.Namespace) -> int:
    schema = create_app(settings).openapi()
    print(json.dumps(schema, indent=2, sort_keys=True))
    return 0


def _cmd_status(settings: Settings, _args: argparse.Namespace) -> int:
    print(f"Data directory: {settings.data_dir}")
    print(f"Decks:          {settings.decks_dir}")
    print(f"App URL:        {settings.origin()}")
    if not settings.db_path.exists():
        print("Database:       not created. Run: make init")
        return 0
    print(f"Database:       {settings.db_path.stat().st_size / 1024:.0f} KiB")
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db:
        try:
            counts = count_records(db)
            errors = deck_errors(db)
        except OperationalError:
            print("The database needs migrating. Run: make deploy", file=sys.stderr)
            return 1
    engine.dispose()
    for table, count in counts.items():
        print(f"  {table}: {count}")
    for error in errors:
        print(f"Deck error: {error}")
    return 0


def _cmd_phone_url(settings: Settings, _args: argparse.Namespace) -> int:
    url = settings.origin()
    print(f"{url}\n")
    _print_qr(url)
    return 0


def _cmd_hostname(_settings: Settings, _args: argparse.Namespace) -> int:
    print(local_hostname())
    return 0


def _cmd_serve_ca(_settings: Settings, args: argparse.Namespace) -> int:
    """Offers only the public root certificate over HTTP, as a fallback to AirDrop."""
    ca_root = subprocess.run(
        ["mkcert", "-CAROOT"], capture_output=True, text=True, check=True
    ).stdout.strip()
    certificate = (Path(ca_root) / "rootCA.pem").read_bytes()
    fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate.decode())).hexdigest().upper()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-x509-ca-cert")
            self.send_header("Content-Disposition", 'attachment; filename="LocalCA.pem"')
            self.send_header("Content-Length", str(len(certificate)))
            self.end_headers()
            self.wfile.write(certificate)

    url = f"http://{local_hostname()}:{args.port}/"
    print(f"Open this in Safari on the iPhone:\n\n  {url}\n")
    _print_qr(url)
    print("\nThis connection is not encrypted. Before trusting the certificate, compare its")
    print("SHA-256 fingerprint in the iPhone's Settings with this one:\n")
    print(f"  {fingerprint}\n")
    print("Press Ctrl+C when done.")
    with contextlib.suppress(KeyboardInterrupt):
        ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="flashcards", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Create or migrate the database").set_defaults(func=_cmd_init)
    commands.add_parser("ingest", help="Load the decks now and report problems").set_defaults(
        func=_cmd_ingest
    )

    serve = commands.add_parser("serve", help="Run the API and the built PWA")
    serve.add_argument("--no-tls", action="store_true", help="Serve plain HTTP, for development")
    serve.set_defaults(func=_cmd_serve)

    device = commands.add_parser("device", help="Manage paired devices")
    device_commands = device.add_subparsers(dest="device_command", required=True)
    add = device_commands.add_parser("add", help="Create a device and print its token once")
    add.add_argument("name")
    add.add_argument("--token-only", action="store_true", help="Print only the token")
    add.set_defaults(func=_cmd_device_add)
    device_commands.add_parser("list", help="List devices").set_defaults(func=_cmd_device_list)
    revoke = device_commands.add_parser("revoke", help="Revoke a device by name or id")
    revoke.add_argument("device")
    revoke.set_defaults(func=_cmd_device_revoke)

    commands.add_parser("backup", help="Back up the database to Git").set_defaults(func=_cmd_backup)
    restore = commands.add_parser("restore", help="Restore a database snapshot")
    restore.add_argument("snapshot")
    restore.set_defaults(func=_cmd_restore)

    commands.add_parser("openapi", help="Print the OpenAPI schema").set_defaults(func=_cmd_openapi)
    commands.add_parser("status", help="Show data location and counts").set_defaults(
        func=_cmd_status
    )
    commands.add_parser("phone-url", help="Print the app URL and a QR code").set_defaults(
        func=_cmd_phone_url
    )
    commands.add_parser("hostname", help="Print the app's hostname").set_defaults(
        func=_cmd_hostname
    )
    serve_ca = commands.add_parser("serve-ca", help="Offer the root certificate to the iPhone")
    serve_ca.add_argument("--port", type=int, default=8080)
    serve_ca.set_defaults(func=_cmd_serve_ca)
    return parser


def main() -> None:
    args = _parser().parse_args()
    sys.exit(args.func(load_settings(), args))
