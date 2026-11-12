import json
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.sql.expression import Executable

from flashcards.config import Settings
from flashcards.db.models import ChangeRequest, SyncMeta
from flashcards.db.models import Device as DeviceModel
from flashcards.db.session import make_engine, make_session_factory
from flashcards.sync.schemas import PAGE_SIZE

from .conftest import DECK, Device, add_device, change_request, flag, review, write_deck


def _execute(settings: Settings, statement: Executable) -> None:
    engine = make_engine(settings.db_path)
    with make_session_factory(engine)() as db, db.begin():
        db.execute(statement)
    engine.dispose()


def test_health_is_public_and_sync_needs_a_token(client: TestClient) -> None:
    assert client.get("/api/v1/health").json()["status"] == "ok"
    body: dict[str, Any] = {"protocol_version": 1, "epoch": None, "cursor": 0, "changes": []}
    assert client.post("/api/v1/sync", json=body).status_code == 401
    wrong = {"Authorization": "Bearer nope"}
    assert client.post("/api/v1/sync", json=body, headers=wrong).status_code == 401


def test_revoked_device_is_refused(client: TestClient, settings: Settings) -> None:
    token = add_device(settings, "old")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/device", headers=headers).json()["name"] == "old"
    _execute(settings, update(DeviceModel).values(revoked_at="2026-01-01T00:00:00.000Z"))
    assert client.get("/api/v1/device", headers=headers).status_code == 401


def test_unsupported_protocol_and_oversized_batches(phone: Device) -> None:
    body: dict[str, Any] = {"protocol_version": 99, "epoch": None, "cursor": 0, "changes": []}
    response = phone.client.post("/api/v1/sync", json=body, headers=phone.headers)
    assert response.status_code == 426

    body = {
        "protocol_version": 1,
        "epoch": None,
        "cursor": 0,
        "changes": [review() for _ in range(501)],
    }
    response = phone.client.post("/api/v1/sync", json=body, headers=phone.headers)
    assert response.status_code == 413


def test_first_sync_pulls_cards(phone: Device) -> None:
    body = phone.sync()

    assert body["deck_errors"] == []
    cards = {record["record_id"]: record for record in body["changes"]}
    assert set(cards) == {"demo-01-0001", "demo-01-0002"}
    first = cards["demo-01-0001"]
    assert first["table"] == "cards"
    assert first["deleted_at"] is None
    assert first["fields"]["question"] == "What is one?"
    assert first["fields"]["tags"] == ["numbers"]
    assert first["fields"]["deck_file"] == "demo/01_basics.md"
    assert body["next_cursor"] == max(record["server_seq"] for record in body["changes"])
    assert phone.sync()["changes"] == []


def test_reviews_reach_other_devices_once(phone: Device, laptop: Device) -> None:
    phone.pull_all()
    laptop.pull_all()
    sent = review(rating=4)

    first = phone.sync([sent])["results"][0]
    replay = phone.sync([sent])["results"][0]

    assert first["status"] == "applied"
    assert replay == first
    pulled = laptop.sync()["changes"]
    assert [record["record_id"] for record in pulled] == [sent["record_id"]]
    assert pulled[0]["fields"] == sent["fields"]
    assert pulled[0]["deleted_at"] is None


def test_undo_deletes_a_review_for_good(phone: Device, laptop: Device) -> None:
    sent = review()
    phone.sync([sent])
    laptop.pull_all()

    undo = {**review(record_id=sent["record_id"]), "deleted_at": "2026-01-01T10:01:00.000Z"}
    assert phone.sync([undo])["results"][0]["status"] == "applied"
    pulled = laptop.sync()["changes"]
    assert pulled[0]["deleted_at"] == "2026-01-01T10:01:00.000Z"

    # A device that never saw the undo cannot bring the review back.
    stale = laptop.sync([review(record_id=sent["record_id"])])["results"][0]
    assert stale["status"] == "superseded"
    assert stale["record"]["deleted_at"] == "2026-01-01T10:01:00.000Z"


def test_undo_before_the_first_sync_stores_a_tombstone(phone: Device, laptop: Device) -> None:
    sent = {**review(), "deleted_at": "2026-01-01T10:01:00.000Z"}
    assert phone.sync([sent])["results"][0]["status"] == "applied"
    laptop.pull_all()
    assert laptop.records[("reviews", sent["record_id"])]["deleted_at"] is not None


def test_invalid_change_is_rejected_without_blocking_the_batch(phone: Device) -> None:
    bad = review(rating=7)
    good = review()
    results = phone.sync([bad, good])["results"]

    assert results[0]["status"] == "rejected"
    assert "rating" in results[0]["error"]
    assert results[1]["status"] == "applied"
    bad_time = review(reviewed_at="yesterday")
    assert phone.sync([bad_time])["results"][0]["status"] == "rejected"


