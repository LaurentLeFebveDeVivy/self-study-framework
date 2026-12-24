---
name: create-flashcards
description: Turn the learner's hand-written raw questions for a chapter (content/flashcards/<course>/raw/NN_<chapter>.md, lines starting with "- Q:") into flashcards in the deck format the flashcard app ingests, answering every question strictly from the learner's own chapter text and never from outside knowledge. Reports every question the chapter cannot fully answer instead of making up an answer. Use when the learner runs /create-flashcards or asks to turn their raw questions into cards.
argument-hint: @content/flashcards/<course>/raw/NN_<chapter>.md [card ids to regenerate]
---

# Create flashcards from raw questions

Read `study_framework.md` (Chapters, Flashcards, Tags). The learner wrote the chapter by hand and wrote the questions by hand. Your job is to give each question the answer **the chapter gives**, in the deck format. You are not an author: the chapter is the only source of truth, even where you know more or believe you know better.

**The grounding rule.** Every statement in an answer must be traceable to text in the chapter. You may paraphrase, condense, reorder, and combine statements from several places, and draw a conclusion that follows directly from them, such as a computation from given numbers. You may not add facts, definitions, examples, numbers, intuitions, caveats, or justifications the chapter does not contain, however true or helpful they are. If a correct answer needs anything the chapter does not say, the question is **not answered by the chapter**: write no card and report it.

## 1. Inputs

The first argument is one raw file `content/flashcards/<course>/raw/NN_<chapter>.md`, where `<course>` is the course path and may include a topic (`agentic_engineering/coding_agents`). From its name derive:

- the course name, the last segment of `<course>` (`coding_agents`), for the deck's `course:` frontmatter and the card ids (`coding_agents-01-0001`). Never put the topic in either.

- the chapter `content/courses/<course>/NN_<chapter>.md`. If it does not exist, stop and say so: there is nothing to ground the answers in.
- the deck `content/flashcards/<course>/NN_<chapter>.md` (create it if absent, extend it if present),
- `content/flashcards/<course>/retired_ids.txt` (ids that must never be used again),
- `content/tags.md`.

Read the chapter **completely**, in parts if it is long. Searching for terms alone is not enough: an answer often depends on a definition or a condition stated elsewhere in the chapter.

Optional further arguments are card ids to **regenerate**: their questions are answered again from the current chapter and the cards replaced in place, keeping their ids. Use this after the learner changed the chapter or reworded a question.

## 2. Read the raw file

- A question is a top-level line starting with `- Q:`, plus any indented lines that continue it (for example a display formula or a code block that belongs to the question).
- Indented sub-items under a question, such as `- A: ...`, are the learner's own notes. **Never use them as a source.** Read them only to notice where the learner expects something the chapter does not say, or the opposite, and report that (step 6).
- `## N. Title` headings group questions by section. They hint where to look, but the answer may sit anywhere in the chapter.
- An HTML comment on or under a question, other than an id marker, is a note to you (for example the kind of card wanted, or what to focus on). Follow it as long as the grounding rule holds.
- A question whose `- Q:` line already ends with `<!-- id: ... -->` was converted in an earlier run. Skip it, unless its id is one of the ids to regenerate.

## 3. Ground each question

For every question to process, find the passages in the chapter that answer it, and note their section numbers and the exact sentences. Then classify the question:

- **answered**: the chapter states everything a complete, correct answer needs.
- **partially answered**: the chapter covers part of what is asked. Write no card: a card with half an answer teaches the learner the wrong thing about what to recall.
- **not covered**: the chapter does not address it.
- **only in a figure**: the answer depends on an image the chapter shows but does not spell out in text. Cards cannot show the chapter's images, and you cannot be sure you read the figure as intended.
- **unclear**: the question can be read in more than one way, and the chapter answers a reading the learner may not have meant. Suggest a rewording.
- **chapter conflict**: the chapter contradicts itself on the point, or the statement that would answer it is clearly wrong. Write no card, so the learner does not memorize an error. Recommend `/review-chapter`.

Only **answered** questions become cards. Decide strictly: when in doubt between answered and partially answered, it is partially answered.

## 4. Write the cards

For each answered question, in the deck format from `study_framework.md`:

- **Question**: the learner's wording. Fix only spelling, punctuation, and formatting (math as `$...$`, code in backticks, a stray character such as `graph=` for `graph?`). Never change what is asked. A question with a display formula or code block keeps it in the card body, followed by a standalone `A:` line before the answer.
- **Answer**: answer exactly what was asked, not everything the section says. Use the chapter's terms and notation; copy formulas exactly, together with the meaning of their symbols when the chapter gives it. Bold the key term or phrase of the answer.
  - `recall`: one to three sentences, a formula, or a short list.
  - `explain`: a list of the points a good explanation must touch, each a bold phrase followed by a short explanation, all from the chapter.
  - No mermaid, no images. A small table or a fenced code block with a language is fine when the chapter has it.
- `id`: next free four-digit sequence for this chapter: the highest sequence among the deck's ids **and** the chapter's ids in `retired_ids.txt`, plus one, continuing across cards. Regenerated cards keep their id.
- `source`: the most specific section (`N.M`, or `N` when the answer spans several subsections of section `N`) that contains the core of the answer. It must be a numbered section of the chapter.
- `kind`: `explain` when the question asks to explain, describe, compare, justify, or walk through something and the answer is a list of points; otherwise `recall`.
- `tags`: zero to three tags from `content/tags.md` that fit the card. Never invent one; if a clearly needed tag is missing, mention it in the report.

Place each card under the deck heading `## N. Title` of the section containing its source, copied verbatim from the chapter, with the deck's `# Title` equal to the chapter's H1. Create headings as needed, in chapter order; within a section, append new cards after the existing ones in raw-file order. Existing cards are never touched, except the ones being regenerated, which are replaced where they are.

## 5. Verify independently

Before writing anything, hand the drafted cards to a fresh sub-agent (Agent tool, general-purpose) for a grounding check. Give it the chapter path and, per card, the question, the drafted answer, and the source section; do not give it your passages or your reasoning. Instruct it to read the chapter and, for every card, report:

- each claim in the answer that the chapter does not support, or misstates (with what the chapter actually says),
- whether the answer fully answers the question as asked,
- whether the source section is the right one,

and to judge only against the chapter text, never against its own knowledge.

Then fix every finding: remove or correct unsupported claims and wrong sources. If an answer is no longer complete without the removed claims, reclassify the question as partially answered and drop the card. If you disagree with a finding, re-read the chapter passage; the chapter text decides.

## 6. Write and report

1. Write the deck.
2. In the raw file, append ` <!-- id: <card id> -->` to the end of the `- Q:` line of each converted question. Change nothing else in the raw file. Questions without a card stay unmarked, so a later run picks them up once the chapter covers them.
3. Run `make lint` and fix what it reports in the deck.
4. Report, in this order:
   - **Questions the chapter does not answer.** Always include this section, even if it is empty ("none"). One line per question: the question verbatim, its classification (partially answered, not covered, only in a figure, unclear, chapter conflict), and what is missing or wrong, with the nearest section if there is one. For unclear questions, a suggested rewording.
   - **Where your notes and the chapter disagree**: questions whose `- A:` note says something the chapter contradicts or does not say.
   - **Cards created**: count per section and the id range, plus regenerated ids.
   - Question wording fixes, if any, and missing tags, if any.
   - That the cards reach the flashcard app at its next sync (`make ingest` loads them right away).
