"""The global record version that the pull cursor follows (design doc 0001, section 5)."""

from sqlalchemy.orm import Session

from flashcards.db.models import SyncMeta


def sync_meta(db: Session) -> SyncMeta:
    meta = db.get(SyncMeta, 1)
    if meta is None:
        raise RuntimeError("Database is not initialized. Run: make init")
    return meta


def next_seq(db: Session) -> int:
    """Must run inside a write transaction, so commit order equals sequence order."""
    meta = sync_meta(db)
    meta.last_seq += 1
    return meta.last_seq
