---
name: create-course
description: Write the chapters of a course from its plan.md, with online research, sub-agents per chapter, and an independent review pass per chapter. Use after /plan-course when the learner has marked the sections to keep.
argument-hint: @content/courses/<course>/plan.md [NN ...]
---

# Create a course

Read `study_framework.md` (Chapters, Tags, Quality Gate, Skills > create-course) and `learner.md` fully. Then read the plan. Only sections marked `[X]` are written. If the plan has no `[X]` at all, ask the learner whether to treat every section as kept.

Quality is above all else: more research, more tokens, and more time are acceptable. Never fabricate sources.

## 1. Scope

- Chapters to write: those given as `NN` arguments, otherwise every chapter in the plan whose file is `status: planned`. Confirm the list with the learner before starting.
- For each chapter, note its prerequisites. Chapters are written in number order so later ones can reference earlier ones by section number.

## 2. Per chapter: research and outline

Delegate each chapter to a sub-agent (one at a time when chapters depend on each other, in parallel otherwise). Each sub-agent receives: the full chapter spec from `study_framework.md`, `learner.md`, the plan section for that chapter, the list of existing chapters and their section titles (for cross-references without repetition), and `content/tags.md`.

The sub-agent:
1. Researches online (official docs, papers, primary sources) and collects the references it actually uses.
2. Drafts the outline: numbered sections and subsections matching the kept plan sections, in the "intuition before formalism" progression from `learner.md` where it fits.
3. Writes the chapter in the exact structure: frontmatter (`status: drafted`), H1, Learning Objectives (4 to 8 verb-led bullets), TOC, numbered body, Key Takeaways, References.
4. Applies the writing rules: bold key terms, precise definitions, mermaid for flows and architectures, monospace tables or ASCII for byte layouts and state traces, `$...$` math with worked numerical examples, realistic examples, trade-offs, production considerations.
5. Runs every runnable code block (Python via a venv, Go via `go run`, C++ via the available toolchain). Blocks that cannot be run are marked as fragments in prose.
6. Keeps the chapter within 800 to 2,500 lines; if the plan needs more, proposes a split to the learner rather than writing a 4,000-line chapter.

## 3. Per chapter: review gate

Spawn a separate reviewer sub-agent that did not write the chapter. It receives the chapter, `learner.md`, and this checklist, and returns a list of concrete defects with section numbers:

- Technical accuracy: every claim correct; distinguish established fact, heuristic, and speculation.
- Grounding: References lists only consulted sources; nothing invented (URLs, numbers, API names).
- No black boxes: every mechanism the chapter relies on is explained or explicitly scoped out with a pointer.
- `learner.md` adherence: intuition first, mechanisms, worked examples with intermediate steps, diagrams where they help, connections to Python/Go/recsys knowledge, trade-offs, production notes.
- Structure: lint-clean, TOC matches headings, objectives are verifiable, Key Takeaways reflect the body.
- Code: runnable blocks were run; fragments labelled.

The writer sub-agent fixes the defects. Repeat the review once more if the first pass found accuracy problems. Then set `status: reviewed` and `last_revised`.

## 4. Finish

- Run `make lint`; fix everything it reports.
- Report per chapter: lines, sections, review findings fixed, open uncertainties.
- Ask the learner anything that stayed uncertain (AskUserQuestion) rather than guessing.
- Suggest the next steps: `/create-flashcards` and `/create-exercise` for the new chapters.
