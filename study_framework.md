# Study Framework

## Introduction and Purpose
The goal of this repository is an efficient study framework. Agents make it easy to generate study content, but generated chapters turned out not to be good enough, and reading them made it too easy to accept an explanation and move on without properly understanding it.

So the work is split by what each side does best:
- **I write**: the chapters and the questions I want to be tested on. Writing a chapter is how I understand the material; choosing the questions is how I decide what is worth remembering.
- **Agents assist**: they answer my questions from my own chapters to build flashcards, review my chapters for errors and gaps, and propose what a course is still missing. They never write chapter text, and they never answer from outside knowledge.

The loop:
1. I write a chapter and, while writing or rereading it, raw questions for it.
2. `/create-flashcards` turns the raw questions into flashcards, answered strictly from the chapter, and lists the questions the chapter cannot answer.
3. `/review-chapter` points out what in the chapter is inconsistent, wrong, or missing. I fix it by hand.
4. `/propose-chapters` suggests what the course should cover next.
5. I study the cards in the flashcard app on my phone, and request changes to cards from there (`/update-flashcards` applies them).

## Repository Layout
```
study_framework.md                      this document (the spec every skill follows)
learner.md                              who the learner is and how they learn best
CLAUDE.md                               entry point for agents: points at the two files above
content/
  tags.md                               controlled tag vocabulary for flashcards
  courses/<course>/NN_<chapter>.md      chapters, written by me
  flashcards/<course>/raw/NN_<chapter>.md raw questions, written by me
  flashcards/<course>/NN_<chapter>.md   decks, made by /create-flashcards
  flashcards/<course>/retired_ids.txt   card ids that must never be used again
  flashcards/change_requests.jsonl      change requests made from the flashcard app
  hands_on_exercises/<course>/          my own exercise notes (free-form, not used by skills)
archive/courses/<course>/               old agent-written chapters, for reference only (not linted, not used as content)
assets/<course>/<chapter>/              images used by chapters
flashcard_app/                          offline spaced-repetition app for the phone, synced with the Mac (see its README)
tools/lint.py                           structural checks over content/ (make lint), tested by tools/test_lint.py
.claude/skills/<skill>/SKILL.md         the skills described below
```
`<course>` is the course's path below `content/courses/`: a `snake_case` directory name such as `machine_learning`, or, for a course grouped under a topic, a path such as `agentic_engineering/coding_agents` (see Courses). `NN` is a two-digit chapter number. Chapters, raw question files, decks, and asset directories share the same `<course>/NN_<chapter>` path.

## Content Types

### Courses
A course is a collection of chapters grouped under a single high-level term. The name of the course should accurately represent what chapters it can contain. For example, a course called Machine Learning can contain chapters such as Isolation Forests and GBMs, but not HTTP fundamentals. Different courses can have overlapping areas though. Courses are subdirectories of `content/courses`, for example `content/courses/machine_learning`.

**Topics.** Related courses can be grouped under a topic: a directory that holds only courses (or further topics), never chapters. For example, `content/courses/agentic_engineering/` is a topic, and `content/courses/agentic_engineering/coding_agents/` a course in it. A directory is a course if it holds files and a topic if it holds only directories; one holding both is a lint error.
- The flashcard and asset directories mirror the course path: `content/flashcards/agentic_engineering/coding_agents/` and `assets/agentic_engineering/coding_agents/<chapter>/`.
- The **course name** is the last segment of the course path (`coding_agents`). It is what deck frontmatter (`course:`) and card ids use, never the topic, so a course can be moved into, out of, or between topics without changing a single card id. Course names must therefore be unique across all topics.
- Moving a course means moving its chapters, flashcard directory, and asset directory together, and fixing the relative image links in its chapters. Lint reports anything left behind.

A course directory holds chapters. Any other `.md` file in it, such as a `0X_<topic>.md` placeholder for a chapter not yet numbered, is ignored by the skills except as a hint of what I intend to write (lint warns about it).

### Chapters
A chapter is a single markdown file capturing one (still high-level) concept of a course, named `NN_<chapter_name>.md`. I write it by hand, in whatever style serves the material. The only required structure is what the skills and flashcards rely on:

