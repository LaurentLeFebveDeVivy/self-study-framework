---
name: update-flashcards
description: Apply the open change requests that were made from the flashcard app (content/flashcards/change_requests.jsonl) to the referenced cards, keeping ids and keeping every answer grounded in the chapter. Use when the learner says "apply my flashcard change requests" or runs /update-flashcards.
---

# Apply flashcard change requests

Read `study_framework.md` (Flashcards). Then read `content/flashcards/change_requests.jsonl`. Each line is a JSON object with `request_id`, `card_id`, `source_file`, `request`, `created_at`, `status`, `applied_at`, `note`.

Cards follow the same grounding rule as `/create-flashcards`: every statement in an answer must be traceable to the learner's chapter. A change request does not override it.

## 1. Process every `open` request

For each one, in file order:
1. Open `source_file` and locate the card with `id: <card_id>`. If not found, search all decks for the id. If still not found, mark the request `rejected` with a `note` and continue.
2. Read the chapter `content/courses/<course>/NN_<chapter>.md` around the card's `source:` section, and wherever else the request points.
3. If the request is ambiguous, ask the learner with AskUserQuestion before changing anything.
4. If the request asks the answer to say something the chapter does not say, reject it with a note naming what is missing from the chapter: the learner adds it to the chapter first and then regenerates the card with `/create-flashcards`. If the request points out that the card misstates the chapter, fix the card to match the chapter.
5. Apply the change in place: question, answer, kind, tags, or source may change; `id` never does. Keep the deck format exact.
6. If the request asks to delete the card, remove it from the deck and append its id to `content/flashcards/<course>/retired_ids.txt`, so it is never reused. Leave the id marker in the raw file, so `/create-flashcards` does not recreate the card.
7. Rewrite that line with `status: applied`, `applied_at` set to now (UTC ISO 8601), and a short `note` describing what changed.

Rewrite the file preserving every line, including already applied or rejected ones, in the original order.

## 2. Finish

Run `make lint` and fix what it reports. Summarize applied and rejected requests by id, and tell the learner the updated cards reach the flashcard app at its next sync, keeping their study history because the app keys cards by id.
