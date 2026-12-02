---
name: create-flashcards-from-own-questions
description: Convert the learner's hand-written question-answer pairs for a chapter (content/flashcards/<course>/raw/NN_<chapter>.md) into cards in the canonical deck format the flashcard app ingests, reformatting and correcting mistakes only, never rewriting or adding content. Use when the learner says "convert my raw flashcards" or runs /create-flashcards-from-own-questions on a raw file.
argument-hint: @content/flashcards/<course>/raw/NN_<chapter>.md
---

# Create flashcards from the learner's own questions

Read `study_framework.md` (Flashcards, Tags) and `learner.md`. The learner wrote these question-answer pairs while reading the chapter; they already decided what is worth remembering and how to say it. Your job is clerical: put each pair into the deck format, assign the metadata, and fix real mistakes. **You are a formatter and proofreader, not an author.**

## 1. Scope and inputs

The argument is one raw file `content/flashcards/<course>/raw/NN_<chapter>.md`. From its name derive:

- the chapter `content/courses/<course>/NN_<chapter>.md` (read it fully; it is the ground truth for sources and corrections),
- the deck `content/flashcards/<course>/NN_<chapter>.md` (create it if absent, extend it if present; existing cards are never touched),
- `content/tags.md`.

If the raw file name does not match a chapter, stop and ask which chapter it belongs to.

## 2. Reading the raw file

The raw file is deliberately unformatted. Parse it tolerantly:

- Entries are separated by one or more blank lines. Within an entry the first paragraph (or the line starting with `Q:`) is the question; everything after it (or after a line starting with `A:`) is the answer. `Q:`/`A:` prefixes, list dashes, and numbering are all optional.
- Optional hints may appear in square brackets anywhere in the question line and are removed from the card text:
  - `[recall]` or `[explain]`: the card kind.
  - `[source: 3.2]`: the grounding section.
  - `[tags: a, b]`: tags, which must exist in `content/tags.md`.
  - `[expand: <what to add>]`: explicit permission to add the described context to the answer. This is the **only** way content gets added.
- Lines that are HTML comments (`<!-- ... -->`) are notes to you, not card text. An entry that already carries an `<!-- id: ... -->` comment was converted in an earlier run: skip it.
- An entry with a question but no answer is skipped and listed in the report as "no answer yet". Never write an answer the learner did not write.

Keep the entries in file order. Never split one entry into two cards or merge two entries into one, even when a card-design rule would suggest it. The learner's cut is the cut.

## 3. What you may and may not change

Allowed, and expected:

- **Formatting.** Markdown structure for the answer (paragraphs, bullets, a small table, a fenced code block with a language, `$...$` / `$$...$$` for math). Put a long code block or table that belongs to the question after the question line and separate the answer with a standalone `A:` line. No mermaid.
- **Language mechanics.** Spelling, grammar, punctuation, capitalisation of terms, consistent terminology with the chapter (e.g. the chapter's spelling of a named concept). The learner's wording, sentence order, and level of detail stay.
- **Actual mistakes.** A factual error, a wrong number, a wrong formula, a wrong name, an inverted condition. Correct it only when the chapter (or, failing that, an authoritative source) shows it is wrong, keep the correction minimal, and list every correction in the report with the chapter section that justifies it. When you suspect an error but cannot verify it, leave the text and flag it instead.

Not allowed:

- Rewriting a question or answer into "better" flashcard style, adding a preamble, a motivation, an example, a trade-off, or a "why it matters" the learner did not write.
- Adding bullets, facts, or precision the learner left out, unless the entry carries `[expand: ...]`, and then only what the hint asks for.
- Removing anything the learner wrote, except the bracket hints and comment lines.
- Changing a question's intent (e.g. turning a yes/no question into an open one). If a question is unanswerable as written, leave it and flag it.

When in doubt, leave it as written and mention it in the report.

## 4. Metadata per card

For each entry produce, in the deck format from `study_framework.md`:

- `id`: next free four-digit sequence in the deck (highest existing + 1, continuing across entries). Never reuse or renumber.
- `source`: the hint if given; otherwise the most specific section or subsection of the chapter whose text contains the fact the answer states. If no section covers it, ask the learner with AskUserQuestion (batch all such entries into one question) rather than guessing.
- `kind`: the hint if given; otherwise `explain` when the question asks to explain, compare, trace, or justify and the answer is a list of points, else `recall`.
- `tags`: the hint if given; otherwise one to three tags from `content/tags.md` taken from the chapter's frontmatter tags and the section's `<!-- tags: -->` comment, matching the card's topic. Never invent a tag; if a needed tag is missing from `content/tags.md`, say so in the report instead of adding it.

Place each card under the deck heading `## <N>. <Title>` of the section that contains its source, copied verbatim from the chapter. Create the heading if the deck lacks it, in chapter order; append cards at the end of their section.

## 5. Mark converted entries

After writing the deck, append `<!-- id: <card id> -->` as the last line of each converted entry in the raw file, so a later run of this skill on the same file (after the learner appended more entries) converts only the new ones. Change nothing else in the raw file. Later edits to a card go through `/update-flashcards` or directly in the deck, not through the raw file.

## 6. Finish

Run `make lint` and fix what it reports in the deck. Then report:

- cards added per section and the id range,
- every correction made, as "card id: what changed, justified by section N.M",
- entries skipped (already converted, no answer yet) and entries flagged (unverifiable suspicion, unanswerable question, missing tag),
- that the cards reach the flashcard app at its next sync.
