#!/usr/bin/env python3
"""Structural lint for the self-study framework content.

Checks chapters, flashcard decks, question files, change requests, and
hands-on exercises against the formats defined in study_framework.md.
Standard library only. Exit code 1 if any error was found; warnings do
not fail the run.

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
TOC_LINK_RE = re.compile(r"^\s*- \[(.+?)\]\(#.+?\)\s*$")
TAG_COMMENT_RE = re.compile(r"^<!--\s*tags:\s*(.+?)\s*-->\s*$")
FENCE_RE = re.compile(r"^\s*```(\S*)")
CARD_RE = re.compile(r"^### (?:Q: )?(.+?)\s*$")
META_RE = re.compile(r"^(id|source|kind|tags):\s*(.*?)\s*$")
QUESTION_LINE_RE = re.compile(r"^- \[( |x|X)\] ")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CHAPTER_STATUSES = {"planned", "drafted", "reviewed"}
CARD_KINDS = {"recall", "explain"}
REQUEST_STATUSES = {"open", "applied", "rejected"}
REQUEST_KEYS = {"request_id", "card_id", "source_file", "request", "created_at",
                "status", "applied_at", "note"}
MAX_CHAPTER_LINES = 3000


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
    course: str
    number: int
    meta: dict
    status: str
    sections: dict[str, str] = field(default_factory=dict)  # "3" / "3.5" -> title
    h2_titles: list[str] = field(default_factory=list)      # "3. Title"


# ---------------------------------------------------------------- helpers

def parse_frontmatter(text: str) -> dict | None:
    """Minimal YAML subset: `key: scalar` and `key: [a, b]`. Returns None if absent."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    meta: dict = {}
    for line in m.group(1).splitlines():
        line = line.split("#", 1)[0].rstrip() if not line.strip().startswith("#") else ""
        if not line.strip():
            continue
        if ":" not in line:
            meta.setdefault("__bad__", []).append(line)
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            meta[key.strip()] = [v.strip().strip("'\"") for v in inner.split(",") if v.strip()]
        else:
            meta[key.strip()] = value.strip("'\"")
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


def check_tags(path: Path, tags, vocab: set[str], rep: Report, where: str) -> None:
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    for t in tags or []:
        if t not in vocab:
            rep.error(path, f"{where}: tag '{t}' not in content/tags.md")


# ---------------------------------------------------------------- chapters

