"""Database backups to an orphan Git branch, and restore (design doc 0001, section 9)."""

import filecmp
import socket
import uuid
from dataclasses import dataclass
from pathlib import Path

from flashcards.backup_git import (
    BackupError,
    ahead_of_remote,
    assert_remote_not_public,
    commit_all,
    ensure_worktree,
    git,
    has_remote,
    push,
)
from flashcards.config import REPO_ROOT, Settings
from flashcards.db.migrate import create_snapshot, verify_database
from flashcards.db.models import SyncMeta
from flashcards.db.session import make_engine, make_session_factory
from flashcards.timeutil import now_timestamp

BACKUP_BRANCH = "data-backups"
SNAPSHOT_NAME = "flashcards.db"


@dataclass(frozen=True)
class BackupResult:
    committed: bool
    pushed: bool
    message: str


def run_backup(settings: Settings, repo: Path = REPO_ROOT) -> BackupResult:
    if not settings.db_path.exists():
        raise BackupError(f"No database at {settings.db_path}")

    worktree = ensure_worktree(repo, settings.backup_worktree, BACKUP_BRANCH)
    snapshot = settings.data_dir / "backup-snapshot.db.tmp"
    try:
        create_snapshot(settings.db_path, snapshot)
        target = worktree / SNAPSHOT_NAME
        committed = False
        message = "No changes since the last backup"
        if not (target.exists() and filecmp.cmp(snapshot, target, shallow=False)):
            snapshot.replace(target)
            git(worktree, "add", SNAPSHOT_NAME)
            stamp = now_timestamp()
            commit_all(worktree, f"Backup {stamp}")
            committed = True
            message = f"Committed backup {stamp}"
    finally:
        snapshot.unlink(missing_ok=True)

    pushed = False
    if has_remote(repo) and ahead_of_remote(worktree, BACKUP_BRANCH):
        assert_remote_not_public(repo)
        result = push(worktree, BACKUP_BRANCH)
        if result.returncode != 0:
            # The commit is safe locally, and the next run pushes it.
            return BackupResult(
                committed, False, f"{message}. Push failed: {result.stderr.strip()}"
            )
        pushed = True
        message = f"{message}. Pushed to origin/{BACKUP_BRANCH}"
    return BackupResult(committed, pushed, message)


def _server_is_listening(settings: Settings) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", settings.port), timeout=0.5):
            return True
    except OSError:
        return False


def restore_snapshot(settings: Settings, snapshot: Path) -> str:
    """Replaces the live database and rotates the epoch, returning the new epoch."""
    if _server_is_listening(settings):
        raise BackupError(f"A server is running on port {settings.port}. Stop it first.")
    if not snapshot.is_file():
        raise BackupError(f"No snapshot at {snapshot}")
    verify_database(snapshot)
    # A new Mac has no data directory before its first restore.
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    if settings.db_path.exists():
        stamp = now_timestamp().replace(":", "-")
        create_snapshot(settings.db_path, settings.snapshots_dir / f"pre-restore-{stamp}.db")

    temporary = settings.db_path.with_suffix(".restore.tmp")
    temporary.write_bytes(snapshot.read_bytes())
    for suffix in ("-wal", "-shm"):
        Path(f"{settings.db_path}{suffix}").unlink(missing_ok=True)
    temporary.replace(settings.db_path)

    epoch = str(uuid.uuid4())
    engine = make_engine(settings.db_path)
    try:
        with make_session_factory(engine)() as db, db.begin():
            meta = db.get(SyncMeta, 1)
            if meta is None:
                raise BackupError("The snapshot has no sync_meta row")
            meta.epoch = epoch
    finally:
        engine.dispose()
    return epoch
