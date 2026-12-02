# Study Framework

## Introduction and Purpose
The goal of this repository is to provide an efficient study framework. Today's agentic tools make it incredibly easy to create study content (summaries, entire courses, flashcards, etc.). The challenges lie in:
- Creating content that is meaningful, accurate, complete, well-scoped (w.r.t. the user's study goals), and personalized to how I learn best (e.g., I am a visual learner).
- Absorbing the content as a human. With how easy it is to get an answer to challenging questions, I tend to accept these answers (if they solve the problem) and move on. Sometimes little time is spent on properly understanding the code, concepts, and specifics.

That is to say, the aim is to provide a study framework that allows me to absorb and properly understand reviewed, high-quality, personalized, AI-generated content as fast as possible.

The framework has four content types that form a loop: **chapters** teach, **questions** capture what I did not understand while reading and feed back into chapter revisions, **flashcards** move the content into long-term memory, and **hands-on exercises** turn theory into practice.

## Repository Layout
```
study_framework.md                 this document (the spec every skill follows)
learner.md                         who the learner is and how to teach them
CLAUDE.md                          entry point for agents: points at the two files above
content/
  tags.md                          controlled tag vocabulary
  courses/<course>/NN_<chapter>.md chapters (+ plan.md, the course planning artifact)
  flashcards/<course>/NN_<chapter>.md
  flashcards/<course>/raw/NN_<chapter>.md hand-written question-answer pairs, converted by /create-flashcards-from-own-questions
  flashcards/change_requests.jsonl change requests made from the flashcard app
  questions/<course>/NN_<chapter>.md
hands_on_coding/<course>/NN_<chapter>/
flashcard_app/                     offline spaced-repetition app for the phone, synced with the Mac (see its README)
tools/lint.py                      structural checks over content/ (make lint)
.claude/skills/<skill>/SKILL.md    the skills described below
```
`<course>` is a `snake_case` directory name. `NN` is a two-digit chapter number. All four content directories mirror the same `<course>/NN_<chapter>` structure.

## Content Types

### Courses
A course is a collection of chapters grouped under a single high-level term. The name of the course should accurately represent what chapters it can contain. For example, a course called Machine Learning can contain chapters such as Isolation Forests and GBMs, but not HTTP fundamentals. Different courses can have overlapping areas though. Courses are persisted as subdirectories of `content/courses`. Example: `content/courses/machine_learning`.

The only non-chapter file allowed in a course directory is `plan.md`, the planning artifact produced by `/plan-course`.

### Chapters
A chapter is a single markdown file capturing one (still high-level) concept of a course. Chapters are numbered `NN_<chapter_name>.md` and ordered so that a chapter only builds on lower-numbered chapters. The content must be extremely high quality and grounded where possible.

**Structure** (in this order):
1. YAML frontmatter:
   ```yaml
   ---
   course: machine_learning
   chapter: 3
   title: Isolation Forests
   tags: [anomaly-detection, tree-models]      # from content/tags.md
   prerequisites: [1, 2]                        # chapter numbers; other courses as course/NN
   status: planned | drafted | reviewed         # reviewed = passed the review gate
   last_revised: 2026-10-15
   ---
   ```
2. `# <title>` as the only H1.
3. `## Learning Objectives`: 4 to 8 bullets, each starting with a verb ("Explain why...", "Trace how..."). Objectives are the contract for the chapter and the seed for explain-type flashcards.
4. `## Table of Contents`: links to all numbered sections and subsections.
5. Numbered body sections: `## 3. Title`, `### 3.5 Title`, `#### Title` (sub-sub-sections are unnumbered). Numbers are stable addresses used by skills, flashcards, and questions. Optional section tags go directly under a heading as `<!-- tags: a, b -->`.
6. `## Key Takeaways`: the 5 to 10 sentences to carry away.
7. `## References`: the sources that grounded the chapter, as links. Only sources that were actually consulted.

A `status: planned` chapter contains only frontmatter and the H1.

**Writing rules:**
- Important terms, definitions, or sentences are highlighted in bold. New terms are defined precisely when first used.
- Diagrams: mermaid for flows, sequences, state machines, and architectures. Monospace tables or ASCII for byte layouts, matrices, tensor shapes, and step-by-step state traces, which mermaid cannot draw.
- Math: inline `$...$`, display `$$...$$` (LaTeX).
- Code blocks are fenced with a language. Every block presented as runnable has actually been run or compiled by the author; illustrative fragments are labelled as such in the surrounding prose.
- Size: target 60 to 120 minutes of reading, roughly 800 to 2,500 lines. Chapters beyond 3,000 lines are split (lint warns).
- Everything in `learner.md` applies.

### Questions
While reading a chapter, I write down what I did not understand or what the chapter left open. Questions live in `content/questions/<course>/NN_<chapter>.md`, grouped under the chapter's section headings:
```markdown
## 3. Protobuf Serialization and Wire Format
- [ ] Is each HTTP/2 stream a separate TCP connection?
- [x] Why are field numbers 1 to 15 special?
  - **Answer:** ... (concise, grounded in the chapter or in a cited source)
  - **Action:** revised 3.5 | added card <id> | none
```
`[ ]` is open, `[x]` is answered. The `/answer-questions` skill answers open questions, and for each one decides whether the chapter needs a revision (the chapter was unclear or incomplete) and whether a flashcard should be added (the question probes something worth remembering). This loop is what turns "I accepted the answer and moved on" into a fixed chapter and a card I will be tested on.

### Flashcards
- Flashcards are generated by an AI agent, typically through invoking a skill that targets a specific course, chapter, or section.
- Flashcards probe my understanding of the content in the chapters. They are designed in a way that helps me transfer the knowledge into long-term memory.
- Flashcards do NOT invent any questions that fall beyond what is covered in the chapters. They must always be grounded in a section/subsection of a chapter and state where they are from.
- Two kinds:
  - `recall`: a little piece of exact knowledge (e.g., how is Cohen's kappa defined?). The question requests a clear answer.
  - `explain`: a higher-level, somewhat open-ended question where I explain the concept myself. The answer is the list of points my explanation should have touched on, each with a short explanation. Explain cards typically derive from the chapter's learning objectives.
- Flashcards support LaTeX math (`$...$`, `$$...$$`) and fenced code. No mermaid in cards.
- One deck file per chapter at `content/flashcards/<course>/NN_<chapter>.md`, mirroring the course directory. Format:
  ```markdown
  ---
  course: machine_learning
  chapter: 3
  ---
  # Isolation Forests

  ## 2. Building the Forest

  ### Q: How is the anomaly score $s(x, n)$ defined?
  id: machine_learning-03-0007
  source: 2.3
  kind: recall
  tags: anomaly-detection

  $s(x, n) = 2^{-E[h(x)]/c(n)}$ where ...
  ```
  - `## <N>. <Title>` headings are copied verbatim from the chapter's sections.
  - `### Q: <question>`; a standalone `A:` line separates question body from answer when the question needs a code block.
  - `id` is globally unique and never reused: `<course>-<NN>-<seq>`, four-digit sequence per chapter, assigned by taking the highest existing sequence in the deck plus one. The flashcard app keys cards by `id`, so rewording a question keeps its study history.
  - `source` is the section or subsection number the card is grounded in (lint verifies it exists in the chapter).
  - `kind` is `recall` or `explain`. `tags` are from `content/tags.md`.
- The flashcard app can request a change to any card. The request is typed in natural language, possibly offline on the phone, and the Mac appends it to `content/flashcards/change_requests.jsonl` when the device syncs, one JSON object per line:
  ```json
  {"request_id": "cr-20261015-3f9a2c41", "card_id": "machine_learning-03-0007", "source_file": "content/flashcards/machine_learning/03_isolation_forests.md", "request": "The answer should mention c(n) is the average path length of an unsuccessful BST search.", "created_at": "2026-10-15T09:12:00Z", "status": "open", "applied_at": null, "note": null}
  ```
  `request_id` is `cr-<date>-<8 hex digits>`, unique per request. `status` is `open`, `applied`, or `rejected`. The `/update-flashcards` skill processes open requests.
- The app picks up new and changed decks at its next sync, with no command needed. `make ingest` loads them right away and reports deck problems.
- **Raw decks.** Cards I write myself while reading live in `content/flashcards/<course>/raw/NN_<chapter>.md`, one file per chapter, mirroring the deck name. The file is deliberately unformatted: question-answer pairs separated by blank lines, `Q:`/`A:` prefixes optional, with optional bracket hints in the question (`[recall]`, `[explain]`, `[source: 3.2]`, `[tags: a, b]`, `[expand: what to add]`) and HTML comments as notes to the agent. Neither lint nor the app reads this directory. `/create-flashcards-from-own-questions` converts the pairs into the deck above, reformatting and correcting real mistakes only, and marks each converted entry with `<!-- id: ... -->` so re-runs convert only new entries.

### Hands-on Coding Exercises
- Hands-on coding exercises are practical exercises on the theory presented in the chapters. They are NOT single-line placements but proper end-to-end implementations. Code skeletons are welcome where creating the interface/API is not itself an important learning experience; otherwise, the learner makes the API decisions.
- Each exercise lives in `hands_on_coding/<course>/NN_<chapter>/` and contains:
  - `README.md`: introduction, prerequisites, setup instructions, how to run tests.
  - `exercise.md`: the exercise and its sub-exercises, each referencing the chapter sections it practices.
  - `Makefile` with `setup` (installs all dependencies into the directory from scratch, unless setup is itself part of the exercise), `test`, `run`, and `clean`.
  - `tests/`: the tests I run to verify my implementation. Tests are the definition of done.
  - `solution/`: a reference implementation. I am trusted not to open it before finishing.
  - Data, if required, as a populated SQLite `.db` file. If direct population is not possible, a CSV plus an ingest script. Data is curated, clean, and has a proper data model.
- The environment is self-contained: no system-wide installs (venv, go module, or cmake build directory inside the exercise directory). Languages follow the team's stack (Python, Go, C++, Java), chosen to match the chapter.

### Tags
`content/tags.md` is the controlled vocabulary: one tag per line with a one-line meaning. Chapter frontmatter, section comments, and flashcards use only tags from this file. New tags are added to the file first.

## Quality Gate
"High quality" is enforced, not assumed:
- `make lint` runs `tools/lint.py`, which checks: frontmatter present and valid; exactly one H1; required sections present; numbered sections contiguous; TOC matches the headings; tags in the vocabulary; chapter length; flashcard IDs unique and well-formed; every card `source` resolves to a section in its chapter; `kind` valid; question files and decks have a matching chapter; change request lines are valid JSON.
- `/create-course` ends every chapter with an independent review pass by a separate agent, working from a checklist: technical accuracy, every section grounded, no black boxes, `learner.md` adherence, runnable code actually run. A chapter is `status: reviewed` only after it passed.
- Revising a section (`/revise-chapter`) lists the flashcards whose `source` points into the revised sections and offers to regenerate them.

## Skills
The skills live in `.claude/skills/` and make content creation and revision efficient. Every skill reads `study_framework.md` and `learner.md` before acting, and runs `make lint` before finishing. `CLAUDE.md` ensures ad-hoc sessions follow the same rules.

### `/plan-course`: Course Planning
- Defines and scopes an entirely new course.
- The agent understands that the learner may have gaps in knowledge and assists in finding relevant topics/chapters. For example, if the chapter is on embedding models, the learner may not know about parameter-efficient fine-tuning. It is the agent's duty to propose it.
- The agent queries the user until it has a clear picture. Queries must include: the learner's goal/aspiration for this course; topics to include at the very least; whether chapters should be an easy, intuitive, high-level read or a detailed, highly technical one; how strong the mathematical rigor should be (critical for ML or statistical topics).
- The agent always considers `learner.md`. If information about the learner is unclear, the agent asks, and if the answer matters for future content, proposes adding a block to `learner.md`.
- Before in-depth planning, the agent surfaces the proposed chapters, each with a short explanation of why it earns its keep, plus chapters considered but excluded. The learner decides.
- Once the chapters are agreed, the agent writes `content/courses/<course>/plan.md`: a summary of the learner's answers, then chapters, sections, and possibly subsections, each with a short description and why it earns its keep, nice-to-haves included. Every section is marked `[ ]`; the learner marks `[X]` to keep it.
- Finally the agent creates the `status: planned` chapter files.

### `/create-course @content/courses/<course>/plan.md [NN ...]`: Course Creation
- Writes the chapters marked in the plan (optionally only the given chapter numbers). The agent carefully plans each chapter and section, performs online research for up-to-date, grounded content, and tailors it to `learner.md`.
- Chapters are divided among sub-agents where applicable. High quality is above all else, even if creation takes longer or uses more tokens.
- Each chapter goes through the review pass described in Quality Gate before it is marked `reviewed`.
- Uncertainties are resolved by asking the user.

### `/add-chapter @content/courses/<course> <topic or description>`: Chapter Addition
- Scopes and writes a single new chapter appended to an existing course, without re-planning the course.
- The new chapter number is always the next free number in the course; existing chapters are never renumbered.
- The agent interviews the learner only on what their request left open (scope and boundaries, prerequisites, depth and rigor, must-include material, tags), drafts a section/subsection outline, and gets the learner's approval on that outline before writing a word of body text.
- Once approved, the chapter is researched, written, and put through the same independent review pass as `/create-course`, ending `status: reviewed`.
- If the course has a `plan.md`, the approved outline is appended to it as a new, already-`[X]`-marked chapter block.

### `/revise-chapter @<chapter>.md <section> <instruction>[, <section> <instruction> ...]`: Section Revision
- Revises one or more sections of a chapter, e.g. `/revise-chapter @.../03_isolation_forests.md 2.3 add a worked numerical example, 4.1 clarify the contamination parameter`.
- Unclear or ambiguous instructions are clarified with the learner first.
- Updates TOC and `last_revised`, then lists affected flashcards and offers to regenerate them.

### `/answer-questions @content/questions/<course>/NN_<chapter>.md`: Questions Loop
- Answers every open question in the file, grounded in the chapter or a cited source, and marks it `[x]` with an `Answer` and an `Action`.
- For each question decides whether the chapter needs revision (applies the same procedure as `/revise-chapter`) and whether a flashcard should be added (appends it to the deck with the next free id).
- Summarizes the actions taken at the end.

### `/create-flashcards <target>`: Flashcard Generation
- Course: `/create-flashcards @content/courses/<course>`
- Chapter: `/create-flashcards @content/courses/<course>/NN_<chapter>.md`
- Sections: `/create-flashcards @content/courses/<course>/NN_<chapter>.md 3.2, 4`
- Creates or extends the deck. Existing cards are kept; new cards get the next free ids. Recall cards cover exact knowledge; explain cards cover the learning objectives. Finishes by telling the user the cards reach the app at its next sync.

### `/create-flashcards-from-own-questions @content/flashcards/<course>/raw/NN_<chapter>.md`: Flashcards from Hand-Written Pairs
- Converts the question-answer pairs I wrote in the raw file into cards in the deck `content/flashcards/<course>/NN_<chapter>.md`, appending with the next free ids and keeping existing cards untouched.
- The agent is a formatter and proofreader, not an author: it applies markdown, math, and code formatting, fixes spelling, grammar, and terminology, and corrects actual mistakes verified against the chapter (each correction is reported with the justifying section). It does not rewrite, shorten, extend, split, merge, or reorder entries, and adds context only where an entry carries an explicit `[expand: ...]` hint.
- `source`, `kind`, and `tags` come from the entry's hints when given, otherwise from the chapter (most specific grounding section; explain for explain/compare/trace questions with list answers, recall otherwise; tags from the chapter and section tags). An entry no section covers is asked about, not guessed.
- Converted entries are marked with `<!-- id: ... -->` in the raw file; entries already marked, or without an answer, are skipped and reported.
- Finishes with `make lint` and by telling the user the cards reach the app at its next sync.

### `/update-flashcards`: Flashcard Updates
- Applies all `open` entries in `content/flashcards/change_requests.jsonl` to the referenced cards (keeping their ids), sets their status to `applied` (or `rejected` with a `note` when the request is wrong). Ambiguous requests are clarified with the user.
- Finishes by telling the user the updated cards reach the app at its next sync.

### `/create-exercise @content/courses/<course>/NN_<chapter>.md [sections]`: Hands-on Exercise
- Creates the exercise directory described under Hands-on Coding Exercises, choosing the language that fits the chapter. The agent runs `make setup` and `make test` against `solution/` to verify the exercise works before handing it over.

### `/create-pdf @content/courses/<course_1> <instructions> [@content/courses/<course_2> <instructions> ...]`: PDF Generation
- Creates a PDF out of selected courses, chapters, or sections; the instructions detail what to include.
- The agent ensures the ordering of chapters and sections in the final PDF is well-structured.
- Content is not significantly altered. Allowed: new cross-references between chapters or sections, small readability improvements, new visualizations that were not possible in markdown. Mermaid diagrams are reproduced as faithfully as possible.
