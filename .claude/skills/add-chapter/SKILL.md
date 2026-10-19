---
name: add-chapter
description: Scope and write a single new chapter appended to an existing course, from a short interview through a learner-approved outline to a fully researched, reviewed chapter. Use when the learner wants to add one chapter to a course without re-planning the whole course.
argument-hint: @content/courses/<course> <topic or description>
---

# Add a chapter

Read `study_framework.md` (Chapters, Tags, Quality Gate, Skills) and `learner.md` fully before starting. This skill is `/plan-course`'s interview and outline step compressed to one chapter, followed by `/create-course`'s research, writing, and review pipeline for that one chapter.

The course directory must already exist. If it does not, tell the learner to use `/plan-course` instead and stop.

## 1. Orient

- Read every sibling chapter in the course: frontmatter (`chapter`, `title`, `tags`, `prerequisites`, `status`) and section/subsection titles. This is how you avoid duplicating scope, find true prerequisites, and match the course's established depth and style.
- Read `content/courses/<course>/plan.md` if it exists.
- The new chapter's number is the highest existing `NN` in the course plus one. Chapters are always appended, never inserted or renumbered: an earlier chapter's number is addressed by its own flashcards, questions, and exercises, and by every later chapter's `prerequisites`. If the learner's request implies the new chapter is conceptually a prerequisite for existing chapters (it should be read *before* a lower-numbered one), say so explicitly and confirm with the learner that the file number will still be higher than what it logically precedes — do not renumber anything to make it fit.

## 2. Interview

Use AskUserQuestion for whatever the learner's initial request left open. Always cover, but skip anything already answered:

1. **Scope and boundaries.** What is explicitly in and out of this chapter. Check it against sibling chapters so it doesn't overlap one that exists, and isn't really two chapters.
2. **Prerequisites.** Which existing chapters (by number) this one builds on, and whether any existing or future chapter will need to build on this one.
3. **Depth and rigor.** Easy/intuitive vs. detailed/technical, and how strong the mathematical rigor should be. Default to the depth and rigor already established by sibling chapters (infer, don't ask, when the course has a clear precedent); ask only if the request seems to diverge from it or the course has no precedent yet.
4. **Must-include material.** Specific sub-topics, examples, or sources the learner already has in mind, to ground research and make sure nothing they care about is missed.
5. **Tags.** Propose tags from `content/tags.md`; ask only if none fit and a new one looks necessary.

As with `/plan-course`, the learner may have gaps they can't see — proactively flag a prerequisite or adjacent concept they didn't mention if the chapter would be hard to follow without it.

## 3. Draft the outline

Draft, in the same shape as a `plan.md` chapter block:

```markdown
### NN <Chapter title>
<2 to 4 sentences: scope, why it earns its keep, prerequisites>
- 1. <Section title>: <one-line description, why it earns its keep>
  - 1.1 <Subsection>: <description>
- 2. ...
```

Plus a draft `## Learning Objectives` (4 to 8 verb-led bullets) and the `tags` / `prerequisites` frontmatter values.

## 4. Outline review

Present the outline as plain markdown, not a form. The learner can merge, split, reorder, add, or cut sections, or redirect scope entirely. Iterate until they approve it. Do not start writing the full chapter before this approval.

## 5. Write the chapter

Once approved:
1. Research online (official docs, papers, primary sources); collect the references actually used.
2. Write `content/courses/<course>/NN_<chapter>.md` in the exact structure from `study_framework.md`: frontmatter (`status: drafted`), H1, Learning Objectives (finalized against the approved outline), Table of Contents, numbered body matching the approved outline exactly, Key Takeaways, References.
3. Apply the writing rules: bold key terms, mermaid for flows/architectures, monospace tables or ASCII for byte layouts and state traces, `$...$` math with worked numerical examples, realistic examples, trade-offs, production considerations, everything in `learner.md`.
4. Run every runnable code block; label fragments that cannot be run in the surrounding prose.
5. Keep the chapter within 800 to 2,500 lines; if the approved outline clearly needs more, propose a split to the learner rather than writing an oversized chapter.

Add any new tags to `content/tags.md` first.

## 6. Review gate

Spawn a separate reviewer sub-agent that did not write the chapter, with the chapter, `learner.md`, and this checklist:

- Technical accuracy: every claim correct; fact, heuristic, and speculation distinguished.
- Grounding: References lists only consulted sources; nothing invented.
- No black boxes: every mechanism the chapter relies on is explained or explicitly scoped out with a pointer.
- `learner.md` adherence: intuition first, mechanisms, worked examples, diagrams where they help, trade-offs, production notes.
- Structure: lint-clean, TOC matches headings, objectives verifiable, Key Takeaways reflect the body.
- Code: runnable blocks were run; fragments labelled.

Fix the defects found. Repeat once more if the first pass found accuracy problems. Then set `status: reviewed` and `last_revised`.

## 7. Sync the plan

If `content/courses/<course>/plan.md` exists, append the approved outline as a new chapter block under `## Chapters`, with every section marked `[X]` (it is already written, not pending selection). If `plan.md` does not exist, skip this step without creating one.

## 8. Finish

- Run `make lint`; fix everything it reports.
- Report: chapter number and title, lines, sections, review findings fixed, open uncertainties (ask the learner about these with AskUserQuestion rather than guessing).
- Suggest next steps: `/create-flashcards` and `/create-exercise` for the new chapter.
