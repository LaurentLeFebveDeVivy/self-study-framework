#!/usr/bin/env python3
"""Structural lint for the self-study framework content.

Checks chapters, raw question files, flashcard decks, retired card ids, and
change requests against the formats defined in study_framework.md. Courses may
be grouped under topic directories, so a course is identified by its path below
content/courses (e.g. "agentic_engineering/coding_agents") and named by the last
segment of that path ("coding_agents"). Standard library only. Exit code 1 if any error was found; warnings do not fail the run.

Usage: python3 tools/lint.py [repo_root]
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

CHAPTER_FILE_RE = re.compile(r"^(\d{2})_([a-z0-9_]+)\.md$")
FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
H1_RE = re.compile(r"^# (.+?)\s*$")
H2_NUM_RE = re.compile(r"^## (\d+)\. (.+?)\s*$")
H3_NUM_RE = re.compile(r"^### (\d+)\.(\d+) (.+?)\s*$")
H2_ANY_RE = re.compile(r"^## (.+?)\s*$")
H2_DIGIT_RE = re.compile(r"^## \d")
H3_DIGIT_RE = re.compile(r"^### \d")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LINK_RE = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CARD_RE = re.compile(r"^### (?:Q: )?(.+?)\s*$")
META_RE = re.compile(r"^(id|source|kind|tags):\s*(.*?)\s*$")
RAW_QUESTION_RE = re.compile(r"^- Q:")
RAW_MARKER_RE = re.compile(r"<!--\s*id:\s*(\S+?)\s*-->")
CARD_ID_RE = re.compile(r"^([a-z0-9_]+)-(\d{2})-(\d{4})$")
SNAKE_CASE_RE = re.compile(r"^[a-z0-9_]+$")

CARD_KINDS = {"recall", "explain"}
REQUEST_STATUSES = {"open", "applied", "rejected"}
REQUEST_KEYS = {"request_id", "card_id", "source_file", "request", "created_at",
                "status", "applied_at", "note"}
RETIRED_FILE = "retired_ids.txt"
RAW_DIR = "raw"


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, path: Path, msg: str) -> None:
        self.errors.append(f"{path}: {msg}")

    def warn(self, path: Path, msg: str) -> None:
        self.warnings.append(f"{path}: {msg}")


@dataclass
class Chapter:
    path: Path
    title: str | None
    sections: dict[str, str] = field(default_factory=dict)  # "3" / "3.5" -> title
    h2_titles: list[str] = field(default_factory=list)      # "3. Title"


# ---------------------------------------------------------------- helpers

def parse_frontmatter(text: str) -> dict | None:
    """Minimal YAML subset: `key: scalar`. Returns None if absent."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    meta: dict = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip().strip("'\"")
    return meta


def body_lines(text: str) -> list[str]:
    m = FRONTMATTER_RE.match(text)
    return text[m.end():].splitlines() if m else text.splitlines()


def iter_prose(lines: list[str]):
    """Yield (index, line) for lines outside fenced code blocks."""
    in_fence = False
    for i, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield i, line


def load_tags(root: Path, rep: Report) -> set[str]:
    path = root / "content" / "tags.md"
    if not path.exists():
        rep.error(path, "missing tag vocabulary")
        return set()
    tags = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- ([a-z0-9-]+):", line)
        if m:
            tags.add(m.group(1))
    return tags


def visible(path: Path) -> list[Path]:
    """Directory entries, without hidden files such as .DS_Store."""
    return sorted(p for p in path.iterdir() if not p.name.startswith("."))


def find_courses(base: Path, is_course, rep: Report) -> list[Path]:
    """Course directories below base. A directory that is not a course is a topic, which groups courses."""
    found: list[Path] = []
    for d in (p for p in visible(base) if p.is_dir()):
        if not SNAKE_CASE_RE.match(d.name):
            rep.error(d, "course and topic directories must be snake_case")
        if is_course(d):
            found.append(d)
        else:
            found.extend(find_courses(d, is_course, rep))
    return found


def is_chapter_dir(d: Path) -> bool:
    """A course directory under content/courses holds chapter files."""
    return any(p.is_file() for p in visible(d))


def is_deck_dir(d: Path) -> bool:
    """A course directory under content/flashcards holds decks, raw/ or retired_ids.txt."""
    return (d / RAW_DIR).is_dir() or any(p.is_file() for p in visible(d))


def course_name(course: str) -> str:
    """The name a course path is known by in deck frontmatter and card ids."""
    return course.rsplit("/", 1)[-1]


