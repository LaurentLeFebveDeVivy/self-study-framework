---
name: propose-chapters
description: Map what an existing course already covers and propose new chapters that conceptually belong to it, each with why it earns its place, how it connects to the existing chapters, and a section outline the learner can write from. Writes nothing unless asked. Use when the learner runs /propose-chapters or asks what to add to a course.
argument-hint: @content/courses/<course> [focus or constraints]
---

# Propose chapters for a course

Read `study_framework.md` (Courses, Chapters) and `learner.md`. The learner writes every chapter by hand, so a proposal is valuable only if the learner should spend hours writing and studying that chapter. Propose few, well-argued chapters rather than a long list.

The argument is a course directory `content/courses/<course>`, where `<course>` may include a topic (`agentic_engineering/coding_agents`), optionally followed by a focus or constraints ("more on serving", "no more than three", "foundations only"); follow them.

## 1. Map what is covered

- Read every chapter of the course (`NN_<chapter>.md`). Look at the body, not just the headings: record per chapter the concepts it actually explains, the concepts it uses without explaining, and the sections that are still headings without a body (planned by the learner, so treat them as covered).
- Other `.md` files in the course directory, such as `0X_<topic>.md` placeholders, are chapters the learner already intends to write. Treat them as covered too.
- Skim the headings of the other courses in `content/courses/`, including courses grouped under topics, so you do not propose something that already lives elsewhere, and note real overlaps. Courses in the same topic as this one are the most likely to overlap.
- The learner's raw questions in `content/flashcards/<course>/raw/` show what they care about. Questions with no matching chapter are a strong signal.
- `archive/courses/<course>/`, if it exists, holds older agent-written chapters. Their topics show what the learner once wanted in the course; use them as a signal only, never as content.

## 2. Find the gaps

Work out what the course is about from its name, its chapters, and the learner's goals in `learner.md`. Then look for chapters that belong to it, in this order of value:

1. **Foundations the course assumes**: concepts existing chapters rely on but no chapter explains (a chapter that uses gradients of a loss without a chapter on the loss functions themselves).
2. **Missing core topics**: what a well-designed course or textbook on this subject would clearly cover and this course does not. Check your picture against current sources with web search (syllabi, standard textbooks, authoritative surveys, official documentation), so the proposals reflect the field as it is now, not only your memory.
3. **Natural extensions**: the next step from existing chapters toward the learner's goals (production, scale, evaluation, the systems the learner works on).

Exclude topics that belong to a different course, that one section of an existing chapter could cover, or that do not serve the learner's goals. When a gap is better closed by a new section in an existing chapter, say so instead of proposing a chapter.

## 3. Report

Present three to eight proposals, ranked by value, each with:

- **Title** and the number it would get (the next free chapter number; existing chapters are never renumbered),
- **Why it belongs**: the gap it closes and its kind (foundation, core topic, extension),
- **Connections**: which existing chapters it builds on or that need it, with section numbers where specific,
- **Outline**: four to eight numbered section headings (`1. ...`), each with a one-line description of what it covers. This is a starting skeleton for the learner, not chapter text.
- **Sources**: two or three authoritative references to write from, as links.

Then:

- **Considered but not proposed**: topics you rejected, each with the reason (belongs in another course, too thin for a chapter, better as a section of chapter N, off the learner's goals).
- **Placement issues**, only if clear: an existing chapter that conceptually belongs to a different course, or a proposal that would fit better as a new course in the same topic.

## 4. On request only

If the learner picks proposals and asks for files, create `content/courses/<course>/NN_<chapter>.md` for each, containing only the `# Title` and the numbered section headings from the outline, with no body text. Then run `make lint`. Never write chapter prose.