- Exactly one `# <Title>` heading, the chapter's title.
- Numbered sections `## N. Title`, starting at 1 and contiguous, and numbered subsections `### N.M Title`, contiguous within their section. Deeper headings (`#### ...`) are free-form. Unnumbered `##` headings, such as `## References`, may follow the numbered ones.
- Section numbers are **stable addresses**: every flashcard points at one through its `source`. Renumbering a section that has cards silently points their `source` at the wrong text (lint only catches numbers that no longer exist), so add new sections at the end of a section, and regenerate the affected cards when renumbering is unavoidable.
- Local links and images resolve. Images live in `assets/<course>/<chapter>/`, linked relatively (for example `../../../assets/machine_learning/03_isolation_forests/tree.png`, with one more `../` per topic level); lint rejects links into `assets/` outside the chapter's own directory.
- Math: inline `$...$`, display `$$...$$` (LaTeX). Code blocks are fenced.

### Raw Questions
While writing or reading a chapter, I write the questions I want to be tested on into `content/flashcards/<course>/raw/NN_<chapter>.md`, the same name as the chapter:
```markdown
## 2. Kafka and Google Cloud Pub/Sub

- Q: What is a committed offset in Kafka?
- Q: Describe the high-level Kafka architecture.
- Q: What is a broker in Kafka? <!-- id: infrastructure-01-0003 -->
```
- A question is a top-level line starting with `- Q:`. Indented lines below it continue it (a formula or code that belongs to the question).
- `## N. Title` headings group questions by section. They are optional and only hint where the answer is.
- Indented `- A: ...` items are my own notes. Agents never use them as answers; they only report where my note and the chapter disagree.
- An HTML comment on or under a question is a note to the agent (for example "make this an explain card").
- `/create-flashcards` appends `<!-- id: ... -->` to every question it turned into a card. Unmarked questions are the ones still to convert, including those the chapter could not answer yet.

The flashcard app does not read this directory.