def check_tags(path: Path, tags: str, vocab: set[str], rep: Report, where: str) -> None:
    for t in (t.strip() for t in tags.split(",")):
        if t and t not in vocab:
            rep.error(path, f"{where}: tag '{t}' not in content/tags.md")


# ---------------------------------------------------------------- chapters

def lint_chapter(path: Path, root: Path, course: str, rep: Report) -> Chapter:
    """Checks what the skills rely on: one H1, numbered sections as stable addresses, and links.

    Under assets/, a chapter may only link to assets/<course>/<chapter>/, so a course's images
    can be found, and moved, together with the course.
    """
    assets_root = (root / "assets").resolve()
    assets_dir = Path("assets", course, path.stem)
    lines = path.read_text(encoding="utf-8").splitlines()
    ch = Chapter(path, None)
    if not any(line.strip() for line in lines):
        rep.warn(path, "empty chapter")
        return ch

    if sum(1 for line in lines if FENCE_RE.match(line)) % 2:
        rep.error(path, "unclosed code fence")

    h1s = [m.group(1) for _, line in iter_prose(lines) if (m := H1_RE.match(line))]
    if len(h1s) != 1:
        rep.error(path, f"expected exactly one '# <title>' heading, found {len(h1s)}")
    else:
        ch.title = h1s[0]

    expected_h2, expected_h3, current_h2 = 1, 1, 0
    for i, line in iter_prose(lines):
        if m := H2_NUM_RE.match(line):
            n = int(m.group(1))
            if n != expected_h2:
                rep.error(path, f"line {i + 1}: section {n} out of order, expected {expected_h2}")
            expected_h2, current_h2, expected_h3 = n + 1, n, 1
            ch.sections[str(n)] = m.group(2)
            ch.h2_titles.append(f"{n}. {m.group(2)}")
        elif H2_DIGIT_RE.match(line):
            rep.error(path, f"line {i + 1}: write numbered sections as '## N. Title': {line.strip()}")
        elif m := H3_NUM_RE.match(line):
            s, n = int(m.group(1)), int(m.group(2))
            if s != current_h2:
                rep.error(path, f"line {i + 1}: subsection {s}.{n} under section {current_h2}")
            elif n != expected_h3:
                rep.error(path, f"line {i + 1}: subsection {s}.{n} out of order, expected {s}.{expected_h3}")
            expected_h3 = n + 1
            ch.sections[f"{s}.{n}"] = m.group(3)
        elif H3_DIGIT_RE.match(line):
            rep.error(path, f"line {i + 1}: write numbered subsections as '### N.M Title': {line.strip()}")

    if not ch.sections:
        rep.error(path, "no numbered sections ('## 1. Title') found")

    for i, line in iter_prose(lines):
        for target in LINK_RE.findall(line):
            if re.match(r"^(?:[a-z]+:|#)", target):
                continue
            local = target.split("#", 1)[0]
            if not local:
                continue
            resolved = (path.parent / local).resolve()
            if not resolved.exists():
                rep.error(path, f"line {i + 1}: link target does not exist: {target}")
            elif (resolved.is_relative_to(assets_root)
                  and not resolved.is_relative_to((root / assets_dir).resolve())):
                rep.error(path, f"line {i + 1}: {target} is outside {assets_dir}/, where this chapter's images belong")
    return ch


# ---------------------------------------------------------------- flashcards

def load_retired(path: Path, course: str, rep: Report) -> set[str]:
    name = course_name(course)
    retired: set[str] = set()
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = CARD_ID_RE.match(line)
        if not m or m.group(1) != name:
            rep.error(path, f"line {i + 1}: '{line}' is not a card id of course '{name}'")
        retired.add(line)
    return retired