def lint_chapter(path: Path, course: str, vocab: set[str], rep: Report) -> Chapter | None:
    fm = CHAPTER_FILE_RE.match(path.name)
    if not fm:
        rep.error(path, "chapter file name must be NN_snake_case.md")
        return None
    number = int(fm.group(1))
    text = path.read_text(encoding="utf-8")
    meta = parse_frontmatter(text)
    if meta is None:
        rep.error(path, "missing YAML frontmatter")
        return None
    for bad in meta.get("__bad__", []):
        rep.error(path, f"frontmatter line not key: value: {bad!r}")

    for key in ("course", "chapter", "title", "tags", "prerequisites", "status", "last_revised"):
        if key not in meta:
            rep.error(path, f"frontmatter missing '{key}'")
    if meta.get("course") != course:
        rep.error(path, f"frontmatter course '{meta.get('course')}' != directory '{course}'")
    if str(meta.get("chapter")) != str(number):
        rep.error(path, f"frontmatter chapter '{meta.get('chapter')}' != file number {number}")
    status = meta.get("status", "")
    if status not in CHAPTER_STATUSES:
        rep.error(path, f"status must be one of {sorted(CHAPTER_STATUSES)}, got '{status}'")
    if not isinstance(meta.get("tags"), list):
        rep.error(path, "tags must be a list: [a, b]")
    if not isinstance(meta.get("prerequisites"), list):
        rep.error(path, "prerequisites must be a list: [1, 2] or [other_course/03]")
    if "last_revised" in meta and not DATE_RE.match(str(meta["last_revised"])):
        rep.error(path, "last_revised must be YYYY-MM-DD")
    check_tags(path, meta.get("tags"), vocab, rep, "frontmatter")

    lines = body_lines(text)
    ch = Chapter(path, course, number, meta, status)

    h1s = [(i, m.group(1)) for i, l in iter_prose(lines) if (m := H1_RE.match(l))]
    if len(h1s) != 1:
        rep.error(path, f"expected exactly one H1, found {len(h1s)}")
    elif h1s[0][1] != meta.get("title"):
        rep.error(path, f"H1 '{h1s[0][1]}' != frontmatter title '{meta.get('title')}'")

    if status == "planned":
        if any(l.strip() for i, l in enumerate(lines) if not H1_RE.match(l)):
            rep.warn(path, "status is 'planned' but the body has content beyond the H1")
        return ch

    # Required unnumbered sections.
    h2_all = [m.group(1) for i, l in iter_prose(lines) if (m := H2_ANY_RE.match(l))]
    for required in ("Learning Objectives", "Table of Contents", "Key Takeaways", "References"):
        if required not in h2_all:
            rep.error(path, f"missing '## {required}' section")
    order = [h for h in h2_all if h in ("Learning Objectives", "Table of Contents")]
    if order != ["Learning Objectives", "Table of Contents"][: len(order)]:
        rep.error(path, "'## Learning Objectives' must come before '## Table of Contents'")
    if h2_all and h2_all[-1] != "References":
        rep.error(path, "'## References' must be the last section")

    # Numbered sections: contiguous, subsections contiguous within section.
    expected_h2, expected_h3, current_h2 = 1, 1, 0
    for i, line in iter_prose(lines):
        if m := H2_NUM_RE.match(line):
            n = int(m.group(1))
            if n != expected_h2:
                rep.error(path, f"line {i + 1}: section {n} out of order, expected {expected_h2}")
            expected_h2, current_h2, expected_h3 = n + 1, n, 1
            ch.sections[str(n)] = m.group(2)
            ch.h2_titles.append(f"{n}. {m.group(2)}")
        elif m := H3_NUM_RE.match(line):
            s, n = int(m.group(1)), int(m.group(2))
            if s != current_h2:
                rep.error(path, f"line {i + 1}: subsection {s}.{n} under section {current_h2}")
            elif n != expected_h3:
                rep.error(path, f"line {i + 1}: subsection {s}.{n} out of order, expected {s}.{expected_h3}")
            expected_h3 = n + 1
            ch.sections[f"{s}.{n}"] = m.group(3)
        elif line.startswith("### ") and current_h2:
            rep.error(path, f"line {i + 1}: unnumbered subsection inside numbered section: {line.strip()}")
        elif m := TAG_COMMENT_RE.match(line):
            check_tags(path, m.group(1), vocab, rep, f"line {i + 1}")

    if not ch.sections:
        rep.error(path, "no numbered sections ('## 1. Title') found")

    # TOC must match the numbered headings.
    toc_entries: list[str] = []
    in_toc = False
    for i, line in iter_prose(lines):
        if H2_ANY_RE.match(line):
            in_toc = line.strip() == "## Table of Contents"
            continue
        if in_toc and (m := TOC_LINK_RE.match(line)):
            toc_entries.append(m.group(1))
    headings = [f"{k} {v}" if "." in k else f"{k}. {v}" for k, v in ch.sections.items()]
    norm = lambda s: re.sub(r"[`*_]", "", s).strip()
    toc_norm, head_norm = {norm(t) for t in toc_entries}, {norm(h) for h in headings}
    for h in headings:
        if norm(h) not in toc_norm:
            rep.error(path, f"TOC missing entry for '{h}'")
    for t in toc_entries:
        if norm(t) not in head_norm:
            rep.error(path, f"TOC entry '{t}' has no matching numbered heading")

    # Code fences need a language.
    in_fence = False
    for i, line in enumerate(lines):
        if m := FENCE_RE.match(line):
            if not in_fence and not m.group(1):
                rep.warn(path, f"line {i + 1}: code fence without a language")
            in_fence = not in_fence

    if len(lines) > MAX_CHAPTER_LINES:
        rep.warn(path, f"{len(lines)} lines, above {MAX_CHAPTER_LINES}: consider splitting")
    return ch


def lint_plan(path: Path, rep: Report) -> None:
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^\s*- \[( |X|x)\] ", text, re.M):
        rep.warn(path, "plan has no '[ ]' / '[X]' section checkboxes")


