---
name: update-flashcards
description: Apply the open change requests that were made from the flashcard app (content/flashcards/change_requests.jsonl) to the referenced cards, keeping ids. Use when the learner says "apply my flashcard change requests" or runs /update-flashcards.
---

# Apply flashcard change requests

Read `study_framework.md` (Flashcards). Then read `content/flashcards/change_requests.jsonl`. Each line is a JSON object with `request_id`, `card_id`, `source_file`, `request`, `created_at`, `status`, `applied_at`, `note`.

## 1. Process every `open` request

For each one, in file order:
1. Open `source_file` and locate the card with `id: <card_id>`. If not found, search all decks for the id. If still not found, mark the request `rejected` with a `note` and continue.
2. Read the card's chapter section (`source:`) so the change stays grounded in the chapter. If the request asks for something the chapter does not say, verify it against an authoritative source first; if it is wrong, reject it with a note explaining why.
3. If the request is ambiguous, ask the learner with AskUserQuestion before changing anything.
4. Apply the change in place: question, answer, kind, tags, or source may change; `id` never does. Keep the deck format exact.
5. Rewrite that line with `status: applied`, `applied_at` set to now (UTC ISO 8601), and a short `note` describing what changed.

Rewrite the file preserving every line, including already applied or rejected ones, in the original order.

## 2. Finish

Run `make lint` and fix what it reports. Summarize applied and rejected requests by id, and tell the learner the updated cards reach the flashcard app at its next sync, keeping their study history because the app keys cards by id.
