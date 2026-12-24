# Self-Study Framework

This repository is a personal study framework. Every session, skill or not, follows two documents:

- `study_framework.md`: the spec. Content types (chapters, questions, flashcards, exercises), their exact file formats, the repository layout, the quality gate, and the skills.
- `learner.md`: who the learner is, what they know, and how they learn best. All content is written for this person.
- `learner.private.md`, if it exists: private additions to `learner.md`. It is gitignored; never copy its contents into committed files.

Read them before creating or editing anything under `content/` or `hands_on_coding/`.

## Rules that apply to every session

- Chapters, decks, questions, and exercises mirror the same `<course>/NN_<chapter>` structure. Never place files elsewhere.
- Section numbers (`## 3.`, `### 3.5`) are stable addresses. Do not renumber existing sections when revising; add subsections at the end of a section or split explicitly and update the TOC, decks, and question files together.
- Flashcard ids are never reused or changed. New cards get the next free sequence in their deck.
- Tags come only from `content/tags.md`. Add a tag there before using it.
- Code presented as runnable must have been run. Say so in prose when a block is a fragment.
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

`/plan-course`, `/create-course`, `/add-chapter`, `/revise-chapter`, `/answer-questions`, `/create-flashcards`, `/create-flashcards-from-own-questions`, `/update-flashcards`, `/create-exercise`, `/create-pdf`. Their contracts are in `study_framework.md` under Skills; their instructions in `.claude/skills/`.
