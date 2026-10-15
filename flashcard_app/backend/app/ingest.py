"""Parse flashcard deck files and ingest them into the SQLite DB.

Deck format (one chapter per file, content/flashcards/<course>/NN_<chapter>.md,
see study_framework.md):

    ---
    course: machine_learning
    chapter: 3
    ---
    # Isolation Forests

    ## 2. Building the Forest

    ### Q: How is the anomaly score defined?
    id: machine_learning-03-0007
    source: 2.3
    kind: recall
    tags: anomaly-detection

    Answer body in markdown (until the next ### or ## heading). A standalone
    `A:` line separates a multi-line question body from the answer.

A card's identity is its `id` line: re-running ingestion never duplicates a
card, and rewording a question keeps its study history. Cards ingested by an
older version of the app (identified by sha256(chapter|question)) adopt the
new id on first ingest if the question text is unchanged.

Usage:
    python -m app.ingest <file-or-directory> [more paths...]
"""

import hashlib
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import db

FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
CHAPTER_RE = re.compile(r"^#\s+(?:Chapter:\s*)?(.+?)\s*$")
SECTION_RE = re.compile(r"^##\s+(?:Section:\s*)?(.+?)\s*$")
QUESTION_RE = re.compile(r"^###\s+(?:Q:\s*)?(.+?)\s*$")
META_RE = re.compile(r"^(id|source|kind|tags):\s*(.*?)\s*$")
ANSWER_SEP_RE = re.compile(r"^(?:\*\*A:\*\*|A:)\s*$")
UID_RE = re.compile(r"^[a-z0-9_]+-\d{2}-\d{4}$")
FILE_RE = re.compile(r"^(\d{2})_[a-z0-9_]+\.md$")


@dataclass
class Card:
    uid: str
    course: str
    chapter_no: int
    chapter: str
    section: str
    source: str
    kind: str
    question: str
    answer: str
    tags: str
    source_file: str

    @property
    def legacy_key(self) -> str:
        ident = f"{self.chapter.strip()}|{normalize(self.question)}"
        return hashlib.sha256(ident.encode("utf-8")).hexdigest()


@dataclass
class IngestStats:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    errors: list = field(default_factory=list)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def parse_frontmatter(text: str) -> tuple[dict, str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip("'\"")
    return meta, text[m.end():]


def parse_file(path: Path) -> list[Card]:
    """Parse one deck file into cards. Raises ValueError on bad format."""
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    course = meta.get("course") or path.parent.name
    fm = FILE_RE.match(path.name)
    try:
        chapter_no = int(meta.get("chapter") or (fm.group(1) if fm else 0))
    except ValueError:
        raise ValueError(f"{path.name}: frontmatter 'chapter' must be an integer")

    lines = body.splitlines()
    chapter = ""
    section = ""
    cards: list[Card] = []

    question: str | None = None
    card_meta: dict[str, str] = {}
    in_meta = False
    body_lines: list[str] = []
    in_code_block = False

    def flush():
        nonlocal question, card_meta, body_lines
        if question is None:
            return
        uid = card_meta.get("id", "")
        if not UID_RE.match(uid):
            raise ValueError(f"{path.name}: card '{question[:60]}' has missing or malformed id '{uid}'")
        tags = ",".join(t.strip() for t in card_meta.get("tags", "").split(",") if t.strip())
        kind = card_meta.get("kind", "recall") or "recall"
        if kind not in ("recall", "explain"):
            raise ValueError(f"{path.name}: card {uid} has invalid kind '{kind}'")
        stripped = list(body_lines)
        while stripped and not stripped[0].strip():
            stripped.pop(0)
        q_text = question
        for i, l in enumerate(stripped):
            if ANSWER_SEP_RE.match(l.strip()):
                extra = "\n".join(stripped[:i]).strip()
                if extra:
                    q_text = question + "\n\n" + extra
                stripped = stripped[i + 1:]
                break
        answer = "\n".join(stripped).strip()
        if not answer:
            raise ValueError(f"{path.name}: card {uid} has an empty answer")
        cards.append(Card(uid, course, chapter_no, chapter, section, card_meta.get("source", ""),
                          kind, q_text, answer, tags, str(path)))
        question, card_meta, body_lines = None, {}, []

    for line in lines:
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
        if not in_code_block:
            if m := QUESTION_RE.match(line):
                flush()
                question, in_meta = m.group(1), True
                continue
            if m := SECTION_RE.match(line):
                flush()
                section = m.group(1)
                continue
            if m := CHAPTER_RE.match(line):
                flush()
                chapter = m.group(1)
                continue
            if question is not None and in_meta:
                if m := META_RE.match(line):
                    card_meta[m.group(1)] = m.group(2)
                    continue
                if line.strip():
                    in_meta = False
        if question is not None:
            body_lines.append(line)
    flush()

    if not chapter:
        raise ValueError(f"{path.name}: missing '# <chapter title>' heading")
    return cards


def collect_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(f for f in p.rglob("*.md") if FILE_RE.match(f.name)))
        elif p.suffix == ".md":
            files.append(p)
    return files


def ingest_paths(paths: list[Path]) -> IngestStats:
    stats = IngestStats()
    conn = db.connect()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    content_cols = ("course", "chapter_no", "chapter", "section", "source", "kind",
                    "question", "answer", "tags")
    try:
        for f in collect_files(paths):
            try:
                cards = parse_file(f)
            except ValueError as e:
                stats.errors.append(str(e))
                continue
            for c in cards:
                row = conn.execute("SELECT * FROM cards WHERE card_uid = ?", (c.uid,)).fetchone()
                if row is None:
                    # Adopt a card ingested before ids existed, keeping its study history.
                    row = conn.execute(
                        "SELECT * FROM cards WHERE card_uid IS NULL AND card_key = ?",
                        (c.legacy_key,),
                    ).fetchone()
                new_values = (c.course, c.chapter_no, c.chapter, c.section, c.source, c.kind,
                              c.question, c.answer, c.tags)
                if row is None:
                    conn.execute(
                        f"""INSERT INTO cards
                           (card_uid, card_key, {', '.join(content_cols)},
                            source_file, created_at, updated_at, due_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (c.uid, c.uid, *new_values, c.source_file, now, now, now),
                    )
                    stats.added += 1
                elif row["card_uid"] is None or tuple(row[k] for k in content_cols) != new_values:
                    conn.execute(
                        f"""UPDATE cards SET card_uid=?, card_key=?,
                           {', '.join(f'{k}=?' for k in content_cols)},
                           source_file=?, updated_at=? WHERE id=?""",
                        (c.uid, c.uid, *new_values, c.source_file, now, row["id"]),
                    )
                    stats.updated += 1
                else:
                    stats.unchanged += 1
        conn.commit()
    finally:
        conn.close()
    return stats


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print("usage: python -m app.ingest <file-or-directory> [...]")
        return 2
    stats = ingest_paths([Path(a) for a in args])
    print(f"added: {stats.added}  updated: {stats.updated}  unchanged: {stats.unchanged}")
    for e in stats.errors:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1 if stats.errors else 0


if __name__ == "__main__":
    sys.exit(main())
