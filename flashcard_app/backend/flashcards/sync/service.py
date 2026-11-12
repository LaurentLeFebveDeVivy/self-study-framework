"""Applies pushed changes and reads pulled records (design doc 0001, section 5).

Each table has a rule that makes conflicts impossible or trivial to resolve:
- reviews and change requests are created once and never edited, so a retry is a no-op.
  A review can be deleted (an undo), and the deletion is final.
- card flags are small settings where the latest edit wins.
- cards are written only by ingest, never by a device.
"""

import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, literal, select, union_all
from sqlalchemy.orm import Session

from flashcards.db.models import Card, CardFlag, ChangeRequest, Review
from flashcards.db.sequence import next_seq, sync_meta
from flashcards.sync.schemas import (
    PAGE_SIZE,
    CardFlagFields,
    Change,
    ChangeRequestFields,
    ChangeResult,
    PulledRecord,
    ReviewFields,
    SyncRequest,
    SyncResponse,
)
from flashcards.timeutil import canonical_timestamp, now_timestamp


class _RejectChange(Exception):
    pass


def exchange(
    db: Session, device_id: str, request: SyncRequest, deck_errors: list[str]
) -> SyncResponse:
    """Runs one sync exchange. The caller owns the surrounding write transaction."""
    meta = sync_meta(db)
    if request.epoch is not None and request.epoch != meta.epoch:
        # The server was restored. Nothing is applied until the client has reset its
        # cursor and re-queued its records (design doc 0001, section 5.4).
        return SyncResponse(
            epoch=meta.epoch,
            results=[],
            changes=[],
            next_cursor=0,
            has_more=False,
            deck_errors=deck_errors,
        )

    now = now_timestamp()
    results = [_process_change(db, device_id, change, now) for change in request.changes]
    db.flush()
    changes, next_cursor, has_more = _read_page(db, request.cursor)
    return SyncResponse(
        epoch=meta.epoch,
        results=results,
        changes=changes,
        next_cursor=next_cursor,
        has_more=has_more,
        deck_errors=deck_errors,
    )


def _process_change(db: Session, device_id: str, change: Change, now: str) -> ChangeResult:
    change_id = str(change.change_id)
    try:
        with db.begin_nested():
            result = _APPLY[change.table](db, device_id, change, now)
            db.flush()
    except _RejectChange as error:
        return ChangeResult(change_id=change_id, status="rejected", error=str(error))
    return result


def _timestamp(value: str, now: str, name: str) -> str:
    try:
        # Clamped, so a client clock running ahead cannot schedule or win in the future.
        return min(canonical_timestamp(value), now)
    except ValueError as error:
        raise _RejectChange(f"Invalid {name}: {error}") from error


def _validated[T: BaseModel](model: type[T], fields: dict[str, Any]) -> T:
    try:
        return model.model_validate(fields)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
        raise _RejectChange(f"Invalid fields: {problems}") from error


def _apply_review(db: Session, device_id: str, change: Change, now: str) -> ChangeResult:
    change_id = str(change.change_id)
    values = _validated(ReviewFields, change.fields)
    deleted_at = (
        None if change.deleted_at is None else _timestamp(change.deleted_at, now, "deleted_at")
    )
    current = db.get(Review, change.record_id)

    if current is None:
        current = Review(
            id=change.record_id,
            card_id=values.card_id,
            rating=values.rating,
            reviewed_at=_timestamp(values.reviewed_at, now, "reviewed_at"),
            duration_ms=values.duration_ms,
            device_id=device_id,
            updated_at=_timestamp(change.updated_at, now, "updated_at"),
            deleted_at=deleted_at,
            server_seq=next_seq(db),
        )
        db.add(current)
    elif deleted_at is not None and current.deleted_at is None:
        current.deleted_at = deleted_at
        current.updated_at = deleted_at
        current.server_seq = next_seq(db)
    elif deleted_at is None and current.deleted_at is not None:
        # The undo already reached the server. Return it, so the device catches up.
        return ChangeResult(
            change_id=change_id,
            status="superseded",
            server_seq=current.server_seq,
            record=_pull_review(current),
        )
    return ChangeResult(change_id=change_id, status="applied", server_seq=current.server_seq)


def _apply_card_flag(db: Session, device_id: str, change: Change, now: str) -> ChangeResult:
    change_id = str(change.change_id)
    values = _validated(CardFlagFields, change.fields)
    updated_at = _timestamp(change.updated_at, now, "updated_at")
    current = db.get(CardFlag, change.record_id)

    if current is not None:
        if current.suspended == values.suspended and current.updated_at == updated_at:
            return ChangeResult(
                change_id=change_id, status="applied", server_seq=current.server_seq
            )
        # The latest edit wins, and the higher change id breaks a tie.
        if (updated_at, change_id) < (current.updated_at, current.last_change_id):
            return ChangeResult(
                change_id=change_id,
                status="superseded",
                server_seq=current.server_seq,
                record=_pull_card_flag(current),
            )
        current.suspended = values.suspended
        current.updated_at = updated_at
        current.last_change_id = change_id
        current.last_device_id = device_id
        current.server_seq = next_seq(db)
    else:
        current = CardFlag(
            id=change.record_id,
            suspended=values.suspended,
            updated_at=updated_at,
            last_change_id=change_id,
            last_device_id=device_id,
            server_seq=next_seq(db),
        )
        db.add(current)
    return ChangeResult(change_id=change_id, status="applied", server_seq=current.server_seq)


