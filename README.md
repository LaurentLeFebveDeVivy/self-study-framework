# Self-Study Framework

A personal framework for studying with agents without letting them do the understanding. I write the chapters and the questions I want to be tested on; agents answer those questions strictly from my chapters to build flashcards, review my chapters for errors and gaps, and propose what a course is still missing. The full specification is in [`study_framework.md`](study_framework.md); the learner profile is in [`learner.md`](learner.md).

```
study_framework.md          the spec every skill follows
learner.md                  who the learner is and how they learn best
CLAUDE.md                   entry point for agents
content/
  tags.md                   controlled tag vocabulary for flashcards
  courses/<course>/         chapters, written by hand: NN_<chapter>.md
  flashcards/<course>/raw/  raw questions, written by hand, one file per chapter
  flashcards/<course>/      decks made from the raw questions (+ retired_ids.txt, change_requests.jsonl)
archive/courses/<course>/   old agent-written chapters, reference only
assets/<course>/<chapter>/  images used by chapters
flashcard_app/              offline spaced-repetition app for the phone (FastAPI + React PWA)
tools/lint.py               structural checks over content/
.claude/skills/             the skills listed below
```
`<course>` is a course directory such as `machine_learning`, or a course grouped under a topic such as `agentic_engineering/coding_agents`. Card ids use only the course's own name (`coding_agents-01-0001`), so courses can be regrouped without losing study history. See Courses in [`study_framework.md`](study_framework.md).
## Setup

Requirements: macOS with [Homebrew](https://brew.sh), and [Claude Code](https://claude.com/claude-code) for the skills. `make lint` only needs Python 3.

```bash
git clone <this repo> && cd self-study-framework
make setup       # installs uv, Node and mkcert, and the flashcard app's dependencies
make install     # serves the flashcard app from this Mac, in the background
make phone-setup # installs it on your iPhone
```

The flashcard app runs on the iPhone, works offline, and syncs with the Mac over Wi-Fi. [`flashcard_app/README.md`](flashcard_app/README.md) explains every step, how to add more phones or move to a new Mac, and how to use the app.

## Makefile commands

Run everything from the repository root. `make help` lists every command, grouped by task.

| Command | What it does |
|---|---|
| `make lint` | Structural checks over `content/`: chapter title and section numbering, links and images, deck format, card ids (unique, never retired) and sources, tags, raw question files. Run after every content change. |
| `make check` | Everything: `make lint`, then `make check-app` for the app's code style, types, unit tests and browser tests. CI runs both on every push to `main`. |
| `make setup` / `make install` | Install the tools, then make this Mac serve the flashcard app: certificates, background server, firewall and daily backups. |
| `make phone-setup` / `make device name=iphone` | Install the app on a phone, then pair it. |
| `make ingest` | Loads the decks into the app now and reports problems. Not needed day to day: every sync picks up deck changes. |
| `make status` / `make doctor` | Show what the app stores, and check the whole setup. |
| `make deploy` | Publish a new version of the app to the phones. |
| `make backup` | Back up the study history to the `data-backups` branch (also runs daily). |
| `make dev` | Run the app locally with hot reload, on a separate database. |

## Skills

Invoke these in Claude Code from the repository root. Every skill reads `study_framework.md` and `learner.md` first and runs `make lint` before finishing. No skill writes chapter text.

| Skill | What it does |
|---|---|
| `/create-flashcards @content/flashcards/<course>/raw/NN_<chapter>.md [ids]` | Answers each new `- Q:` question strictly from the chapter, has every card checked against the chapter by an independent agent, and writes the cards into the deck. Lists every question the chapter cannot fully answer instead of inventing an answer. With card ids, regenerates those cards from the current chapter. |
| `/review-chapter @content/courses/<course>/NN_<chapter>.md [sections]` | Reports only what is clearly inconsistent, wrong (verified against sources), or missing, each with section, quote, evidence, and a suggested fix. No nit-picks; never edits the chapter. |
| `/propose-chapters @content/courses/<course> [focus]` | Maps what the course covers and proposes chapters that belong to it, with reasons, connections to existing chapters, a section outline, and sources. |
| `/update-flashcards` | Applies the open change requests made in the flashcard app (`content/flashcards/change_requests.jsonl`) to the cards, keeping ids and keeping answers grounded in the chapter. |
| `/create-pdf @content/courses/<course> <instructions> ...` | Assembles selected courses, chapters, or sections into a book-style LaTeX PDF without altering the content. |

## Study loop

1. Write a chapter in `content/courses/<course>/NN_<chapter>.md`, and the questions you want to be tested on in `content/flashcards/<course>/raw/NN_<chapter>.md` as `- Q: ...` lines.
2. Run `/review-chapter` on the chapter and fix what it finds.
3. Run `/create-flashcards` on the raw file. Extend the chapter where it could not answer a question, then run it again: only the open questions are processed.
4. Study in the flashcard app on your phone, anywhere. Use **Request a change** on any card that is wrong or unclear, and apply the requests later with `/update-flashcards`.
5. Run `/propose-chapters` on the course when deciding what to write next.

See [`flashcard_app/README.md`](flashcard_app/README.md) for setting up and using the app, and its design document for how it works.
