# Self-Study Framework

This repository is a personal study framework. Every session, skill or not, follows two documents:

- `study_framework.md`: the spec. Content types (chapters, questions, flashcards, exercises), their exact file formats, the repository layout, the quality gate, and the skills.
- `learner.md`: who the learner is, what they know, and how they learn best. All content is written for this person.

Read both before creating or editing anything under `content/` or `hands_on_coding/`.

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
make ingest    # load decks from content/flashcards into the flashcard app DB
make app       # run the flashcard app (backend :8000, frontend :5173)
```

## Skills

`/plan-course`, `/create-course`, `/add-chapter`, `/revise-chapter`, `/answer-questions`, `/create-flashcards`, `/update-flashcards`, `/create-exercise`, `/create-pdf`. Their contracts are in `study_framework.md` under Skills; their instructions in `.claude/skills/`.