def lint_deck(path: Path, course: str, chapters: dict[str, Chapter], vocab: set[str],
              seen_ids: dict[str, Path], retired: set[str], rep: Report) -> None:
    fm = CHAPTER_FILE_RE.match(path.name)
    if not fm:
        rep.error(path, "deck file name must be NN_snake_case.md (mirroring the chapter)")
        return
    number = int(fm.group(1))
    name = course_name(course)
    chapter = chapters.get(path.name)
    if chapter is None:
        rep.error(path, f"no chapter content/courses/{course}/{path.name}")
    text = path.read_text(encoding="utf-8")
    meta = parse_frontmatter(text)
    if meta is None:
        rep.error(path, "missing YAML frontmatter (course, chapter)")
    else:
        if meta.get("course") != name:
            rep.error(path, f"frontmatter course '{meta.get('course')}' != directory '{name}'")
        if str(meta.get("chapter")) != str(number):
            rep.error(path, f"frontmatter chapter '{meta.get('chapter')}' != file number {number}")

    lines = body_lines(text)
    h1s = [m.group(1) for _, line in iter_prose(lines) if (m := H1_RE.match(line))]
    if len(h1s) != 1:
        rep.error(path, f"expected exactly one H1, found {len(h1s)}")
    elif chapter and chapter.title and h1s[0] != chapter.title:
        rep.warn(path, f"deck title '{h1s[0]}' != chapter title '{chapter.title}'")

    id_re = re.compile(rf"^{re.escape(name)}-{number:02d}-\d{{4}}$")
    card_line: int | None = None
    card_meta: dict[str, str] = {}
    body: list[str] = []
    n_cards = 0

    def flush():
        nonlocal card_line, card_meta, body, n_cards
        if card_line is None:
            return
        n_cards += 1
        where = f"card at line {card_line + 1}"
        cid = card_meta.get("id")
        if not cid:
            rep.error(path, f"{where}: missing 'id:' line")
        elif not id_re.match(cid):
            rep.error(path, f"{where}: id '{cid}' must match {name}-{number:02d}-NNNN")
        elif cid in seen_ids:
            rep.error(path, f"{where}: duplicate id '{cid}' (also in {seen_ids[cid]})")
        elif cid in retired:
            rep.error(path, f"{where}: id '{cid}' is retired (listed in {RETIRED_FILE}); use a new one")
        else:
            seen_ids[cid] = path
        src = card_meta.get("source")
        if not src:
            rep.error(path, f"{where}: missing 'source:' line")
        elif chapter and src not in chapter.sections:
            rep.error(path, f"{where}: source '{src}' is not a section of the chapter")
        kind = card_meta.get("kind")
        if kind not in CARD_KINDS:
            rep.error(path, f"{where}: kind must be recall|explain, got '{kind}'")
        check_tags(path, card_meta.get("tags", ""), vocab, rep, where)
        answer = "\n".join(body).strip()
        if not answer:
            rep.error(path, f"{where}: empty answer")
        if "```mermaid" in answer:
            rep.warn(path, f"{where}: mermaid is not rendered in flashcards")
        card_line, card_meta, body = None, {}, []

    in_fence = False
    in_meta = False
    for i, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
        if not in_fence:
            if CARD_RE.match(line):
                flush()
                card_line, in_meta = i, True
                continue
            if m := H2_ANY_RE.match(line):
                flush()
                if chapter and m.group(1) not in chapter.h2_titles:
                    rep.warn(path, f"line {i + 1}: section heading '{m.group(1)}' not found verbatim in chapter")
                continue
            if H1_RE.match(line):
                flush()
                continue
            if card_line is not None and in_meta:
                if m := META_RE.match(line):
                    card_meta[m.group(1)] = m.group(2)
                    continue
                if line.strip():
                    in_meta = False
        if card_line is not None:
            body.append(line)
    flush()
    if n_cards == 0:
        rep.warn(path, "deck has no cards")


def lint_raw(path: Path, course: str, chapters: dict[str, Chapter],
             deck_ids: set[str], retired: set[str], rep: Report) -> None:
    """Raw question files: one per chapter, `- Q:` lines, converted ones marked with their card id."""
    if not CHAPTER_FILE_RE.match(path.name):
        rep.error(path, "raw file name must be NN_snake_case.md (mirroring the chapter)")
        return
    if path.name not in chapters:
        rep.warn(path, f"no chapter content/courses/{course}/{path.name} to answer these questions from")
    seen: set[str] = set()
    n_questions = 0
    for i, line in iter_prose(path.read_text(encoding="utf-8").splitlines()):
        if RAW_QUESTION_RE.match(line):
            n_questions += 1
        elif line.startswith("- "):
            rep.warn(path, f"line {i + 1}: top-level list item is not a question ('- Q: ...')")
        for cid in RAW_MARKER_RE.findall(line):
            if not RAW_QUESTION_RE.match(line):
                rep.error(path, f"line {i + 1}: id marker must sit on the '- Q:' line it belongs to")
            if cid in seen:
                rep.error(path, f"line {i + 1}: id '{cid}' marks more than one question")
            seen.add(cid)
            if cid not in deck_ids and cid not in retired:
                rep.warn(path, f"line {i + 1}: card '{cid}' is neither in the deck nor retired")
    if n_questions == 0:
        rep.warn(path, "no questions found")