def change_request_id(record_id: str, created_at: str) -> str:
    """Stable, so exporting the same request twice can be detected."""
    return f"cr-{created_at[:10].replace('-', '')}-{record_id.replace('-', '')[:8]}"


def _apply_change_request(db: Session, device_id: str, change: Change, now: str) -> ChangeResult:
    change_id = str(change.change_id)
    values = _validated(ChangeRequestFields, change.fields)
    request = values.request.strip()
    if not request:
        raise _RejectChange("Invalid fields: request: must not be blank")
    if db.get(ChangeRequest, change.record_id) is None:
        created_at = _timestamp(values.created_at, now, "created_at")
        db.add(
            ChangeRequest(
                id=change.record_id,
                request_id=change_request_id(change.record_id, created_at),
                card_id=values.card_id,
                request=request,
                created_at=created_at,
                device_id=device_id,
                exported_at=None,
            )
        )
    # Requests are not pulled by other devices, so they need no sequence number.
    return ChangeResult(change_id=change_id, status="applied", server_seq=None)


_APPLY: dict[str, Callable[[Session, str, Change, str], ChangeResult]] = {
    "reviews": _apply_review,
    "card_flags": _apply_card_flag,
    "change_requests": _apply_change_request,
}


def _pull_card(card: Card) -> PulledRecord:
    return PulledRecord(
        table="cards",
        record_id=card.id,
        server_seq=card.server_seq,
        updated_at=card.updated_at,
        deleted_at=card.deleted_at,
        fields={
            "course": card.course,
            "chapter_no": card.chapter_no,
            "chapter_title": card.chapter_title,
            "section": card.section,
            "source": card.source,
            "kind": card.kind,
            "question": card.question,
            "answer": card.answer,
            "tags": json.loads(card.tags_json),
            "position": card.position,
            "deck_file": card.deck_file,
        },
    )


def _pull_review(review: Review) -> PulledRecord:
    return PulledRecord(
        table="reviews",
        record_id=review.id,
        server_seq=review.server_seq,
        updated_at=review.updated_at,
        deleted_at=review.deleted_at,
        fields={
            "card_id": review.card_id,
            "rating": review.rating,
            "reviewed_at": review.reviewed_at,
            "duration_ms": review.duration_ms,
        },
    )


def _pull_card_flag(flag: CardFlag) -> PulledRecord:
    return PulledRecord(
        table="card_flags",
        record_id=flag.id,
        server_seq=flag.server_seq,
        updated_at=flag.updated_at,
        deleted_at=None,
        fields={"suspended": flag.suspended},
    )


def _read_page(db: Session, cursor: int) -> tuple[list[PulledRecord], int, bool]:
    """Every record newer than the cursor, tombstones included, oldest first."""
    versions = union_all(
        select(literal("cards").label("tbl"), Card.id, Card.server_seq).where(
            Card.server_seq > cursor
        ),
        select(literal("reviews").label("tbl"), Review.id, Review.server_seq).where(
            Review.server_seq > cursor
        ),
        select(literal("card_flags").label("tbl"), CardFlag.id, CardFlag.server_seq).where(
            CardFlag.server_seq > cursor
        ),
    ).subquery()
    rows = db.execute(
        select(versions.c.tbl, versions.c.id, versions.c.server_seq)
        .order_by(versions.c.server_seq)
        .limit(PAGE_SIZE + 1)
    ).all()
    has_more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]

    ids: dict[str, list[str]] = {"cards": [], "reviews": [], "card_flags": []}
    for table, record_id, _seq in rows:
        ids[table].append(record_id)
    by_key: dict[tuple[str, str], PulledRecord] = {}
    for card in db.scalars(select(Card).where(Card.id.in_(ids["cards"]))):
        by_key[("cards", card.id)] = _pull_card(card)
    for review in db.scalars(select(Review).where(Review.id.in_(ids["reviews"]))):
        by_key[("reviews", review.id)] = _pull_review(review)
    for flag in db.scalars(select(CardFlag).where(CardFlag.id.in_(ids["card_flags"]))):
        by_key[("card_flags", flag.id)] = _pull_card_flag(flag)

    records = [by_key[(table, record_id)] for table, record_id, _seq in rows]
    next_cursor = records[-1].server_seq if records else cursor
    return records, next_cursor, has_more


def count_records(db: Session) -> dict[str, int]:
    return {
        "cards in decks": db.scalar(
            select(func.count()).select_from(Card).where(Card.deleted_at.is_(None))
        )
        or 0,
        "cards removed from decks": db.scalar(
            select(func.count()).select_from(Card).where(Card.deleted_at.is_not(None))
        )
        or 0,
        "reviews": db.scalar(
            select(func.count()).select_from(Review).where(Review.deleted_at.is_(None))
        )
        or 0,
        "suspended cards": db.scalar(
            select(func.count()).select_from(CardFlag).where(CardFlag.suspended.is_(True))
        )
        or 0,
        "change requests": db.scalar(select(func.count()).select_from(ChangeRequest)) or 0,
    }
