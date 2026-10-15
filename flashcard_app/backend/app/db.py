"""SQLite access layer for the flashcard app.

The DB lives in flashcard_app/data/flashcards.db by default; override with the
FLASHCARDS_DB environment variable. The DB is derived data plus study history;
the markdown decks under content/flashcards remain the source of truth.
"""

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "flashcards.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    card_uid      TEXT UNIQUE,                -- framework id, e.g. machine_learning-03-0007
    card_key      TEXT NOT NULL UNIQUE,       -- legacy sha256(chapter|question), kept for migration
    course        TEXT NOT NULL DEFAULT '',
    chapter_no    INTEGER NOT NULL DEFAULT 0,
    chapter       TEXT NOT NULL,              -- chapter title
    section       TEXT NOT NULL DEFAULT '',   -- "3. Title" as in the chapter
    source        TEXT NOT NULL DEFAULT '',   -- section/subsection number the card is grounded in
    kind          TEXT NOT NULL DEFAULT 'recall',
    question      TEXT NOT NULL,
    answer        TEXT NOT NULL,
    tags          TEXT NOT NULL DEFAULT '',   -- comma-separated
    source_file   TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,

    -- SM-2 spaced-repetition state
    ease          REAL    NOT NULL DEFAULT 2.5,
    interval_days REAL    NOT NULL DEFAULT 0,
    repetitions   INTEGER NOT NULL DEFAULT 0,  -- consecutive successful reviews
    lapses        INTEGER NOT NULL DEFAULT 0,  -- times rated 'again'
    due_at        TEXT    NOT NULL,            -- next review time (UTC ISO)
    last_reviewed_at TEXT,
    last_correct  INTEGER,                     -- 1/0 for the most recent review
    suspended     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS reviews (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id         INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
    reviewed_at     TEXT NOT NULL,
    rating          INTEGER NOT NULL,   -- 0=again 1=hard 2=good 3=easy
    correct         INTEGER NOT NULL,   -- rating >= 1
    interval_before REAL NOT NULL,
    interval_after  REAL NOT NULL,
    ease_after      REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cards_chapter ON cards(course, chapter_no, section);
CREATE INDEX IF NOT EXISTS idx_cards_due ON cards(due_at);
CREATE INDEX IF NOT EXISTS idx_reviews_card ON reviews(card_id);
"""

# Columns added after the first schema version; applied to existing DBs on connect.
MIGRATIONS = [
    ("card_uid", "ALTER TABLE cards ADD COLUMN card_uid TEXT"),
    ("course", "ALTER TABLE cards ADD COLUMN course TEXT NOT NULL DEFAULT ''"),
    ("chapter_no", "ALTER TABLE cards ADD COLUMN chapter_no INTEGER NOT NULL DEFAULT 0"),
    ("source", "ALTER TABLE cards ADD COLUMN source TEXT NOT NULL DEFAULT ''"),
    ("kind", "ALTER TABLE cards ADD COLUMN kind TEXT NOT NULL DEFAULT 'recall'"),
]


def db_path() -> Path:
    return Path(os.environ.get("FLASHCARDS_DB", DEFAULT_DB_PATH))


def _migrate(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(cards)")}
    for col, stmt in MIGRATIONS:
        if col not in cols:
            conn.execute(stmt)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_cards_uid ON cards(card_uid)")
    conn.commit()


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn
