---
name: revise-chapter
description: Revise one or more numbered sections of an existing chapter according to the learner's instructions, keep structure and TOC consistent, and flag flashcards grounded in the revised sections. Use for "fix section 3.2", "add a worked example to 4", "clarify" requests on a chapter.
argument-hint: @content/courses/<course>/NN_<chapter>.md <section> <instruction>[, <section> <instruction> ...]
---

# Revise chapter sections

Read `study_framework.md` (Chapters, Quality Gate) and `learner.md`. Then read the whole chapter, not only the targeted sections, so the revision stays consistent with what the rest of the chapter already established.

## 1. Parse the request

The arguments are the chapter path followed by `<section> <instruction>` pairs separated by commas. `<section>` is a section (`4`) or subsection (`3.2`) number. If an instruction is ambiguous (what exactly is unclear, which example, how deep), ask with AskUserQuestion before editing.

## 2. Revise

For each pair:
- Edit only within the addressed section. Keep its number and title unless the instruction says otherwise.
- Never renumber existing sections. New material goes into the section, or into a new subsection appended at the end of that section (next free `N.M`). If a genuine split is needed, propose it and wait for approval, since it changes addresses used by decks and question files.
- Follow the writing rules: bold key terms, diagrams where they help, worked examples with intermediate steps, run any new runnable code.
- Research online when the instruction asks for facts you are not certain about, and add consulted sources to References.
- Update the TOC if headings changed, Learning Objectives or Key Takeaways if the substance changed, and `last_revised`. Keep `status` as is unless a new reviewed pass was done.

## 3. Propagate

- Find cards in `content/flashcards/<course>/NN_<chapter>.md` whose `source:` is in a revised section (or any subsection of a revised section). List them with id and question. Ask the learner whether to regenerate them; on yes, rewrite their answers (and questions if needed) in place, keeping ids.
- Check `content/questions/<course>/NN_<chapter>.md` for open questions the revision now answers; mention them.

## 4. Finish

Run `make lint`, fix what it reports, and summarize: sections changed, what changed, cards affected. If cards changed, tell the learner the changes reach the flashcard app at its next sync.
