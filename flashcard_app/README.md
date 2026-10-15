# Flashcards

A fully local spaced-repetition flashcard app for the decks in `content/flashcards/`. Decks are
human-readable **markdown files** (one per chapter, written by the `/create-flashcards` skill),
get **ingested into a SQLite DB** that tracks your study history, and are studied through a
**React frontend** talking to a **FastAPI backend**.

```
content/flashcards/<course>/NN_<chapter>.md ──(make ingest)──▶ SQLite (flashcard_app/data/flashcards.db)
                                                                     ▲
                                                                     │ FastAPI  :8000   (backend/)
                                                                     ▼
                                                                React + Vite :5173     (frontend/)
                                                                     │
          content/flashcards/change_requests.jsonl ◀── "request changes" button
```

## Setup (once)

Requirements: Python 3.11+, Node 18+.

```bash
make setup      # rebuilds backend/.venv from scratch, installs pip + npm dependencies
```

## Everyday commands (run from the repo root)

| Command | What it does |
|---|---|
| `make app` | Start backend (:8000) **and** frontend (:5173) together; Ctrl-C stops both |
| `make ingest` | Scan `content/flashcards/` recursively and ingest **new/changed** cards |
| `make backend` | Backend only (with auto-reload) |
| `make frontend` | Frontend only |
| `make db-reset` | Delete the DB (cards **and all study history**) |

Then open **http://localhost:5173**. The "⟳ Ingest" button in the UI does the same as
`make ingest`.

## Using the app

- **Decks**: courses, their chapters (in chapter order), and sections, with live counts.
  Four study modes at every level:
  - **Due**: spaced-repetition queue, cards whose due date has passed (new cards are due
    immediately). This is the mode for daily studying.
  - **New**: only never-seen cards, in deck order.
  - **Wrong**: cards you rated *Again* on their most recent review.
  - **Cram all**: everything in the selection, shuffled, ignoring due dates.
- **Study**: read the question, reveal with <kbd>Space</kbd>, rate with
  <kbd>1</kbd>–<kbd>4</kbd> (Again / Hard / Good / Easy), exit with <kbd>Esc</kbd>.
  Cards rated *Again* are re-queued at the end of the same session and come back
  10 minutes later in the Due queue. Each card shows its kind (`recall` or `explain`),
  its chapter section, the section number it is grounded in (`§3.5`), its tags, and its id.
- **Request changes**: after revealing a card, click *✎ request changes*, describe in
  plain language what should change, and *Save*. The request is appended to
  `content/flashcards/change_requests.jsonl` with `status: open`. Run `/update-flashcards`
  in Claude Code to apply all open requests, then `make ingest`.
- **Browse**: filter by course/chapter/section, full-text search (question, answer, tags,
  id), per-card stats (due date, last visit, last result, interval, lapses), expand a row
  to see Q + A, request changes, and suspend/unsuspend cards.
- Math (`$...$`, `$$...$$`) is rendered with KaTeX. Mermaid is not rendered.

### Scheduling (SM-2)

Each card carries an ease factor (starts at 2.5) and an interval. *Good* answers step the
interval 1 day → 6 days → interval × ease; *Hard* grows it slowly and lowers ease;
*Easy* grows it faster and raises ease; *Again* resets the streak, lowers ease, counts a
lapse, and schedules the card 10 minutes out. Intervals are capped at 365 days.

## Deck file format

The authoritative spec is `study_framework.md` (section "Flashcards"). The ingester parses:

```markdown
---
course: machine_learning
chapter: 7
---
# gRPC and Protocol Buffers

## 1. RPC and gRPC Fundamentals

### Q: What is a Remote Procedure Call?
id: machine_learning-07-0001
source: 1.1
kind: recall
tags: grpc

A communication model where a program calls a function that executes on a
different machine, while the call site looks like a normal function call.

### Q: What does this encode to on the wire?
id: machine_learning-07-0002
source: 3.5
kind: recall
tags: protobuf, serialization

```go
// question continues here: code the question refers to
```

A:

The answer starts after a standalone `A:` line (only needed when the question
itself has body content like a code block).
```

Rules:

- Frontmatter with `course` and `chapter`; exactly one `# <chapter title>` heading.
- `## <N>. <Section title>` groups cards, copied verbatim from the chapter.
- Each card is `### Q: <question on one line>` followed directly by the metadata lines
  `id`, `source`, `kind`, `tags`; everything after until the next heading is the answer
  (full markdown: code blocks, tables, lists, LaTeX).
- `id` is `<course>-<NN>-<seq>` and globally unique; `kind` is `recall` or `explain`.
- Optional standalone `A:` line splits question-body from answer for code-reading cards.
- Never use `#`/`##`/`###` headings inside answer bodies.

### Ingestion & dedup

A card's identity is its `id`. Re-running `make ingest` is always safe:

- unknown id → **added** (due immediately, as a new card)
- known id with changed question/answer/tags/section/source/kind → **updated in place**, study history kept
- otherwise → **unchanged**

Cards ingested before ids existed (keyed by chapter + question text) adopt the new id on
the first ingest if their question text is unchanged, so no history is lost by migrating a
deck. Deleting a card from a deck does not delete it from the DB (suspend it, or
`make db-reset` to rebuild from scratch).

## What's stored (SQLite)

`flashcard_app/data/flashcards.db` (git-ignored), two tables:

- **cards**: id, course, chapter number and title, section, source, kind, question, answer,
  tags, source file, plus study state: ease, interval, repetitions, lapses, due date, last
  visit, last result, suspended.
- **reviews**: one row per review: timestamp, rating, correct/incorrect, interval
  before/after, ease after. (Full audit trail of your studying.)

The DB is derived data plus your history; the markdown decks remain the source of truth
for content.

## API (for scripting)

- `GET  /api/chapters`: chapters (with course, chapter number) and sections with total/new/due/wrong counts
- `GET  /api/cards?course=&chapter=&section=&search=`: browse cards with stats
- `GET  /api/study/queue?mode=due|new|wrong|all&course=&chapter=&section=&limit=`
- `POST /api/review` `{card_id, rating}` (0=Again 1=Hard 2=Good 3=Easy)
- `POST /api/cards/{id}/suspend` `{suspended}`
- `POST /api/cards/{id}/change_request` `{request}`: appends to `change_requests.jsonl`
- `GET  /api/change_requests?status=open`
- `POST /api/ingest` `{paths?}`: defaults to `content/flashcards/`
- `GET  /api/stats`: totals, today's review count and recall rate, open change requests

Environment overrides: `FLASHCARDS_DB`, `FLASHCARDS_DIR`, `CHANGE_REQUESTS_FILE`.
