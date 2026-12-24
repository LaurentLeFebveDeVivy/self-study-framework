# Flashcards - Offline Phone App

## 1. Objective and scope
Study the decks in `content/flashcards/` on an iPhone, including with no network, and keep the study history in step with a Mac that may be switched off for days. The architecture, setup and tooling follow the Health Data project, which has proven them on the same Mac and iPhone. This document records the design and where it differs.

**In scope:** spaced-repetition study on the phone and in the Mac's browser, browsing cards, suspending cards, change requests for `/update-flashcards`, automatic pickup of deck edits, backups, and a repeatable setup for new Macs and phones.

**Out of scope:** editing cards in the app (decks are written by the skills), multiple users, Linux or Windows hosts, Android, and iOS background sync.

## 2. Architecture

```mermaid
flowchart LR
  subgraph IOS["iPhone: installed PWA"]
    UI["React UI"] <--> IDB["IndexedDB (Dexie)"]
    SW["Service worker"] --> UI
  end
  subgraph MAC["Mac"]
    DECKS[("content/flashcards/*.md")]
    subgraph SERVER["Uvicorn: one process, one origin"]
      STATIC["Static PWA build"]
      API["FastAPI /api/v1"]
    end
    DB[("SQLite")]
    CR[("change_requests.jsonl")]
    JOB["launchd backup job"]
    DECKS -->|"ingest at each sync"| API
    API <--> DB
    API -->|"export"| CR
    DB --> JOB
  end
  GH[("GitHub: data-backups branch")]
  IDB <-->|"HTTPS over LAN"| API
  JOB -->|"git push"| GH
```

- **Decks stay the source of truth for content.** Agents write them, and the app only reads them.
- **The phone owns its copy.** It stores every card and the full review history, so studying needs no connection.
- **The Mac is the meeting point.** Devices never talk to each other. The server stores what every device sent and gives each device what it lacks.
- **The same app runs in the Mac's browser,** as a second device with its own local store.

The stack is the one in Health Data's design doc 0002: React, TypeScript, Vite, `vite-plugin-pwa`, Dexie and Tailwind on the client; FastAPI, SQLAlchemy, Alembic and SQLite (WAL, `synchronous=FULL`) on the server; `mkcert`, launchd, per-device bearer tokens, and backups to an orphan Git branch.

## 3. Origin and installation
The app is served at `https://<LocalHostName>.local:8444`. Health Data uses port 8443 on the same Mac. Browsers treat each port as a separate origin, so the two installed apps have separate storage and cannot affect each other.

- **Permanent origin:** the installed PWA and its IndexedDB are bound to the origin. Changing the Mac's local hostname or the port means reinstalling the app on the phone. Reviews that were not synced first would be lost.
- **Certificates:** both apps use the same `mkcert` root, so a phone that already trusts it for Health Data needs no certificate step. Each app has its own leaf certificate in its own data directory.
- **Live data** is in `~/Library/Application Support/Flashcards`, outside the repository.
- **Setup** is `make setup`, `make install` and `make phone-setup`. The README describes each step.

## 4. Data model

| Table | Written by | Synced | Conflict rule |
|---|---|---|---|
| `cards` | Server ingest only | Pulled | None: one writer |
| `reviews` | Devices | Pushed and pulled | Created once, never edited. An undo sets `deleted_at`, which is final |
| `card_flags` | Devices | Pushed and pulled | The latest `updated_at` wins, and the higher change id breaks a tie |
| `change_requests` | Devices | Pushed only | Created once, never edited |
| `devices`, `sync_meta`, `deck_state` | Server | No | - |

- **Cards** are keyed by their deck id (`<course>-<NN>-<seq>`), so rewording a card keeps its history. A card removed from its deck gets `deleted_at`. It disappears from study and browsing, but its reviews are kept, and it returns with its history if it is added again.
- **Reviews** hold the card id, the rating (1 to 4: Again, Hard, Good, Easy), the time and the time spent. They have no foreign key, because a review must survive its card and may arrive before a restored deck does.
- **Scheduling state is not stored or synced.** Each device derives it from the review log (section 7). This removes the only data that two devices could otherwise edit at the same time.
- **Card flags** hold `suspended` and leave room for later per-card settings.

