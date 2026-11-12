"""Loads the deck files into the cards table (design doc 0001, section 6)."""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from flashcards.db.models import Card, DeckState
from flashcards.db.sequence import next_seq
from flashcards.decks.parser import DeckError, ParsedCard, deck_files, parse_deck
from flashcards.timeutil import now_timestamp


@dataclass
class IngestResult:
    added: int = 0
    updated: int = 0
    retired: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list[str])
    skipped: bool = False

    def summary(self) -> str:
        if self.skipped:
            return "Decks unchanged since the last ingest."
        return (
            f"added: {self.added}  updated: {self.updated}  "
            f"removed from decks: {self.retired}  unchanged: {self.unchanged}"
        )


def fingerprint(decks_dir: Path) -> str:
    digest = hashlib.sha256()
    for path in deck_files(decks_dir):
        digest.update(path.relative_to(decks_dir).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def deck_errors(db: Session) -> list[str]:
    state = db.get(DeckState, 1)
    return [] if state is None else list(json.loads(state.errors_json))


def ingest_if_changed(db: Session, decks_dir: Path, *, force: bool = False) -> IngestResult:
    """Ingests if a deck file changed, or always with force.

    Runs inside the caller's write transaction.
    """
    state = db.get(DeckState, 1)
    if not decks_dir.is_dir():
        # Never retire every card because a path is wrong or a disk is not mounted.
        errors = [f"The deck directory does not exist: {decks_dir}"]
        _save_state(db, state, "", errors)
        return IngestResult(errors=errors)
    current = fingerprint(decks_dir)
    if not force and state is not None and state.fingerprint == current:
        return IngestResult(errors=json.loads(state.errors_json), skipped=True)
    result = _ingest(db, decks_dir)
    _save_state(db, state, current, result.errors)
    return result


def _save_state(db: Session, state: DeckState | None, value: str, errors: list[str]) -> None:
    if state is None:
        state = DeckState(id=1)
        db.add(state)
    state.fingerprint = value
    state.errors_json = json.dumps(errors)
    state.ingested_at = now_timestamp()


def _content(card: ParsedCard, deck_file: str) -> dict[str, object]:
    return {
        "course": card.course,
        "chapter_no": card.chapter_no,
        "chapter_title": card.chapter_title,
        "section": card.section,
        "source": card.source,
        "kind": card.kind,
        "question": card.question,
        "answer": card.answer,
        "tags_json": json.dumps(list(card.tags)),
        "position": card.position,
        "deck_file": deck_file,
    }


def _ingest(db: Session, decks_dir: Path) -> IngestResult:
    result = IngestResult()
    now = now_timestamp()
    parsed: dict[str, tuple[ParsedCard, str]] = {}
    failed_files: set[str] = set()

    for path in deck_files(decks_dir):
        deck_file = path.relative_to(decks_dir).as_posix()
        try:
            cards = parse_deck(path)
        except DeckError as error:
            result.errors.append(f"{deck_file}: {error}")
            failed_files.add(deck_file)
            continue
        for card in cards:
            if card.id in parsed:
                result.errors.append(
                    f"{deck_file}: card id {card.id} is also used in {parsed[card.id][1]}"
                )
                continue
            parsed[card.id] = (card, deck_file)

    existing = {card.id: card for card in db.scalars(select(Card))}
    for card_id, (card, deck_file) in parsed.items():
        values = _content(card, deck_file)
        row = existing.get(card_id)
        is_new = row is None
        if row is None:
            row = Card(id=card_id)
            result.added += 1
        elif row.deleted_at is None and all(
            getattr(row, name) == value for name, value in values.items()
        ):
            result.unchanged += 1
            continue
        else:
            result.updated += 1
        for name, value in values.items():
            setattr(row, name, value)
        row.updated_at = now
        row.deleted_at = None
        row.server_seq = next_seq(db)
        # Added only when complete, since next_seq can flush the session.
        if is_new:
            db.add(row)

    for card_id, row in existing.items():
        # Cards in a deck that failed to parse stay as they were until the deck is fixed.
        if card_id in parsed or row.deleted_at is not None or row.deck_file in failed_files:
            continue
        row.deleted_at = now
        row.updated_at = now
        row.server_seq = next_seq(db)
        result.retired += 1
    return result
