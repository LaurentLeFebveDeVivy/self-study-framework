"""Schema migrations and first-time setup."""

import sqlite3
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine

from flashcards.config import Settings
from flashcards.db.models import SyncMeta
from flashcards.db.session import make_engine, make_session_factory
from flashcards.timeutil import now_timestamp

_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def _alembic_config(db_path: Path) -> Config:
    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


def create_snapshot(source: Path, destination: Path) -> None:
    """Writes a consistent copy including recent WAL commits, then verifies it."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.unlink(missing_ok=True)
    connection = sqlite3.connect(source)
    try:
        connection.execute("VACUUM INTO ?", (str(destination),))
    finally:
        connection.close()
    verify_database(destination)


def verify_database(path: Path) -> None:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        result = connection.execute("PRAGMA integrity_check").fetchone()
    finally:
        connection.close()
    if result is None or result[0] != "ok":
        raise RuntimeError(f"Integrity check failed for {path}: {result}")


def _has_pending_migrations(engine: Engine, config: Config) -> bool:
    head = ScriptDirectory.from_config(config).get_current_head()
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    return current != head


def ensure_initialized(settings: Settings) -> bool:
    """Applies migrations, with a snapshot first, and creates the sync_meta row."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    existed = settings.db_path.exists() and settings.db_path.stat().st_size > 0
    config = _alembic_config(settings.db_path)
    engine = make_engine(settings.db_path)
    try:
        if existed and _has_pending_migrations(engine, config):
            stamp = now_timestamp().replace(":", "-")
            create_snapshot(settings.db_path, settings.snapshots_dir / f"pre-migrate-{stamp}.db")
        command.upgrade(config, "head")

        with make_session_factory(engine)() as db, db.begin():
            if db.get(SyncMeta, 1) is None:
                db.add(SyncMeta(id=1, epoch=str(uuid.uuid4()), last_seq=0))
                return True
    finally:
        engine.dispose()
    return False