The client stores the same tables in IndexedDB, plus an `outbox` of pending changes, a `sync_meta` store for the token, epoch and cursor, and `preferences` for settings that belong to one device.

## 5. Sync protocol
The protocol has the same shape as Health Data's (its design doc 0003). It is simpler because no table can have real conflicts. There is no `base_seq` and no conflict log.

### 5.1 Exchange
All sync uses `POST /api/v1/sync`. A request carries the epoch, the pull cursor, and up to 500 changes. A response carries one result per change, up to 500 records newer than the cursor, the next cursor, `has_more`, and any deck errors. The client repeats the exchange until its outbox is empty and `has_more` is false.

- **Single writer:** the handler starts with `BEGIN IMMEDIATE`. Every write gets the next `server_seq` from `sync_meta`, so commit order equals sequence order and the pull cursor never skips a record.
- **Each change runs in a savepoint,** so an invalid one is `rejected` without blocking the rest of the batch.
- **Times are clamped** to the server's clock, so a device clock running ahead cannot schedule reviews or win flag edits in the future.

### 5.2 Rules per table
- **Reviews:** a new id is inserted. A repeated id is a no-op, so retries never duplicate. A deletion of a live review sets `deleted_at`. A device that never saw the undo and re-sends the review gets `superseded` with the tombstone, so the undo cannot be reverted. An undo that arrives before its review stores a tombstone directly.
- **Card flags:** the change with the later `(updated_at, change_id)` wins. A losing change gets `superseded` with the winning record, which the device stores.
- **Change requests:** inserted once, then exported (section 8).

A property-based test sends random histories from two devices in random orders, batches and repetitions, and checks that the server always ends in the same state.

### 5.3 Client
- **Local writes:** one Dexie transaction writes the record and its outbox entry. A lint rule allows writes to pushed tables only through `db/syncStore.ts`, and writes to `cards` only through the sync engine.
- **Acknowledgement:** an entry is removed only if it was not edited while the request was in flight. A newer edit stays queued.
- **Pulled records** never overwrite a record with a pending outbox entry. Unknown fields are kept, so an older build does not lose a newer server's data.
- **Single flight:** the Web Locks API allows one sync at a time across tabs.

### 5.4 Server restore
As in Health Data, the database holds an epoch, and `make restore` assigns a new one. A device that sees a new epoch re-queues all its reviews, flags and change requests, resets its cursor to 0 and pulls everything again. Reviews are idempotent, so the server recovers anything newer than the snapshot without duplicates.

### 5.5 Triggers and status
Sync runs when the app opens or returns to the foreground, when the device comes online, 2 seconds after a local write, every 60 seconds while visible, and when the user taps **Sync**. Each attempt times out after 10 seconds. Automatic retries back off exponentially up to 5 minutes, and opening the app or tapping **Sync** skips the wait.

An unreachable Mac is normal away from home, so it shows as **Pending**, not as an error. **Error** means a refused token, a rejected change, or an app that needs an update.

### 5.6 Version compatibility
A phone may run an older cached build than the server. New fields must be optional, unknown fields are kept, and unknown tables are skipped. A breaking change needs a new protocol version. The server answers an unsupported one with HTTP 426, and the app asks to be updated while keeping its outbox. A client schema version that adds a pulled table must reset the cursor.

## 6. Decks and ingest
Every sync first checks whether a deck file changed, by comparing a hash of all deck files with the one stored in `deck_state`. If something changed, it parses every deck and updates the cards, all in the sync's write transaction. A new or edited card therefore reaches the phone at its next sync, with no manual step. `make ingest` runs the same ingest on demand and prints any problems.

- **Deck files** are found at any depth, since courses can be grouped under topic directories (`agentic_engineering/coding_agents/01_model.md`), skipping the learner's `raw/` question files. A card's topic is not stored: the app derives it from the card's `deck_file`, so regrouping courses needs no schema change and keeps every card id.
- **Parsing** follows the deck format in `study_framework.md`. `tools/lint.py` checks the same format, and a backend test parses every real deck so the two cannot drift apart unnoticed.
- **A deck that fails to parse** keeps its cards unchanged. Its error is shown in the app's sync details, by `make status` and by `make doctor`. Fixing the deck heals everything at the next sync.
- **A missing deck directory** is an error and retires nothing, so a wrong path cannot empty the app.
- **Duplicate ids** keep the first card and report the second.
- **The server reads the branch that is checked out.** Studying while a feature branch with draft cards is checked out shows those cards. Cards that disappear when switching back are retired, and return with their history if they come back.

