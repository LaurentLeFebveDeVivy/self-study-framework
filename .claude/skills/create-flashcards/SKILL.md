---
name: create-flashcards
description: Generate or extend flashcard decks for a course, a chapter, or specific sections, strictly grounded in the chapter text, in the deck format the flashcard app ingests. Use when the learner asks for flashcards or cards for some content.
argument-hint: @content/courses/<course>[/NN_<chapter>.md] [<section>, <section> ...]
---

# Create flashcards

Read `study_framework.md` (Flashcards, Tags) and `learner.md`. Cards exist to move chapter content into long-term memory; they never introduce material the chapter does not contain.

## 1. Scope

- `@content/courses/<course>`: every chapter in the course that is not `status: planned`.
- `@content/courses/<course>/NN_<chapter>.md`: that chapter.
- Trailing numbers (`3.2, 4`): only those sections or subsections.

For each chapter read the full chapter and the existing deck `content/flashcards/<course>/NN_<chapter>.md`. Existing cards are kept untouched; do not duplicate a card that already covers the same fact (compare questions and sources).

## 2. Write cards

Deck format (exact):

```markdown
---
course: <course>
chapter: <N>
---
# <Chapter title, identical to the chapter H1>

## <N>. <Section title copied verbatim from the chapter>

### Q: <question on one line>
id: <course>-<NN>-<seq>
source: <N> or <N.M>
kind: recall | explain
tags: <a, b from content/tags.md>

<answer in markdown>
```

Rules:
- `id`: next free four-digit sequence in this deck (highest existing + 1). Never reuse or renumber.
- `source`: the most specific section the card is grounded in.
- Section headings in the deck mirror the chapter's `## N. Title` lines verbatim; cards go under the section that contains their source.
- When the question needs a code block or table, put it after the question line and separate the answer with a standalone `A:` line.
- Math as `$...$` / `$$...$$`. No mermaid in cards; small ASCII or tables are fine.

Card design:
- `recall` cards: one exact piece of knowledge, phrased so a precise answer exists (definition, formula, rule, the one reason, the three steps). The answer is self-contained: a reader who forgot the chapter should relearn the fact from the answer alone.
- `explain` cards: one per learning objective at least, plus one per major mechanism or trade-off. The question invites the learner to explain; the answer is the bulleted list of points the explanation must touch, each with a one-sentence explanation.
- Density: per chapter section, as many cards as there are things worth remembering, typically 4 to 10. Prefer cards about mechanisms, causes, and distinctions over cards about trivia. Numbers worth a card: those that drive design decisions.
- Avoid: yes/no questions, questions answerable from their own wording, cards that bundle unrelated facts.

## 3. Finish

Run `make lint` and fix what it reports. Report cards added per section and the id range, and tell the learner the cards reach the flashcard app at its next sync.