def lint_change_requests(path: Path, card_ids: set[str], rep: Report) -> None:
    if not path.exists():
        return
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        where = f"line {i + 1}"
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            rep.error(path, f"{where}: invalid JSON ({e.msg})")
            continue
        if not isinstance(obj, dict):
            rep.error(path, f"{where}: not a JSON object")
            continue
        missing = REQUEST_KEYS - obj.keys()
        if missing:
            rep.error(path, f"{where}: missing keys {sorted(missing)}")
        if obj.get("status") not in REQUEST_STATUSES:
            rep.error(path, f"{where}: status must be one of {sorted(REQUEST_STATUSES)}")
        if obj.get("status") == "open" and obj.get("card_id") not in card_ids:
            rep.warn(path, f"{where}: open request for unknown card '{obj.get('card_id')}'")


# ---------------------------------------------------------------- main

def main(root: Path) -> int:
    rep = Report()
    vocab = load_tags(root, rep)
    chapters: dict[str, dict[str, Chapter]] = {}  # course path -> file name -> chapter
    course_paths: dict[str, str] = {}  # course name -> course path

    courses_dir = root / "content" / "courses"
    for course_dir in find_courses(courses_dir, is_chapter_dir, rep) if courses_dir.exists() else []:
        course = course_dir.relative_to(courses_dir).as_posix()
        name = course_name(course)
        if name in course_paths:
            rep.error(course_dir, f"course name '{name}' is also used by content/courses/{course_paths[name]}; "
                                  "card ids start with the course name, so it must be unique")
        course_paths[name] = course
        chapters.setdefault(course, {})
        numbers: dict[str, Path] = {}
        for f in visible(course_dir):
            if f.is_dir():
                rep.error(f, "a course directory holds chapters, not directories; "
                             "to group courses, put them in a topic directory that holds only courses")
            elif m := CHAPTER_FILE_RE.match(f.name):
                if m.group(1) in numbers:
                    rep.error(f, f"duplicate chapter number {m.group(1)} (also {numbers[m.group(1)].name})")
                numbers[m.group(1)] = f
                chapters[course][f.name] = lint_chapter(f, root, course, rep)
            elif f.suffix == ".md":
                rep.warn(f, "not a chapter (name is not NN_<chapter>.md), so skills ignore it")

    seen_ids: dict[str, Path] = {}
    decks_dir = root / "content" / "flashcards"
    if decks_dir.exists():
        for f in find_courses(decks_dir, is_deck_dir, rep):
            course = f.relative_to(decks_dir).as_posix()
            moved_to = course_paths.get(course_name(course), course)
            if moved_to != course:
                rep.error(f, f"course '{course_name(course)}' lives at content/courses/{moved_to}; "
                             f"move this directory to content/flashcards/{moved_to}")
            course_chapters = chapters.get(course, {})
            retired_path = f / RETIRED_FILE
            retired = load_retired(retired_path, course, rep) if retired_path.exists() else set()
            course_ids: set[str] = set()
            for deck in sorted(f.glob("*.md")):
                before = set(seen_ids)
                lint_deck(deck, course, course_chapters, vocab, seen_ids, retired, rep)
                course_ids |= set(seen_ids) - before
            for raw in sorted((f / RAW_DIR).glob("*.md")):
                lint_raw(raw, course, course_chapters, course_ids, retired, rep)
            for other in sorted(f.iterdir()):
                if other.suffix != ".md" and other.name not in (RETIRED_FILE, RAW_DIR):
                    rep.error(other, f"only decks, {RAW_DIR}/ and {RETIRED_FILE} belong in a course's flashcard directory")
        for f in visible(decks_dir):
            if f.is_file() and f.name != "change_requests.jsonl":
                rep.error(f, "decks must live in content/flashcards/<course>/")
        lint_change_requests(decks_dir / "change_requests.jsonl", set(seen_ids), rep)

    for w in rep.warnings:
        print(f"WARN  {w}")
    for e in rep.errors:
        print(f"ERROR {e}")
    n_chapters = sum(len(c) for c in chapters.values())
    print(f"\n{n_chapters} chapters, {len(seen_ids)} cards, "
          f"{len(rep.errors)} errors, {len(rep.warnings)} warnings")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]))