def test_future_review_times_are_clamped(phone: Device, laptop: Device) -> None:
    sent = review(reviewed_at="2999-01-01T00:00:00.000Z")
    phone.sync([sent])
    laptop.pull_all()
    stored = laptop.records[("reviews", sent["record_id"])]["fields"]["reviewed_at"]
    assert stored < "2999"


def test_card_flags_keep_the_latest_edit(phone: Device, laptop: Device) -> None:
    later = flag("demo-01-0001", True, updated_at="2026-01-02T10:00:00.000Z")
    earlier = flag("demo-01-0001", False, updated_at="2026-01-01T10:00:00.000Z")

    assert phone.sync([later])["results"][0]["status"] == "applied"
    result = laptop.sync([earlier])["results"][0]

    assert result["status"] == "superseded"
    assert result["record"]["fields"] == {"suspended": True}
    assert laptop.records[("card_flags", "demo-01-0001")]["fields"] == {"suspended": True}


def test_card_flag_ties_go_to_the_higher_change_id(phone: Device, laptop: Device) -> None:
    at = "2026-01-02T10:00:00.000Z"
    low = flag("demo-01-0001", True, updated_at=at, change_id=str(UUID(int=1)))
    high = flag("demo-01-0001", False, updated_at=at, change_id=str(UUID(int=2**128 - 1)))

    phone.sync([high])
    assert laptop.sync([low])["results"][0]["status"] == "superseded"
    phone.sync()
    assert phone.sync([low])["results"][0]["status"] == "superseded"


def test_change_requests_are_exported_once(phone: Device, settings: Settings) -> None:
    phone.pull_all()
    sent = change_request(text="  Mention that one is odd.  ")

    phone.sync([sent])
    phone.sync([sent])

    lines = settings.change_requests_file.read_text().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry == {
        "request_id": f"cr-20260102-{sent['record_id'].replace('-', '')[:8]}",
        "card_id": "demo-01-0001",
        "source_file": "content/flashcards/demo/01_basics.md",
        "request": "Mention that one is odd.",
        "created_at": "2026-01-02T09:00:00.000Z",
        "status": "open",
        "applied_at": None,
        "note": None,
    }


def test_export_survives_a_crash_after_writing(phone: Device, settings: Settings) -> None:
    settings.change_requests_file.write_text('{"request_id": "cr-old", "status": "applied"}')
    phone.sync([change_request()])
    # As if the server stopped after appending but before marking the request exported.
    _execute(settings, update(ChangeRequest).values(exported_at=None))

    phone.sync()

    lines = settings.change_requests_file.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["request_id"] == "cr-old"


def test_blank_change_request_is_rejected(phone: Device) -> None:
    result = phone.sync([change_request(text="   ")])["results"][0]
    assert result["status"] == "rejected"


def test_deck_edits_reach_devices_at_the_next_sync(phone: Device, settings: Settings) -> None:
    phone.pull_all()
    write_deck(settings.decks_dir, DECK.replace("The number after zero.", "Zero plus one."))

    body = phone.sync()

    assert [record["record_id"] for record in body["changes"]] == ["demo-01-0001"]
    assert body["changes"][0]["fields"]["answer"] == "Zero plus one."

    write_deck(settings.decks_dir, DECK.replace("kind: recall", "kind: wrong"))
    body = phone.sync()
    assert body["changes"] == []
    assert body["deck_errors"] == ["demo/01_basics.md: card demo-01-0001 has invalid kind 'wrong'"]


def test_pulls_are_paged(phone: Device, laptop: Device) -> None:
    for _ in range(3):
        phone.sync([review() for _ in range(PAGE_SIZE // 2)])

    first = laptop.sync()
    assert first["has_more"] is True
    assert len(first["changes"]) == PAGE_SIZE
    laptop.pull_all()
    reviews = [key for key in laptop.records if key[0] == "reviews"]
    assert len(reviews) == 3 * (PAGE_SIZE // 2)


def test_a_new_epoch_applies_nothing(phone: Device, settings: Settings) -> None:
    phone.pull_all()
    _execute(settings, update(SyncMeta).values(epoch="restored"))

    body = phone.sync([review()])

    assert body["epoch"] == "restored"
    assert body["results"] == []
    assert body["next_cursor"] == 0


def test_serves_the_app_shell_with_cache_headers(client: TestClient) -> None:
    index = client.get("/study")
    assert index.text == "<html>app shell</html>"
    assert index.headers["cache-control"] == "no-cache"
    assert client.get("/sw.js").headers["cache-control"] == "no-cache"
    asset = client.get("/assets/app-abc123.js")
    assert "immutable" in asset.headers["cache-control"]
    assert client.get("/api/v1/unknown").status_code == 404
