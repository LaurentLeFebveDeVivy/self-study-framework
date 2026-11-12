"""Runtime paths and network settings, overridable through FLASHCARDS_* variables."""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = APP_ROOT.parent
DEFAULT_DATA_DIR = Path.home() / "Library" / "Application Support" / "Flashcards"
DEFAULT_DECKS_DIR = REPO_ROOT / "content" / "flashcards"
# Not 8443, which the Health Data app on the same Mac already uses.
DEFAULT_PORT = 8444


def local_hostname() -> str:
    """The Mac's Bonjour name, which forms the app's permanent origin."""
    explicit = os.environ.get("FLASHCARDS_HOSTNAME")
    if explicit:
        return explicit
    try:
        result = subprocess.run(
            ["scutil", "--get", "LocalHostName"], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return "localhost"
    return f"{result.stdout.strip().lower()}.local"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    frontend_dist: Path
    decks_dir: Path
    change_requests_file: Path
    host: str = "0.0.0.0"
    port: int = DEFAULT_PORT

    @property
    def db_path(self) -> Path:
        return self.data_dir / "flashcards.db"

    @property
    def certs_dir(self) -> Path:
        return self.data_dir / "certs"

    @property
    def cert_file(self) -> Path:
        return self.certs_dir / "server.pem"

    @property
    def key_file(self) -> Path:
        return self.certs_dir / "server-key.pem"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def backup_worktree(self) -> Path:
        return self.data_dir / "backup-worktree"

    def origin(self) -> str:
        return f"https://{local_hostname()}:{self.port}"


def load_settings() -> Settings:
    decks_dir = Path(os.environ.get("FLASHCARDS_DECKS_DIR", DEFAULT_DECKS_DIR))
    return Settings(
        data_dir=Path(os.environ.get("FLASHCARDS_DATA_DIR", DEFAULT_DATA_DIR)),
        frontend_dist=Path(
            os.environ.get("FLASHCARDS_FRONTEND_DIST", APP_ROOT / "frontend" / "dist")
        ),
        decks_dir=decks_dir,
        change_requests_file=Path(
            os.environ.get("FLASHCARDS_CHANGE_REQUESTS", decks_dir / "change_requests.jsonl")
        ),
        host=os.environ.get("FLASHCARDS_HOST", "0.0.0.0"),
        port=int(os.environ.get("FLASHCARDS_PORT", DEFAULT_PORT)),
    )