# ---------------------------------------------------------------- flashcards

def lint_deck(path: Path, course: str, chapters: dict[tuple[str, int], Chapter],
              vocab: set[str], seen_ids: dict[str, Path], rep: Report) -> None:
    fm = CHAPTER_FILE_RE.match(path.name)
    if not fm:
        rep.error(path, "deck file name must be NN_snake_case.md (mirroring the chapter)")
        return
    number = int(fm.group(1))
    chapter = chapters.get((course, number))
    if chapter is None or chapter.path.name != path.name:
        rep.error(path, f"no chapter content/courses/{course}/{path.name}")
    text = path.read_text(encoding="utf-8")
    meta = parse_frontmatter(text)
    if meta is None:
        rep.error(path, "missing YAML frontmatter (course, chapter)")
    else:
        if meta.get("course") != course:
            rep.error(path, f"frontmatter course '{meta.get('course')}' != directory '{course}'")
        if str(meta.get("chapter")) != str(number):
            rep.error(path, f"frontmatter chapter '{meta.get('chapter')}' != file number {number}")

    lines = body_lines(text)
    h1s = [m.group(1) for i, l in iter_prose(lines) if (m := H1_RE.match(l))]
    if len(h1s) != 1:
        rep.error(path, f"expected exactly one H1, found {len(h1s)}")
    elif chapter and re.sub(r"^Chapter:\s*", "", h1s[0]) != chapter.meta.get("title"):
        rep.warn(path, f"deck title '{h1s[0]}' != chapter title '{chapter.meta.get('title')}'")

    id_re = re.compile(rf"^{re.escape(course)}-{number:02d}-\d{{4}}$")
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
            rep.error(path, f"{where}: id '{cid}' must match {course}-{number:02d}-NNNN")
        elif cid in seen_ids:
            rep.error(path, f"{where}: duplicate id '{cid}' (also in {seen_ids[cid]})")
        else:
            seen_ids[cid] = path
        src = card_meta.get("source")
        if not src:
            rep.error(path, f"{where}: missing 'source:' line")
        elif chapter and chapter.status != "planned" and src not in chapter.sections:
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
            if m := CARD_RE.match(line):
                flush()
                card_line, in_meta = i, True
                continue
            if m := H2_ANY_RE.match(line):
                flush()
                title = re.sub(r"^Section:\s*", "", m.group(1))
                if chapter and chapter.status != "planned" and title not in chapter.h2_titles:
                    rep.warn(path, f"line {i + 1}: section heading '{title}' not found verbatim in chapter")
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


def lint_change_requests(path: Path, card_ids: set[str], rep: Report) -> None:
    if not path.exists():
        return
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            rep.error(path, f"line {i + 1}: invalid JSON ({e})")
            continue
        missing = REQUEST_KEYS - set(obj)
        if missing:
            rep.error(path, f"line {i + 1}: missing keys {sorted(missing)}")
        if obj.get("status") not in REQUEST_STATUSES:
            rep.error(path, f"line {i + 1}: status must be one of {sorted(REQUEST_STATUSES)}")
        if obj.get("card_id") and obj["card_id"] not in card_ids:
            rep.warn(path, f"line {i + 1}: card_id '{obj['card_id']}' not found in any deck")


# ---------------------------------------------------------------- questions

def lint_questions(path: Path, course: str, chapters: dict[tuple[str, int], Chapter], rep: Report) -> None:
    fm = CHAPTER_FILE_RE.match(path.name)
    if not fm:
        rep.error(path, "question file name must be NN_snake_case.md (mirroring the chapter)")
        return
    chapter = chapters.get((course, int(fm.group(1))))
    if chapter is None or chapter.path.name != path.name:
        rep.error(path, f"no chapter content/courses/{course}/{path.name}")
    lines = path.read_text(encoding="utf-8").splitlines()
    n_questions = 0
    for i, line in iter_prose(lines):
        if m := H2_NUM_RE.match(line):
            if chapter and chapter.status != "planned" and m.group(1) not in chapter.sections:
                rep.warn(path, f"line {i + 1}: section {m.group(1)} does not exist in the chapter")
        elif line.startswith("- "):
            if not QUESTION_LINE_RE.match(line):
                rep.error(path, f"line {i + 1}: top-level question must start with '- [ ] ' or '- [x] '")
            else:
                n_questions += 1
                if QUESTION_LINE_RE.match(line).group(1) != " ":
                    nxt = lines[i + 1] if i + 1 < len(lines) else ""
                    if "**Answer:**" not in nxt:
                        rep.warn(path, f"line {i + 1}: answered question without an '- **Answer:**' line below it")
    if n_questions == 0:
        rep.warn(path, "no questions found")


