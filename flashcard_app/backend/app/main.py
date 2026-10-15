"""FastAPI backend for the local flashcard app."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from . import db, ingest, scheduler

# Repository root: <repo>/flashcard_app/backend/app/main.py -> parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FLASHCARDS_DIR = REPO_ROOT / "content" / "flashcards"
CHANGE_REQUESTS_FILE = DEFAULT_FLASHCARDS_DIR / "change_requests.jsonl"

app = FastAPI(title="Flashcards API")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def flashcards_dir() -> Path:
    return Path(os.environ.get("FLASHCARDS_DIR", DEFAULT_FLASHCARDS_DIR))


def change_requests_file() -> Path:
    return Path(os.environ.get("CHANGE_REQUESTS_FILE", flashcards_dir() / "change_requests.jsonl"))


def card_row_to_dict(row) -> dict:
    d = dict(row)
    d["tags"] = [t for t in (d.get("tags") or "").split(",") if t]
    d["suspended"] = bool(d["suspended"])
    if d.get("last_correct") is not None:
        d["last_correct"] = bool(d["last_correct"])
    return d


class ReviewRequest(BaseModel):
    card_id: int
    rating: int  # 0=again 1=hard 2=good 3=easy


class IngestRequest(BaseModel):
    paths: list[str] | None = None


class SuspendRequest(BaseModel):
    suspended: bool


class ChangeRequest(BaseModel):
    request: str


def scope_where(course: str | None, chapter: str | None, section: str | None,
                where: list[str], params: list) -> None:
    if course:
        where.append("course = ?"); params.append(course)
    if chapter:
        where.append("chapter = ?"); params.append(chapter)
    if section:
        where.append("section = ?"); params.append(section)


@app.get("/api/chapters")
def chapters():
    """Chapters (ordered by course, chapter number) and their sections with counts."""
    conn = db.connect()
    try:
        rows = conn.execute(
            """SELECT course, chapter_no, chapter, section,
                      COUNT(*) AS total,
                      SUM(last_reviewed_at IS NULL) AS new,
                      SUM(due_at <= ? AND suspended = 0) AS due,
                      SUM(last_correct = 0) AS wrong
               FROM cards
               GROUP BY course, chapter_no, chapter, section
               ORDER BY course, chapter_no, chapter, MIN(id)""",
            (now_iso(),),
        ).fetchall()
    finally:
        conn.close()
    out: dict[tuple, dict] = {}
    for r in rows:
        key = (r["course"], r["chapter"])
        ch = out.setdefault(key, {
            "course": r["course"], "chapter_no": r["chapter_no"], "chapter": r["chapter"],
            "total": 0, "new": 0, "due": 0, "wrong": 0, "sections": [],
        })
        sec = {k: (r[k] or 0) for k in ("total", "new", "due", "wrong")}
        ch["sections"].append({"section": r["section"], **sec})
        for k in ("total", "new", "due", "wrong"):
            ch[k] += sec[k]
    return list(out.values())


@app.get("/api/cards")
def list_cards(course: str | None = None, chapter: str | None = None,
               section: str | None = None, search: str | None = None, limit: int = 500):
    """Browse cards with their stats, optionally filtered."""
    where, params = ["1=1"], []
    scope_where(course, chapter, section, where, params)
    if search:
        where.append("(question LIKE ? OR answer LIKE ? OR tags LIKE ? OR card_uid LIKE ?)")
        params.extend([f"%{search}%"] * 4)
    conn = db.connect()
    try:
        rows = conn.execute(
            f"""SELECT * FROM cards WHERE {' AND '.join(where)}
                ORDER BY course, chapter_no, chapter, id LIMIT ?""",
            (*params, limit),
        ).fetchall()
    finally:
        conn.close()
    return [card_row_to_dict(r) for r in rows]


@app.get("/api/study/queue")
def study_queue(mode: str = "due", course: str | None = None, chapter: str | None = None,
                section: str | None = None, limit: int = 30):
    """Cards to study. Modes:
    - due:   cards whose due date has passed (includes brand-new cards)
    - new:   never-reviewed cards
    - wrong: cards whose most recent review was rated 'Again'
    - all:   everything in the filter, shuffled (cramming)
    """
    where, params = ["suspended = 0"], []
    order = "ORDER BY RANDOM()"
    if mode == "due":
        where.append("due_at <= ?"); params.append(now_iso())
        order = "ORDER BY due_at"
    elif mode == "new":
        where.append("last_reviewed_at IS NULL")
        order = "ORDER BY id"
    elif mode == "wrong":
        where.append("last_correct = 0")
    elif mode != "all":
        raise HTTPException(400, f"unknown mode '{mode}'")
    scope_where(course, chapter, section, where, params)
    conn = db.connect()
    try:
        rows = conn.execute(
            f"SELECT * FROM cards WHERE {' AND '.join(where)} {order} LIMIT ?",
            (*params, limit),
        ).fetchall()
    finally:
        conn.close()
    return [card_row_to_dict(r) for r in rows]


@app.post("/api/review")
def post_review(req: ReviewRequest):
    """Record a review and reschedule the card (SM-2)."""
    if req.rating not in (0, 1, 2, 3):
        raise HTTPException(400, "rating must be 0..3")
    conn = db.connect()
    try:
        row = conn.execute("SELECT * FROM cards WHERE id = ?", (req.card_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "card not found")
        sched = scheduler.review(row["ease"], row["interval_days"],
                                 row["repetitions"], row["lapses"], req.rating)
        now = now_iso()
        correct = 1 if req.rating >= 1 else 0
        conn.execute(
            """UPDATE cards SET ease=?, interval_days=?, repetitions=?, lapses=?,
               due_at=?, last_reviewed_at=?, last_correct=? WHERE id=?""",
            (sched.ease, sched.interval_days, sched.repetitions, sched.lapses,
             sched.due_at, now, correct, req.card_id),
        )
        conn.execute(
            """INSERT INTO reviews (card_id, reviewed_at, rating, correct,
               interval_before, interval_after, ease_after)
               VALUES (?,?,?,?,?,?,?)""",
            (req.card_id, now, req.rating, correct,
             row["interval_days"], sched.interval_days, sched.ease),
        )
        conn.commit()
    finally:
        conn.close()
    return {"card_id": req.card_id, "due_at": sched.due_at,
            "interval_days": sched.interval_days, "ease": sched.ease}


@app.post("/api/cards/{card_id}/suspend")
def suspend_card(card_id: int, req: SuspendRequest):
    """Suspend/unsuspend a card so it never shows up in study queues."""
    conn = db.connect()
    try:
        cur = conn.execute("UPDATE cards SET suspended=? WHERE id=?",
                           (1 if req.suspended else 0, card_id))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(404, "card not found")
    finally:
        conn.close()
    return {"card_id": card_id, "suspended": req.suspended}


def _read_change_requests(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


@app.post("/api/cards/{card_id}/change_request")
def post_change_request(card_id: int, req: ChangeRequest):
    """Append a natural-language change request for a card to change_requests.jsonl.
    The /update-flashcards skill applies open requests later."""
    text = req.request.strip()
    if not text:
        raise HTTPException(400, "request must not be empty")
    conn = db.connect()
    try:
        row = conn.execute("SELECT card_uid, source_file FROM cards WHERE id = ?",
                           (card_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(404, "card not found")
    if not row["card_uid"]:
        raise HTTPException(409, "card has no framework id; re-ingest the deck first")
    path = change_requests_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    existing = _read_change_requests(path)
    seq = sum(1 for r in existing if str(r.get("request_id", "")).startswith(f"cr-{today}-")) + 1
    source_file = row["source_file"]
    try:
        source_file = str(Path(source_file).resolve().relative_to(REPO_ROOT))
    except ValueError:
        pass
    entry = {
        "request_id": f"cr-{today}-{seq:04d}",
        "card_id": row["card_uid"],
        "source_file": source_file,
        "request": text,
        "created_at": now_iso(),
        "status": "open",
        "applied_at": None,
        "note": None,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


@app.get("/api/change_requests")
def list_change_requests(status: str | None = "open"):
    """Change requests from change_requests.jsonl, filtered by status (default open)."""
    reqs = _read_change_requests(change_requests_file())
    if status:
        reqs = [r for r in reqs if r.get("status") == status]
    return reqs


@app.post("/api/ingest")
def post_ingest(req: IngestRequest):
    """Ingest flashcard decks (defaults to content/flashcards/, recursively)."""
    paths = [Path(p) for p in req.paths] if req.paths else [flashcards_dir()]
    for p in paths:
        if not p.exists():
            raise HTTPException(400, f"path does not exist: {p}")
    stats = ingest.ingest_paths(paths)
    return {"added": stats.added, "updated": stats.updated,
            "unchanged": stats.unchanged, "errors": stats.errors}


@app.get("/api/stats")
def stats():
    """Overall study statistics."""
    conn = db.connect()
    try:
        now = now_iso()
        totals = conn.execute(
            """SELECT COUNT(*) AS total,
                      SUM(last_reviewed_at IS NULL) AS new,
                      SUM(due_at <= ? AND suspended = 0) AS due,
                      SUM(last_correct = 0) AS wrong,
                      SUM(suspended) AS suspended
               FROM cards""", (now,)).fetchone()
        today = conn.execute(
            """SELECT COUNT(*) AS reviews, COALESCE(SUM(correct), 0) AS correct
               FROM reviews WHERE reviewed_at >= date('now')""").fetchone()
    finally:
        conn.close()
    open_requests = len([r for r in _read_change_requests(change_requests_file())
                         if r.get("status") == "open"])
    return {
        "total": totals["total"], "new": totals["new"] or 0,
        "due": totals["due"] or 0, "wrong": totals["wrong"] or 0,
        "suspended": totals["suspended"] or 0,
        "reviews_today": today["reviews"], "correct_today": today["correct"],
        "open_change_requests": open_requests,
    }
