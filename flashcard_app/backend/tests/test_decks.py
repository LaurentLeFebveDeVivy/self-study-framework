import json
import textwrap
from pathlib import Path

import pytest
from sqlalchemy import select

from flashcards.config import DEFAULT_DECKS_DIR, Settings
from flashcards.db.models import Card
from flashcards.db.session import make_engine, make_session_factory
from flashcards.decks.ingest import IngestResult, ingest_if_changed
from flashcards.decks.parser import DeckError, deck_files, parse_deck

from .conftest import DECK, write_deck


def _ingest(settings: Settings, *, force: bool = False) -> IngestResult:
    engine = make_engine(settings.db_path)
    try:
        with make_session_factory(engine)() as db, db.begin():
            return ingest_if_changed(db, settings.decks_dir, force=force)
    finally:
        engine.dispose()


def _cards(settings: Settings) -> dict[str, Card]:
    engine = make_engine(settings.db_path)
    try:
        with make_session_factory(engine)() as db:
            return {card.id: card for card in db.scalars(select(Card))}
    finally:
        engine.dispose()


def test_parses_cards_with_metadata(tmp_path: Path) -> None:
    cards = parse_deck(write_deck(tmp_path))

    assert [card.id for card in cards] == ["demo-01-0001", "demo-01-0002"]
    first, second = cards
    assert first.course == "demo"
    assert first.chapter_no == 1
    assert first.chapter_title == "Basics"
    assert first.section == "1. First Section"
    assert first.source == "1.1"
    assert first.question == "What is one?"
    assert first.answer == "The number after zero."
    assert first.tags == ("numbers",)
    assert second.kind == "explain"
    assert second.tags == ("numbers", "math")
    assert second.answer == "- It follows one.\n- It is even."
    assert second.position == 1


def test_question_body_before_answer_separator(tmp_path: Path) -> None:
    deck = textwrap.dedent(
        """\
        ---
        course: demo
        chapter: 1
        ---
        # Basics

        ## 1. Code

        ### Q: What does this print?
        id: demo-01-0001
        source: 1.1
        kind: recall
        tags: code

        ```python
        ### not a heading
        print(1)
        ```

        A:

        It prints `1`.
        """
    )
    [card] = parse_deck(write_deck(tmp_path, deck))

    assert card.question.startswith("What does this print?\n\n```python\n### not a heading")
    assert card.answer == "It prints `1`."


@pytest.mark.parametrize(
    ("replace", "by", "message"),
    [
        ("id: demo-01-0001", "id: wrong", "malformed id"),
        ("kind: recall", "kind: other", "invalid kind"),
        ("# Basics", "", "missing '# <chapter title>'"),
        ("chapter: 1", "chapter: one", "must be an integer"),
        ("The number after zero.", "", "empty answer"),
    ],
)
def test_rejects_malformed_decks(tmp_path: Path, replace: str, by: str, message: str) -> None:
    path = write_deck(tmp_path, DECK.replace(replace, by))
    with pytest.raises(DeckError, match=message):
        parse_deck(path)


def test_finds_decks_of_courses_grouped_under_topics(tmp_path: Path) -> None:
    flat = write_deck(tmp_path)
    course = "agentic_engineering/coding_agents"
    nested = write_deck(tmp_path, name=f"{course}/01_model.md")
    write_deck(tmp_path, "- Q: What is one?\n", name="demo/raw/01_basics.md")
    write_deck(tmp_path, "- Q: What goes in?\n", name=f"{course}/raw/01_model.md")
    write_deck(tmp_path, name="01_loose.md")

    assert deck_files(tmp_path) == [nested, flat]


def test_every_real_deck_parses() -> None:
    """The app and tools/lint.py parse the same files, so their rules must not drift apart."""
    paths = deck_files(DEFAULT_DECKS_DIR)
    assert paths, f"No decks found in {DEFAULT_DECKS_DIR}"
    ids: set[str] = set()
    for path in paths:
        for card in parse_deck(path):
            assert card.id not in ids, f"{card.id} appears twice"
            ids.add(card.id)


def test_ingest_adds_then_skips_unchanged_decks(settings: Settings) -> None:
    first = _ingest(settings)
    assert (first.added, first.updated, first.retired) == (2, 0, 0)
    assert _ingest(settings).skipped
    forced = _ingest(settings, force=True)
    assert (forced.added, forced.updated, forced.unchanged) == (0, 0, 2)


def test_ingest_updates_retires_and_restores_cards(settings: Settings) -> None:
    _ingest(settings)
    before = _cards(settings)

    write_deck(settings.decks_dir, DECK.replace("The number after zero.", "Zero plus one."))
    result = _ingest(settings)
    assert (result.added, result.updated, result.unchanged) == (0, 1, 1)
    after = _cards(settings)
    assert after["demo-01-0001"].answer == "Zero plus one."
    assert after["demo-01-0001"].server_seq > before["demo-01-0001"].server_seq
    assert json.loads(after["demo-01-0002"].tags_json) == ["numbers", "math"]

    without_second = DECK.split("### Q: Explain two.")[0]
    write_deck(settings.decks_dir, without_second)
    removed = _ingest(settings)
    assert (removed.updated, removed.retired) == (1, 1)
    assert _cards(settings)["demo-01-0002"].deleted_at is not None

    write_deck(settings.decks_dir, DECK)
    restored = _ingest(settings)
    assert (restored.updated, restored.unchanged) == (1, 1)
    assert _cards(settings)["demo-01-0002"].deleted_at is None


def test_broken_deck_keeps_its_cards(settings: Settings) -> None:
    _ingest(settings)
    write_deck(settings.decks_dir, DECK.replace("kind: recall", "kind: broken"))

    result = _ingest(settings)

    assert result.retired == 0
    assert result.errors == ["demo/01_basics.md: card demo-01-0001 has invalid kind 'broken'"]
    assert all(card.deleted_at is None for card in _cards(settings).values())


def test_duplicate_ids_are_reported(settings: Settings) -> None:
    write_deck(settings.decks_dir, DECK.replace("chapter: 1", "chapter: 2"), "demo/02_copy.md")

    result = _ingest(settings)

    assert result.added == 2
    assert any("demo-01-0001 is also used in demo/01_basics.md" in error for error in result.errors)


def test_missing_deck_directory_retires_nothing(settings: Settings, tmp_path: Path) -> None:
    _ingest(settings)
    moved = Settings(
        data_dir=settings.data_dir,
        frontend_dist=settings.frontend_dist,
        decks_dir=tmp_path / "missing",
        change_requests_file=settings.change_requests_file,
    )

    result = _ingest(moved)

    assert result.errors and "does not exist" in result.errors[0]
    assert all(card.deleted_at is None for card in _cards(settings).values())
