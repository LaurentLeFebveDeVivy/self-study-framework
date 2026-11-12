"""Whatever order, batching and retries changes arrive in, the server ends in the same state."""

import tempfile
from itertools import pairwise
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from flashcards.config import Settings
from flashcards.db.migrate import ensure_initialized
from flashcards.main import create_app

from .conftest import Device, add_device, flag, review, write_deck

CARDS = ["demo-01-0001", "demo-01-0002"]


@st.composite
def histories(draw: st.DrawFn) -> list[dict[str, Any]]:
    """Changes two devices could have made offline: reviews, undos and flag edits."""
    changes: list[dict[str, Any]] = []
    for index in range(draw(st.integers(1, 6))):
        record_id = str(UUID(int=index + 1))
        at = f"2026-01-01T10:{index:02d}:00.000Z"
        card = draw(st.sampled_from(CARDS))
        rating = draw(st.integers(1, 4))
        changes.append(review(card, rating, record_id=record_id, reviewed_at=at))
        if draw(st.booleans()):
            undone = review(card, rating, record_id=record_id, reviewed_at=at)
            changes.append({**undone, "deleted_at": f"2026-01-01T11:{index:02d}:00.000Z"})
    for index in range(draw(st.integers(0, 4))):
        changes.append(
            flag(
                draw(st.sampled_from(CARDS)),
                draw(st.booleans()),
                updated_at=f"2026-01-02T10:0{draw(st.integers(0, 3))}:00.000Z",
                change_id=str(UUID(int=1000 + index)),
            )
        )
    return changes


def _final_state(deliveries: list[list[dict[str, Any]]]) -> dict[tuple[str, str], Any]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        write_deck(root / "decks")
        config = Settings(
            data_dir=root / "data",
            frontend_dist=root / "dist",
            decks_dir=root / "decks",
            change_requests_file=root / "decks" / "change_requests.jsonl",
        )
        ensure_initialized(config)
        app = create_app(config)
        with TestClient(app) as client:
            senders = [Device(client, add_device(config, name)) for name in ("phone", "laptop")]
            for index, batch in enumerate(deliveries):
                senders[index % 2].sync(batch)
            reader = Device(client, add_device(config, "reader"))
            reader.pull_all()
        app.state.engine.dispose()
    return {
        key: (record["fields"], record["deleted_at"] is not None)
        for key, record in reader.records.items()
        if key[0] != "cards"
    }


@settings(max_examples=25, deadline=None)
@given(history=histories(), data=st.data())
def test_any_delivery_order_converges(history: list[dict[str, Any]], data: st.DataObject) -> None:
    # Retries resend changes, and devices deliver them in any order and grouping.
    resent = history + data.draw(st.lists(st.sampled_from(history), max_size=4))
    shuffled = data.draw(st.permutations(resent))
    cuts = sorted(data.draw(st.sets(st.integers(1, max(1, len(shuffled) - 1)), max_size=3)))
    batches = [shuffled[start:end] for start, end in pairwise([0, *cuts, len(shuffled)])]

    assert _final_state([batch for batch in batches if batch]) == _final_state([history])
