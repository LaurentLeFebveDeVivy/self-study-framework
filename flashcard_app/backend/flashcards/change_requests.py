"""Exports change requests to content/flashcards/change_requests.jsonl, for /update-flashcards.

Requests are first committed to the database, then exported, so a failed export is retried at
the next sync. The file is checked for each request id first, so a retry never writes a
duplicate line, even after a crash between writing the file and marking the request.
"""

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from flashcards.db.models import Card, ChangeRequest
from flashcards.db.session import IMMEDIATE
from flashcards.timeutil import now_timestamp

# The path the skills use, relative to the repository root.
DECKS_PREFIX = "content/flashcards"


def _existing_request_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and "request_id" in entry:
            ids.add(str(entry["request_id"]))  # pyright: ignore[reportUnknownArgumentType]
    return ids


def _line(db: Session, request: ChangeRequest) -> str:
    card = db.get(Card, request.card_id)
    entry = {
        "request_id": request.request_id,
        "card_id": request.card_id,
        "source_file": f"{DECKS_PREFIX}/{card.deck_file}" if card else "",
        "request": request.request,
        "created_at": request.created_at,
        "status": "open",
        "applied_at": None,
        "note": None,
    }
    return json.dumps(entry, ensure_ascii=False)


def export_change_requests(factory: sessionmaker[Session], path: Path) -> int:
    """Appends requests not yet in the file. Returns how many lines were written."""
    with factory() as db, db.begin():
        # Serializes exports, so two concurrent syncs cannot both append the same request.
        db.connection(execution_options=IMMEDIATE)
        pending = db.scalars(
            select(ChangeRequest)
            .where(ChangeRequest.exported_at.is_(None))
            .order_by(ChangeRequest.created_at, ChangeRequest.id)
        ).all()
        if not pending:
            return 0

        present = _existing_request_ids(path)
        lines = [_line(db, request) for request in pending if request.request_id not in present]
        if lines:
            path.parent.mkdir(parents=True, exist_ok=True)
            # A file edited by hand may lack its final newline.
            existing = path.read_bytes() if path.exists() else b""
            with path.open("a", encoding="utf-8") as file:
                if existing and not existing.endswith(b"\n"):
                    file.write("\n")
                file.write("".join(f"{line}\n" for line in lines))
        now = now_timestamp()
        for request in pending:
            request.exported_at = now
        return len(lines)
