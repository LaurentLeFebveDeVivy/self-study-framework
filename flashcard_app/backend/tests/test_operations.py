import subprocess
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from flashcards.backup import BACKUP_BRANCH, BackupError, restore_snapshot, run_backup
from flashcards.config import Settings
from flashcards.db.migrate import create_snapshot
from flashcards.main import create_app

from .conftest import Device, add_device, review


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    work = tmp_path / "repo"
    git(tmp_path, "init", "--bare", str(remote))
    git(tmp_path, "init", "-b", "main", str(work))
    git(work, "config", "user.name", "Test")
    git(work, "config", "user.email", "test@example.com")
    (work / "code.txt").write_text("code")
    git(work, "add", ".")
    git(work, "commit", "-m", "code")
    git(work, "remote", "add", "origin", str(remote))
    git(work, "push", "-u", "origin", "main")
    return work


def test_migrations_match_the_models(settings: Settings) -> None:
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "migrations")
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{settings.db_path}")
    command.check(config)


def test_backup_commits_to_orphan_branch_and_pushes(settings: Settings, repo: Path) -> None:
    first = run_backup(settings, repo)
    assert first.committed and first.pushed

    # The development checkout and its history are untouched.
    assert git(repo, "branch", "--show-current") == "main"
    assert git(repo, "log", "--format=%s", "main") == "code"
    assert git(repo, "status", "--short") == ""
    assert (
        subprocess.run(
            ["git", "merge-base", "main", BACKUP_BRANCH], cwd=repo, capture_output=True
        ).returncode
        != 0
    )
    assert git(repo, "ls-remote", "origin", BACKUP_BRANCH) != ""
    assert git(repo, "ls-tree", "--name-only", BACKUP_BRANCH) == "flashcards.db"


def test_unchanged_data_makes_no_new_commit(settings: Settings, repo: Path) -> None:
    run_backup(settings, repo)
    second = run_backup(settings, repo)
    assert not second.committed
    assert not second.pushed
    assert git(repo, "rev-list", "--count", BACKUP_BRANCH) == "2"


def test_changed_data_makes_a_new_commit(settings: Settings, repo: Path) -> None:
    run_backup(settings, repo)
    add_device(settings, "phone")
    assert run_backup(settings, repo).committed
    assert git(repo, "rev-list", "--count", BACKUP_BRANCH) == "3"


def test_failed_push_keeps_the_commit_and_retries(settings: Settings, repo: Path) -> None:
    good_url = git(repo, "remote", "get-url", "origin")
    git(repo, "remote", "set-url", "origin", str(repo.parent / "missing.git"))
    failed = run_backup(settings, repo)
    assert failed.committed and not failed.pushed
    assert "Push failed" in failed.message

    git(repo, "remote", "set-url", "origin", good_url)
    retried = run_backup(settings, repo)
    assert not retried.committed and retried.pushed
    assert git(repo, "ls-remote", "origin", BACKUP_BRANCH) != ""


def test_backup_refuses_a_public_github_repository(
    settings: Settings, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Response:
        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def read(self) -> bytes:
            return b'{"private": false}'

    good_url = git(repo, "remote", "get-url", "origin")
    git(repo, "config", "url." + good_url + ".pushInsteadOf", "git@github.com:me/public.git")
    git(repo, "remote", "set-url", "origin", "git@github.com:me/public.git")

    def fake_urlopen(*_args: object, **_kwargs: object) -> Response:
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(BackupError, match="public repository"):
        run_backup(settings, repo)
    assert git(repo, "ls-remote", good_url, BACKUP_BRANCH) == ""


def test_restore_rotates_the_epoch_and_devices_recover_newer_reviews(
    settings: Settings, tmp_path: Path
) -> None:
    token = add_device(settings, "phone")
    before = review(record_id="00000000-0000-4000-8000-000000000001")
    after = review(record_id="00000000-0000-4000-8000-000000000002")

    app = create_app(settings)
    with TestClient(app) as http:
        device = Device(http, token)
        device.sync([before])
        snapshot = tmp_path / "snap.db"
        create_snapshot(settings.db_path, snapshot)
        device.sync([after])
        old_epoch = device.epoch
        old_cursor = device.cursor
    app.state.engine.dispose()

    new_epoch = restore_snapshot(settings, snapshot)
    assert new_epoch != old_epoch

    with TestClient(create_app(settings)) as http:
        device = Device(http, token)
        device.epoch = old_epoch
        device.cursor = old_cursor
        # A stale epoch applies nothing and tells the device to reset.
        stale = device.sync([after])
        assert stale["epoch"] == new_epoch
        assert stale["results"] == []
        assert stale["next_cursor"] == 0

        # The device re-sends all its reviews. The one the server kept is not duplicated.
        body = device.sync([before, after])
        assert [result["status"] for result in body["results"]] == ["applied", "applied"]
        fresh = Device(http, add_device(settings, "new"))
        fresh.pull_all()
        reviews = {key[1] for key in fresh.records if key[0] == "reviews"}
        assert reviews == {before["record_id"], after["record_id"]}


def test_restore_onto_a_new_mac(settings: Settings, tmp_path: Path) -> None:
    snapshot = tmp_path / "snap.db"
    create_snapshot(settings.db_path, snapshot)
    fresh = Settings(
        data_dir=tmp_path / "new-mac" / "Flashcards",
        frontend_dist=settings.frontend_dist,
        decks_dir=settings.decks_dir,
        change_requests_file=settings.change_requests_file,
        port=58445,
    )

    restore_snapshot(fresh, snapshot)

    assert fresh.db_path.is_file()


def test_restore_refuses_while_server_is_listening(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def listening(_: Settings) -> bool:
        return True

    monkeypatch.setattr("flashcards.backup._server_is_listening", listening)
    with pytest.raises(BackupError, match="Stop it first"):
        restore_snapshot(settings, tmp_path / "any.db")


def test_path_traversal_cannot_escape_dist(client: TestClient, settings: Settings) -> None:
    secret = settings.frontend_dist.parent / "secret.txt"
    secret.write_text("secret")
    response = client.get("/%2e%2e/secret.txt")
    assert "secret" not in response.text