## 7. Scheduling
Scheduling uses FSRS through `ts-fsrs` (FSRS-7, desired retention 0.9, learning steps 1 and 10 minutes, relearning step 10 minutes, maximum interval 100 years). FSRS models each card's memory with a stability and a difficulty, and it needs fewer reviews than SM-2, which the old app used, for the same recall.

- **Replay:** a device computes each card's state by sorting the live reviews by time, then id, and running them through the scheduler. Every device with the same reviews gets the same state. FSRS fuzz is seeded with the card id and its review count, so it is deterministic too.
- **Cost:** replaying is linear in the number of reviews. It takes a few milliseconds now. If it ever becomes slow, per-card state can be cached and invalidated per card, without changing the protocol.
- **Changing the configuration** reschedules every card, consistently, once every device runs the new build. It is a constant in `domain/schedule.ts` on purpose, not a per-device setting, so devices cannot disagree.
- **Study day:** a day starts at 4:00 local time, so a session after midnight still counts as the evening before.
- **Queue:** due learning cards first, then reviews due today in due order, then new cards in deck order. When nothing else is left, a learning card due within 20 minutes is shown early. Otherwise the session says when the next one is due.
- **New cards per day** (default 20) is a per-device setting. The count of cards introduced today comes from the synced review log, so studying on two devices does not double the limit. **Study 10 more new cards today** raises it for one day.
- **Undo** marks the last review as deleted and shows the card again. Since the schedule is derived, nothing else needs reverting.
- **Practice** (all cards or recent mistakes in a scope) shuffles cards and records nothing, so it never distorts the schedule.

## 8. Change requests
A request made in the app is a synced record. After each sync, the server appends requests not yet exported to `content/flashcards/change_requests.jsonl` in the format `study_framework.md` defines, with `status: open`. `/update-flashcards` then works on that file exactly as before.

- **Request ids** are `cr-<YYYYMMDD>-<8 hex digits from the record id>`, which is stable for a given request.
- **Exactly once:** the database records which requests were exported. Before appending, the server also checks the file for each request id, so a crash between writing the file and recording the export cannot duplicate a line.
- **The file is in the working tree.** Requests made while a different branch is checked out are written to that branch's copy. The skill reads whichever copy is checked out.

## 9. Backups
`make backup` and the daily launchd job take a consistent `VACUUM INTO` snapshot, verify it, and commit it to the orphan `data-backups` branch of this repository through a worktree in the data directory. The job refuses to push if the GitHub repository is public. The implementation and its limits are Health Data's (its design doc 0002, section 8).

Only the review history, flags and change requests need the backup. Cards are rebuilt from the decks, and the phone holds a full copy of the history too.

## 10. Access control
Every `/api/v1` route except the health check needs a device token. `make device` creates one, the server stores only its SHA-256 hash, and `make device-revoke` blocks a device. The server listens on all interfaces, and the router must never forward port 8444 to the internet.

## 11. Testing
- **Backend (pytest):** deck parsing, including every real deck, ingest, each per-table sync rule, export without duplicates, paging, restore, backups, the static app shell, and the convergence property test.
- **Frontend (Vitest with `fake-indexeddb`):** replay determinism, the queue order, the new-card limit and study day, interval previews, and the sync engine's acknowledgement, in-flight edits, rejections, epoch reset and failure handling.
- **End to end (Playwright, emulated iPhone, real server):** studying offline then syncing to a second device, math and code rendering, undo, a card rated Again returning, a change request reaching the request file, suspending across devices, deck edits and deck errors reaching the phone, practice leaving the schedule unchanged, and search.
- **Device checklist:** an emulated browser is not an installed iOS PWA, so `docs/phone_checklist.md` covers what only a real iPhone can show.
