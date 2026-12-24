# Self-Study Framework

This repository is a personal study framework. The learner writes the chapters and the flashcard questions by hand; agents answer the questions from those chapters, review chapters, and propose new ones. Every session, skill or not, follows two documents:

- `study_framework.md`: the spec. Content types (chapters, raw questions, flashcards), their exact file formats, the repository layout, the quality gate, and the skills.
- `learner.md`: who the learner is, what they know, and how they learn best.
- `learner.private.md`, if it exists: private additions to `learner.md`. It is gitignored; never copy its contents into committed files.

Read them before creating or editing anything under `content/`.

## Rules that apply to every session

- Never write or rewrite chapter text in `content/courses/`. The learner writes chapters. Report problems instead (see `/review-chapter`); structural fixes such as heading numbers only when asked.
- Flashcard answers come only from the learner's chapter, never from your own knowledge. A question the chapter does not answer gets no card; say so.
- Chapters, raw question files, and decks share the same `<course>/NN_<chapter>.md` name. Never place files elsewhere.
- Section numbers (`## 3.`, `### 3.5`) are stable addresses that cards point at.
- Flashcard ids are never reused or changed: new cards continue after the highest id in the deck and in `retired_ids.txt`, and removed cards' ids go into `retired_ids.txt`.
- Tags come only from `content/tags.md`. Add a tag there before using it.
- `archive/` holds old agent-written chapters. Never use them as a source for cards or reviews.
- Run `make lint` after any change to `content/` and fix what it reports before finishing.
- When explaining something ad hoc in chat, follow `learner.md` (intuition first, mechanisms, worked examples, diagrams, trade-offs).

## Commands

```
make lint      # structural checks over content/
make ingest    # load the decks into the flashcard app now and report deck problems
make dev       # run the flashcard app locally (http://localhost:5173)
make check     # everything: content lint, app code style, types, tests, browser tests
make help      # every command, including phone setup (see flashcard_app/README.md)
```

## Skills

`/create-flashcards`, `/review-chapter`, `/propose-chapters`, `/update-flashcards`, `/create-pdf`. Their contracts are in `study_framework.md` under Skills; their instructions in `.claude/skills/`.
