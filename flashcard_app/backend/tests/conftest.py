import textwrap
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from flashcards.auth import create_device
from flashcards.config import Settings
from flashcards.db.migrate import ensure_initialized
from flashcards.db.session import make_engine, make_session_factory
from flashcards.main import create_app

DECK = textwrap.dedent(
    """\
    ---
    course: demo
    chapter: 1
    ---
    # Basics

    ## 1. First Section

    ### Q: What is one?
    id: demo-01-0001
    source: 1.1
    kind: recall
    tags: numbers

    The number after zero.

    ### Q: Explain two.
    id: demo-01-0002
    source: 1.2
    kind: explain
    tags: numbers, math

    - It follows one.
    - It is even.
    """
)


def write_deck(decks_dir: Path, text: str = DECK, name: str = "demo/01_basics.md") -> Path:
    path = decks_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def add_device(settings: Settings, name: str) -> str:
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db, db.begin():
        _, token = create_device(db, name)
    engine.dispose()
    return token


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app shell</html>")
    (dist / "sw.js").write_text("// service worker")
    (dist / "manifest.webmanifest").write_text("{}")
    (dist / "assets" / "app-abc123.js").write_text("// bundle")
    decks = tmp_path / "decks"
    write_deck(decks)
    resolved = Settings(
        data_dir=tmp_path / "data",
        frontend_dist=dist,
        decks_dir=decks,
        change_requests_file=decks / "change_requests.jsonl",
        port=58444,
    )
    ensure_initialized(resolved)
    return resolved


class Device:
    """A minimal sync client, sending the wire format directly."""

    def __init__(self, client: TestClient, token: str) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}
        self.epoch: str | None = None
        self.cursor = 0
        self.records: dict[tuple[str, str], dict[str, Any]] = {}

    def sync(self, changes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        response = self.client.post(
            "/api/v1/sync",
            headers=self.headers,
            json={
                "protocol_version": 1,
                "epoch": self.epoch,
                "cursor": self.cursor,
                "changes": changes or [],
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        self.epoch = body["epoch"]
        self.cursor = body["next_cursor"]
        for record in body["changes"]:
            self.records[(record["table"], record["record_id"])] = record
        return body

    def pull_all(self) -> None:
        while self.sync()["has_more"]:
            pass


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def phone(client: TestClient, settings: Settings) -> Device:
    return Device(client, add_device(settings, "phone"))


@pytest.fixture
def laptop(client: TestClient, settings: Settings) -> Device:
    return Device(client, add_device(settings, "laptop"))


def review(
    card_id: str = "demo-01-0001",
    rating: int = 3,
    *,
    record_id: str | None = None,
    reviewed_at: str = "2026-01-01T10:00:00.000Z",
    deleted_at: str | None = None,
) -> dict[str, Any]:
    return {
        "change_id": str(uuid4()),
        "table": "reviews",
        "record_id": record_id or str(uuid4()),
        "updated_at": reviewed_at,
        "deleted_at": deleted_at,
        "fields": {
            "card_id": card_id,
            "rating": rating,
            "reviewed_at": reviewed_at,
            "duration_ms": 4200,
        },
    }


def flag(
    card_id: str,
    suspended: bool,
    *,
    updated_at: str = "2026-01-01T10:00:00.000Z",
    change_id: str | None = None,
) -> dict[str, Any]:
    return {
        "change_id": change_id or str(uuid4()),
        "table": "card_flags",
        "record_id": card_id,
        "updated_at": updated_at,
        "fields": {"suspended": suspended},
    }


def change_request(
    card_id: str = "demo-01-0001",
    text: str = "Mention that one is odd.",
    *,
    record_id: str | None = None,
) -> dict[str, Any]:
    return {
        "change_id": str(uuid4()),
        "table": "change_requests",
        "record_id": record_id or str(uuid4()),
        "updated_at": "2026-01-02T09:00:00.000Z",
        "fields": {
            "card_id": card_id,
            "request": text,
            "created_at": "2026-01-02T09:00:00.000Z",
        },
    }
