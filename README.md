# Self-Study Framework

A personal framework for creating and absorbing AI-generated study material. Chapters teach, questions capture what was not understood and feed back into revisions, flashcards move the material into long-term memory, and hands-on exercises turn theory into practice. The full specification is in [`study_framework.md`](study_framework.md); the learner profile every piece of content is written for is in [`learner.md`](learner.md).

```
study_framework.md          the spec every skill follows
learner.md                  who the learner is and how they learn best
CLAUDE.md                   entry point for agents
content/
  tags.md                   controlled tag vocabulary
  courses/<course>/         chapters: NN_<chapter>.md (+ plan.md)
  flashcards/<course>/      decks, one per chapter (+ change_requests.jsonl)
  questions/<course>/       questions written while reading, one file per chapter
hands_on_coding/<course>/   exercises, one directory per chapter
flashcard_app/              local spaced-repetition app (FastAPI + React)
tools/lint.py               structural checks over content/
.claude/skills/             the skills listed below
```

## Setup

Requirements: Python 3.11+, Node 18+, [Claude Code](https://claude.com/claude-code) for the skills.

```bash
git clone <this repo> && cd self-study-framework
make setup       # rebuilds flashcard_app/backend/.venv, installs pip + npm dependencies
make ingest      # loads the decks from content/flashcards/ into the SQLite DB
make app         # backend on :8000, frontend on http://localhost:5173
```

`make setup` creates the venv with `python3 -m venv`, falling back to `uv` or `virtualenv`. On Debian/Ubuntu without pyenv, install `python3-venv` first.

## Makefile commands

Run everything from the repository root.

| Command | What it does |
|---|---|
| `make lint` | Structural checks over `content/` and `hands_on_coding/`: frontmatter, numbering, TOC, tags, card ids and sources, question format, exercise layout. Run after every content change. |
| `make setup` | One-time install of the flashcard app: rebuilds the backend venv from scratch and runs `npm install`. |
| `make ingest` | Ingests new or changed cards from `content/flashcards/` into the DB. Cards are keyed by id, so re-running is always safe and study history is kept. |
| `make app` | Runs backend (:8000) and frontend (:5173) together; Ctrl-C stops both. |
| `make backend` | Backend only, with auto-reload. |
| `make frontend` | Frontend only (Vite dev server). |
| `make db-reset` | Deletes the SQLite DB, including all study history. Rebuild with `make ingest`. |

## Skills

Invoke these in Claude Code from the repository root. Every skill reads `study_framework.md` and `learner.md` first and runs `make lint` before finishing.

| Skill | What it does |
|---|---|
| `/plan-course <topic>` | Interviews you about goals, must-have topics, depth, and rigor, proposes chapters (including gaps you may not know you have), writes `content/courses/<course>/plan.md` with `[ ]` checkboxes per section, and creates the `status: planned` chapter stubs. |
| `/create-course @content/courses/<course>/plan.md [NN ...]` | Writes the chapters marked `[X]` in the plan with online research, one sub-agent per chapter, and an independent review pass per chapter before it is marked `reviewed`. |
| `/revise-chapter @<chapter>.md <section> <instruction>, ...` | Revises the addressed sections without renumbering, updates the TOC, and lists the flashcards grounded in those sections so they can be regenerated. |
| `/answer-questions @content/questions/<course>/NN_<chapter>.md` | Answers every open `- [ ]` question, and per question decides whether to revise the chapter and whether to add a flashcard. The core feedback loop. |
| `/create-flashcards @content/courses/<course>[/NN_<chapter>.md] [sections]` | Generates or extends decks strictly grounded in the chapter: `recall` cards for exact knowledge, `explain` cards for the learning objectives. Then `make ingest`. |
| `/update-flashcards` | Applies the open change requests made from the flashcard app's "request changes" button (`content/flashcards/change_requests.jsonl`) to the cards, keeping ids. Then `make ingest`. |
| `/create-exercise @content/courses/<course>/NN_<chapter>.md [sections]` | Creates a self-contained hands-on exercise directory (README, exercise.md, Makefile with setup/test/run/clean, tests, reference solution, data) and verifies the solution passes the tests. |
| `/create-pdf @content/courses/<course> <instructions> ...` | Assembles selected courses, chapters, or sections into a book-style LaTeX PDF without altering the content. |

## Daily loop

1. Read a chapter. Write what you did not understand into `content/questions/<course>/NN_<chapter>.md` as `- [ ]` items.
2. Run `/answer-questions` on that file. The chapter gets fixed where it was unclear, and cards get added where something is worth remembering.
3. Study in the flashcard app (`make app`). Use "request changes" on any card that is wrong or unclear; apply them later with `/update-flashcards`.
4. Practice with `/create-exercise` for the chapter.

See [`flashcard_app/README.md`](flashcard_app/README.md) for the app's study modes, deck format, and API.
