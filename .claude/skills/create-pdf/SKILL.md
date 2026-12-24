---
name: create-pdf
description: Assemble selected courses, chapters, or sections into a well-ordered book-style PDF (LaTeX source plus Makefile) without significantly altering the content. Use when the learner wants a printable or offline PDF of study content.
argument-hint: @content/courses/<course_1> <instructions> [@content/courses/<course_2> <instructions> ...]
---

# Create a PDF

Read `study_framework.md` (Chapters, Skills > create-pdf). Each `@course` argument is followed by instructions saying what to include (whole course, chapter numbers, sections, exclusions). An argument may also be a topic directory (`@content/courses/agentic_engineering`), which stands for all the courses in it; give each course its own part, and group the parts of a topic together.

## 1. Scope and order

- Resolve the instructions to a list of (chapter, sections). Default: whole chapters, skipping empty ones and sections that are still headings without a body.
- Order for reading: respect course order and what each chapter builds on; when mixing courses, put prerequisite material first. Present the resulting table of contents to the learner and confirm before writing.

## 2. Convert

Produce LaTeX in `pdf/<name>/` (gitignored, because it may contain private courses) with a `Makefile` (`make` builds `<name>.pdf` with `latexmk -pdf`, `make clean`), one `.tex` per chapter, and a main file with title page, TOC, and parts per course. If the `learning-pdf` or `repo-pdf-docs` skills are available, reuse their scaffold and style.

Rules:
- Content stays as is. Allowed: new cross-references between chapters or sections, small readability improvements, and new figures that markdown could not express. Not allowed: rewriting, cutting, or reordering sections inside a chapter.
- A chapter's `# Title` becomes the LaTeX chapter, its numbered `##`/`###` headings become sections and subsections with the same numbers, and a `## References` section, if present, becomes the chapter's bibliography.
- Images referenced from `assets/` are included at their original resolution.
- Mermaid diagrams are reproduced as faithfully as possible with TikZ; when a faithful TikZ reproduction is impractical, render the diagram to an image and include it, never drop it.
- ASCII diagrams and tables go into verbatim or tabular environments, keeping alignment.
- Math `$...$` maps directly; check every formula compiles.
- Code blocks use `minted` or `listings` with the language set.

## 3. Finish

Try `make` in the output directory. If LaTeX is not installed, say so and hand the build to the learner; ask them to paste build errors back. Summarize the structure of the PDF and anything that could not be reproduced faithfully.
