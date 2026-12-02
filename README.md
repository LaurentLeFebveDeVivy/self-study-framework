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
flashcard_app/              offline spaced-repetition app for the phone (FastAPI + React PWA)
tools/lint.py               structural checks over content/
.claude/skills/             the skills listed below
```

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
| `make lint` | Structural checks over `content/` and `hands_on_coding/`: frontmatter, numbering, TOC, tags, card ids and sources, question format, exercise layout. Run after every content change. |
| `make check` | Everything: `make lint`, then `make check-app` for the app's code style, types, unit tests and browser tests. CI runs both on every push to `main`. |
| `make setup` / `make install` | Install the tools, then make this Mac serve the flashcard app: certificates, background server, firewall and daily backups. |
| `make phone-setup` / `make device name=iphone` | Install the app on a phone, then pair it. |
| `make ingest` | Loads the decks into the app now and reports problems. Not needed day to day: every sync picks up deck changes. |
| `make status` / `make doctor` | Show what the app stores, and check the whole setup. |
| `make deploy` | Publish a new version of the app to the phones. |
| `make backup` | Back up the study history to the `data-backups` branch (also runs daily). |
| `make dev` | Run the app locally with hot reload, on a separate database. |

## Skills

Invoke these in Claude Code from the repository root. Every skill reads `study_framework.md` and `learner.md` first and runs `make lint` before finishing.

| Skill | What it does |
|---|---|
| `/plan-course <topic>` | Interviews you about goals, must-have topics, depth, and rigor, proposes chapters (including gaps you may not know you have), writes `content/courses/<course>/plan.md` with `[ ]` checkboxes per section, and creates the `status: planned` chapter stubs. |
| `/create-course @content/courses/<course>/plan.md [NN ...]` | Writes the chapters marked `[X]` in the plan with online research, one sub-agent per chapter, and an independent review pass per chapter before it is marked `reviewed`. |
| `/revise-chapter @<chapter>.md <section> <instruction>, ...` | Revises the addressed sections without renumbering, updates the TOC, and lists the flashcards grounded in those sections so they can be regenerated. |
| `/answer-questions @content/questions/<course>/NN_<chapter>.md` | Answers every open `- [ ]` question, and per question decides whether to revise the chapter and whether to add a flashcard. The core feedback loop. |
| `/create-flashcards @content/courses/<course>[/NN_<chapter>.md] [sections]` | Generates or extends decks strictly grounded in the chapter: `recall` cards for exact knowledge, `explain` cards for the learning objectives. The app picks them up at its next sync. |
| `/create-flashcards-from-own-questions @content/flashcards/<course>/raw/NN_<chapter>.md` | Converts the question-answer pairs you wrote while reading into cards in the chapter's deck. Reformats and fixes real mistakes only; never rewrites or adds content unless an entry says `[expand: ...]`. The app picks them up at its next sync. |
| `/update-flashcards` | Applies the open change requests made in the flashcard app (`content/flashcards/change_requests.jsonl`) to the cards, keeping ids. The app picks up the changes at its next sync. |
| `/create-exercise @content/courses/<course>/NN_<chapter>.md [sections]` | Creates a self-contained hands-on exercise directory (README, exercise.md, Makefile with setup/test/run/clean, tests, reference solution, data) and verifies the solution passes the tests. |
| `/create-pdf @content/courses/<course> <instructions> ...` | Assembles selected courses, chapters, or sections into a book-style LaTeX PDF without altering the content. |

## Daily loop

1. Read a chapter. Write what you did not understand into `content/questions/<course>/NN_<chapter>.md` as `- [ ]` items.
2. Run `/answer-questions` on that file. The chapter gets fixed where it was unclear, and cards get added where something is worth remembering.
3. Study in the flashcard app on your phone, anywhere. Use **Request a change** on any card that is wrong or unclear, and apply the requests later with `/update-flashcards`.
4. Practice with `/create-exercise` for the chapter.

See [`flashcard_app/README.md`](flashcard_app/README.md) for setting up and using the app, and its design document for how it works.
