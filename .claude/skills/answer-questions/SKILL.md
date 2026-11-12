---
name: answer-questions
description: Answer the open questions the learner wrote while reading a chapter, then decide per question whether the chapter needs a revision and whether a flashcard should be added. Use when the learner has a question file with unanswered "- [ ]" items.
argument-hint: @content/questions/<course>/NN_<chapter>.md
---

# Answer reading questions

This is the loop that turns "I accepted the answer and moved on" into a better chapter and a card the learner gets tested on. Read `study_framework.md` (Questions, Flashcards, Quality Gate) and `learner.md`, the question file, the chapter `content/courses/<course>/NN_<chapter>.md`, and the deck `content/flashcards/<course>/NN_<chapter>.md` if it exists.

## 1. Answer every open question

For each `- [ ]` line, in order:
1. Locate what the chapter already says (section numbers). Ground the answer in the chapter first, then in authoritative sources if the chapter is silent; research online if needed and cite the source.
2. Write the answer in `learner.md` style: mechanism, concrete example, precise terms. Concise: a few sentences to a short paragraph, a small table or trace when it helps. Nested questions and follow-ups get answered inline.
3. Mark the line `[x]` and add beneath it:
   ```markdown
   - [x] <question>
     - **Answer:** ...
     - **Action:** revised 3.5 | added card <id> | revised 3.5, added card <id> | none
   ```
   If the learner already wrote a tentative answer under the question, confirm or correct it explicitly.

## 2. Decide the actions

For each question:
- **Revise the chapter** when the chapter was unclear, incomplete, or wrong on this point (a reader with the learner's profile should not have needed to ask). Apply the `/revise-chapter` procedure: edit within the section, no renumbering, update TOC and `last_revised`, keep ids of affected cards. Do not revise when the question was outside the chapter's scope; say so in the Action.
- **Add a flashcard** when the question probes something worth remembering (a mechanism, a definition, a trade-off). Append it to the deck under the matching `## N. Title` section with the next free id, `source`, `kind`, and tags from `content/tags.md`. Create the deck with frontmatter and H1 if it does not exist.

Ask the learner (AskUserQuestion) only when a question is ambiguous or when a revision would be large.

## 3. Finish

Run `make lint` and fix what it reports. Summarize: questions answered, sections revised, cards added (ids). If cards were added, tell the learner they reach the flashcard app at its next sync.