### Flashcards
- Flashcards are made by `/create-flashcards` from my raw questions. Each answer comes **only from the chapter**: an answer may paraphrase, condense, and combine what the chapter says, but never adds anything the chapter does not contain. A question the chapter does not fully answer gets no card; it is reported instead, so I can extend the chapter or reword the question.
- Two kinds:
  - `recall`: a little piece of exact knowledge (e.g., how is Cohen's kappa defined?). The question requests a clear answer.
  - `explain`: a higher-level, somewhat open-ended question where I explain the concept myself. The answer is the list of points my explanation should have touched on, each with a short explanation.
- Flashcards support LaTeX math (`$...$`, `$$...$$`) and fenced code. No mermaid, no images in cards.
- One deck file per chapter at `content/flashcards/<course>/NN_<chapter>.md`. Format:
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
  - `# <Title>` is the chapter's title. `## <N>. <Title>` headings are copied verbatim from the chapter's sections.
  - `### Q: <question>`; a standalone `A:` line separates question body from answer when the question needs a code block or formula.
  - `course` in the frontmatter is the course name, the last segment of the course path.
  - `id` is globally unique and never reused: `<course name>-<NN>-<seq>`, four-digit sequence per chapter, assigned by taking the highest existing sequence in the deck and in `retired_ids.txt` plus one. The flashcard app keys cards by `id`, so a regenerated or reworded card keeps its study history.
  - `source` is the section or subsection number the card is grounded in (lint verifies it exists in the chapter).
  - `kind` is `recall` or `explain`. `tags` are optional, from `content/tags.md`.
- **Retired ids.** When a card leaves a deck, its id goes into `content/flashcards/<course>/retired_ids.txt`. The app keeps the study history of removed cards and revives it when the same id comes back, so reusing an id would give a new question someone else's history. Lint rejects decks that use a retired id.
- The flashcard app can request a change to any card. The request is typed in natural language, possibly offline on the phone, and the Mac appends it to `content/flashcards/change_requests.jsonl` when the device syncs, one JSON object per line:
  ```json
  {"request_id": "cr-20261015-3f9a2c41", "card_id": "machine_learning-03-0007", "source_file": "content/flashcards/machine_learning/03_isolation_forests.md", "request": "The answer should mention c(n) is the average path length of an unsuccessful BST search.", "created_at": "2026-10-15T09:12:00Z", "status": "open", "applied_at": null, "note": null}
  ```
  `request_id` is `cr-<date>-<8 hex digits>`, unique per request. `status` is `open`, `applied`, or `rejected`. `/update-flashcards` processes open requests, under the same grounding rule.
- The app picks up new and changed decks at its next sync, with no command needed. `make ingest` loads them right away and reports deck problems.

### Tags
`content/tags.md` is the controlled vocabulary for flashcard tags: one tag per line with a one-line meaning. New tags are added to the file first.

## Quality Gate
- `make lint` runs `tools/lint.py`, which checks: courses and topics are well-formed and course names unique; one H1 and contiguous, well-formed numbered sections per chapter; local links and images resolve, and images live in the chapter's asset directory; deck frontmatter and headings match the chapter; card ids well-formed, unique, and not retired; every card `source` resolves to a section of its chapter; `kind` valid; tags in the vocabulary; raw files belong to a chapter and their id markers point at real cards; change request lines are valid JSON.
- `/create-flashcards` has every drafted card checked by an independent sub-agent against the chapter text before writing it.
- `/review-chapter` is the content check for chapters: it reports what is inconsistent, wrong, or missing, with evidence, and I decide what to fix.

## Skills
The skills live in `.claude/skills/`. Every skill reads `study_framework.md` and `learner.md` before acting, and runs `make lint` before finishing when it changed `content/`. No skill writes chapter text. `CLAUDE.md` ensures ad-hoc sessions follow the same rules.

### `/create-flashcards @content/flashcards/<course>/raw/NN_<chapter>.md [ids]`: Flashcards from Raw Questions
- Answers every unmarked `- Q:` question from the chapter of the same name and writes the cards into its deck, appending with the next free ids and leaving existing cards untouched. Given card ids, it instead regenerates those cards from the current chapter, keeping their ids.
- Grounding is strict: every statement in an answer is traceable to the chapter; the agent's own knowledge and my `- A:` notes are never sources. Every drafted card is verified by an independent sub-agent against the chapter before it is written.
- Questions the chapter does not fully answer get no card and are listed at the end, each classified (partially answered, not covered, only in a figure, unclear, chapter conflict) with what is missing. They stay unmarked, so a later run converts them once the chapter covers them.
- Marks converted questions with `<!-- id: ... -->`, runs `make lint`, and tells me the cards reach the app at its next sync.

### `/review-chapter @content/courses/<course>/NN_<chapter>.md [sections]`: Chapter Review
- Reports only three kinds of findings: **inconsistent** (the chapter contradicts itself, examples that do not match their formulas), **wrong** (factually incorrect, verified against a cited authoritative source or by running the code), and **missing** (information the chapter's own scope requires, without which I would understand something wrongly or get stuck).
- Not a nit-picker: no style, wording, structure, or "could also mention" remarks, and nothing it is unsure about. No findings is a valid result.
- Each finding has its section, a quote, the problem, the evidence, and a one-sentence fix. Also lists the flashcards grounded in affected sections, so they can be regenerated after the fix.
- Never edits the chapter.

### `/propose-chapters @content/courses/<course> [focus]`: Chapter Proposals
- Maps what the course covers (chapter bodies, not just headings; placeholders and unwritten sections count as planned), then proposes three to eight new chapters that conceptually belong to the course: first foundations existing chapters assume, then missing core topics (checked against current sources), then extensions toward my goals.
- Each proposal has its next free chapter number, why it belongs, how it connects to existing chapters, a section outline, and sources to write from. Also lists topics considered but rejected, and why.
- Writes nothing unless asked; on request, creates the chosen chapter files with only the title and numbered section headings.

### `/update-flashcards`: Flashcard Updates
- Applies all `open` entries in `content/flashcards/change_requests.jsonl` to the referenced cards (keeping their ids), sets their status to `applied`, or `rejected` with a `note` when the request is wrong or asks for something the chapter does not say. Ambiguous requests are clarified with me. Deleted cards' ids go into `retired_ids.txt`.
- Finishes by telling me the updated cards reach the app at its next sync.

### `/create-pdf @content/courses/<course_1> <instructions> [@content/courses/<course_2> <instructions> ...]`: PDF Generation
- Creates a PDF out of selected courses, chapters, or sections; the instructions detail what to include.
- The agent ensures the ordering of chapters and sections in the final PDF is well-structured.
- Content is not significantly altered. Allowed: new cross-references between chapters or sections, small readability improvements, new visualizations that were not possible in markdown.