# ---------------------------------------------------------------- exercises

def lint_exercise(path: Path, course: str, chapters: dict[tuple[str, int], Chapter], rep: Report) -> None:
    m = re.match(r"^(\d{2})_([a-z0-9_]+)$", path.name)
    if not m:
        rep.error(path, "exercise directory must be NN_snake_case (mirroring the chapter)")
        return
    chapter = chapters.get((course, int(m.group(1))))
    if chapter is None or chapter.path.stem != path.name:
        rep.error(path, f"no chapter content/courses/{course}/{path.name}.md")
    for f in ("README.md", "exercise.md", "Makefile"):
        if not (path / f).exists():
            rep.error(path, f"missing {f}")
    for d in ("tests", "solution"):
        if not (path / d).is_dir():
            rep.warn(path, f"missing {d}/ directory")
    mk = path / "Makefile"
    if mk.exists():
        text = mk.read_text(encoding="utf-8")
        for target in ("setup", "test", "run", "clean"):
            if not re.search(rf"^{target}\s*:", text, re.M):
                rep.error(path, f"Makefile missing '{target}' target")


# ---------------------------------------------------------------- main

def main(root: Path) -> int:
    rep = Report()
    vocab = load_tags(root, rep)
    chapters: dict[tuple[str, int], Chapter] = {}

    courses_dir = root / "content" / "courses"
    for course_dir in sorted(p for p in courses_dir.iterdir() if p.is_dir()) if courses_dir.exists() else []:
        course = course_dir.name
        if not re.match(r"^[a-z0-9_]+$", course):
            rep.error(course_dir, "course directory must be snake_case")
        for f in sorted(course_dir.iterdir()):
            if f.name == "plan.md":
                lint_plan(f, rep)
            elif f.suffix == ".md":
                ch = lint_chapter(f, course, vocab, rep)
                if ch:
                    if (course, ch.number) in chapters:
                        rep.error(f, f"duplicate chapter number {ch.number} in course '{course}'")
                    chapters[(course, ch.number)] = ch
            elif f.is_file():
                rep.error(f, "only NN_<chapter>.md and plan.md are allowed in a course directory")

    seen_ids: dict[str, Path] = {}
    decks_dir = root / "content" / "flashcards"
    if decks_dir.exists():
        for f in sorted(decks_dir.iterdir()):
            if f.is_dir():
                for deck in sorted(f.glob("*.md")):
                    lint_deck(deck, f.name, chapters, vocab, seen_ids, rep)
            elif f.name != "change_requests.jsonl":
                rep.error(f, "decks must live in content/flashcards/<course>/")
        lint_change_requests(decks_dir / "change_requests.jsonl", set(seen_ids), rep)

    questions_dir = root / "content" / "questions"
    if questions_dir.exists():
        for f in sorted(questions_dir.iterdir()):
            if f.is_dir():
                for q in sorted(f.glob("*.md")):
                    lint_questions(q, f.name, chapters, rep)
            else:
                rep.error(f, "question files must live in content/questions/<course>/")

    ex_dir = root / "hands_on_coding"
    if ex_dir.exists():
        for f in sorted(ex_dir.iterdir()):
            if f.is_dir():
                for ex in sorted(p for p in f.iterdir() if p.is_dir()):
                    lint_exercise(ex, f.name, chapters, rep)

    for w in rep.warnings:
        print(f"WARN  {w}")
    for e in rep.errors:
        print(f"ERROR {e}")
    n_cards = len(seen_ids)
    print(f"\n{len(chapters)} chapters, {n_cards} cards, "
          f"{len(rep.errors)} errors, {len(rep.warnings)} warnings")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]))
