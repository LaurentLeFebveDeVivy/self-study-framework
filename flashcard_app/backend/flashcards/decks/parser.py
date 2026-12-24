"""Parses deck files, in the format defined in study_framework.md (section "Flashcards").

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

The answer, in markdown, until the next heading. A standalone `A:` line
separates a question body, such as a code block, from the answer.
"""

import re
from dataclasses import dataclass
from pathlib import Path

DECK_FILE_RE = re.compile(r"^(\d{2})_[a-z0-9_]+\.md$")
_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_CHAPTER_RE = re.compile(r"^#\s+(.+?)\s*$")
_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
_QUESTION_RE = re.compile(r"^###\s+(?:Q:\s*)?(.+?)\s*$")
_META_RE = re.compile(r"^(id|source|kind|tags):\s*(.*?)\s*$")
_ANSWER_SEPARATOR_RE = re.compile(r"^(?:\*\*A:\*\*|A:)$")
_CARD_ID_RE = re.compile(r"^[a-z0-9_]+-\d{2}-\d{4}$")
KINDS = ("recall", "explain")
RAW_DIR = "raw"


class DeckError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedCard:
    id: str
    course: str
    chapter_no: int
    chapter_title: str
    section: str
    source: str
    kind: str
    question: str
    answer: str
    tags: tuple[str, ...]
    position: int


@dataclass
class _PendingCard:
    title: str
    section: str
    meta: dict[str, str]
    lines: list[str]
    in_meta: bool = True


def _frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        return {}, text
    values: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, separator, value = line.partition(":")
        if separator:
            values[key.strip()] = value.strip().strip("'\"")
    return values, text[match.end() :]


def parse_deck(path: Path) -> list[ParsedCard]:
    """Parses one deck file. Raises DeckError if it does not follow the format."""
    meta, body = _frontmatter(path.read_text(encoding="utf-8"))
    file_match = DECK_FILE_RE.match(path.name)
    # A course's name is the last segment of its path, also below a topic directory.
    course = meta.get("course") or path.parent.name
    try:
        chapter_no = int(meta.get("chapter") or (file_match.group(1) if file_match else ""))
    except ValueError as error:
        raise DeckError("frontmatter 'chapter' must be an integer") from error

    chapter_title = ""
    section = ""
    cards: list[ParsedCard] = []
    pending: _PendingCard | None = None
    in_code_block = False

    def finish(card: _PendingCard) -> None:
        cards.append(_build_card(card, course, chapter_no, chapter_title, position=len(cards)))

    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_code_block = not in_code_block
            if pending is not None:
                pending.in_meta = False
        elif not in_code_block:
            heading = _QUESTION_RE.match(line) or _SECTION_RE.match(line) or _CHAPTER_RE.match(line)
            if heading is not None:
                if pending is not None:
                    finish(pending)
                    pending = None
                if heading.re is _QUESTION_RE:
                    pending = _PendingCard(heading.group(1), section, {}, [])
                elif heading.re is _SECTION_RE:
                    section = heading.group(1)
                else:
                    chapter_title = heading.group(1)
                continue
            if pending is not None and pending.in_meta:
                meta_match = _META_RE.match(line)
                if meta_match is not None:
                    pending.meta[meta_match.group(1)] = meta_match.group(2)
                    continue
                if line.strip():
                    pending.in_meta = False
        if pending is not None:
            pending.lines.append(line)
    if pending is not None:
        finish(pending)

    if not chapter_title:
        raise DeckError("missing '# <chapter title>' heading")
    return cards


def _build_card(
    card: _PendingCard,
    course: str,
    chapter_no: int,
    chapter_title: str,
    position: int,
) -> ParsedCard:
    card_id = card.meta.get("id", "")
    if not _CARD_ID_RE.match(card_id):
        raise DeckError(f"card '{card.title[:60]}' has a missing or malformed id")
    kind = card.meta.get("kind") or "recall"
    if kind not in KINDS:
        raise DeckError(f"card {card_id} has invalid kind '{kind}'")

    lines = card.lines
    question = card.title
    for index, line in enumerate(lines):
        if _ANSWER_SEPARATOR_RE.match(line.strip()):
            question_body = "\n".join(lines[:index]).strip()
            if question_body:
                question = f"{question}\n\n{question_body}"
            lines = lines[index + 1 :]
            break
    answer = "\n".join(lines).strip()
    if not answer:
        raise DeckError(f"card {card_id} has an empty answer")

    tags = tuple(tag.strip() for tag in card.meta.get("tags", "").split(",") if tag.strip())
    return ParsedCard(
        id=card_id,
        course=course,
        chapter_no=chapter_no,
        chapter_title=chapter_title,
        section=card.section,
        source=card.meta.get("source", ""),
        kind=kind,
        question=question,
        answer=answer,
        tags=tags,
        position=position,
    )


def deck_files(decks_dir: Path) -> list[Path]:
    """Deck files, at content/flashcards/<course>/NN_<chapter>.md, in a stable order.

    <course> may sit below topic directories, as in agentic_engineering/coding_agents. The learner's
    raw question files in <course>/raw/ share the deck file names but are not decks.
    """
    return sorted(
        path
        for path in decks_dir.rglob("*.md")
        if path.is_file()
        and DECK_FILE_RE.match(path.name)
        and path.parent != decks_dir
        and path.parent.name != RAW_DIR
    )
