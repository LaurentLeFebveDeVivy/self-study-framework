"""SQLAlchemy models for the schema in design doc 0001, section 4."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, MetaData, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    token_sha256: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[str | None] = mapped_column(Text)


class SyncMeta(Base):
    """A single row: the epoch identifies this database's history, last_seq its version."""

    __tablename__ = "sync_meta"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    epoch: Mapped[str] = mapped_column(Text)
    last_seq: Mapped[int] = mapped_column(Integer)


class DeckState(Base):
    """A single row: what the last ingest saw, so unchanged decks are not parsed again."""

    __tablename__ = "deck_state"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(Text)
    errors_json: Mapped[str] = mapped_column(Text)
    ingested_at: Mapped[str] = mapped_column(Text)


class Card(Base):
    """Written only by ingest. deleted_at marks a card that is no longer in any deck."""

    __tablename__ = "cards"
    __table_args__ = (Index("ix_cards_deck", "course", "chapter_no", "position"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    course: Mapped[str] = mapped_column(Text)
    chapter_no: Mapped[int] = mapped_column(Integer)
    chapter_title: Mapped[str] = mapped_column(Text)
    section: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    tags_json: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    deck_file: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[str | None] = mapped_column(Text)
    server_seq: Mapped[int] = mapped_column(Integer, unique=True)


class Review(Base):
    """One rating of one card. Immutable apart from deleted_at, which an undo sets."""

    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 4", name="rating_range"),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_non_negative"),
        Index("ix_reviews_card", "card_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    # No foreign key: a review outlives its card, and may arrive before a restored deck.
    card_id: Mapped[str] = mapped_column(Text)
    rating: Mapped[int] = mapped_column(Integer)
    reviewed_at: Mapped[str] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    device_id: Mapped[str] = mapped_column(Text, ForeignKey("devices.id"))
    updated_at: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[str | None] = mapped_column(Text)
    server_seq: Mapped[int] = mapped_column(Integer, unique=True)


class CardFlag(Base):
    """Per-card settings made on a device. The latest edit wins."""

    __tablename__ = "card_flags"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    suspended: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[str] = mapped_column(Text)
    server_seq: Mapped[int] = mapped_column(Integer, unique=True)
    last_change_id: Mapped[str] = mapped_column(Text)
    last_device_id: Mapped[str] = mapped_column(Text, ForeignKey("devices.id"))


class ChangeRequest(Base):
    """A request to edit a card. Exported to change_requests.jsonl for /update-flashcards."""

    __tablename__ = "change_requests"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    request_id: Mapped[str] = mapped_column(Text, unique=True)
    card_id: Mapped[str] = mapped_column(Text)
    request: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    device_id: Mapped[str] = mapped_column(Text, ForeignKey("devices.id"))
    exported_at: Mapped[str | None] = mapped_column(Text)
