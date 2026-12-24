# Flashcards

A spaced-repetition app for the decks in `content/flashcards/`. You install it on your iPhone from your Mac, study offline, and it syncs with the Mac over your home Wi-Fi whenever both are awake. The Mac's browser can use the same app.

All commands run from the repository root. `make help` lists them all. The design is in [`docs/design_docs/0001_offline_phone_app.md`](docs/design_docs/0001_offline_phone_app.md).

```text
content/flashcards/*.md ──ingest at each sync──▶ Mac: FastAPI + SQLite ◀──HTTPS over Wi-Fi──▶ iPhone: installed app
                                                      │                                        (works offline)
content/flashcards/change_requests.jsonl ◀── export ──┘
```

## Set up a Mac
Needs macOS with [Homebrew](https://brew.sh). It also works on a Mac that already runs Health Data: the two apps use different ports and share the certificate authority.

1. **Choose the Mac's name first.** The app's address is `https://<local hostname>.local:8444`, and the installed app is tied to it. Set the name you want to keep under **System Settings > General > Sharing > Local hostname**. If you change it later, reinstall the app on the phone after syncing.
2. **Install the tools and dependencies:**
   ```bash
   make setup
   ```
3. **Make the Mac serve the app:**
   ```bash
   make install
   ```
   This builds the app, creates the HTTPS certificates, runs the server in the background (starting at login), lets it through the macOS firewall, schedules a daily backup, and finishes with `make doctor`. It asks for your password up to twice: once for the certificate authority, and once for the firewall.
4. **Check it:** `make doctor` must end with "Everything looks good". Each failed check names the command that fixes it.

## Connect a phone
The phone must be on the same Wi-Fi as the Mac.

```bash
make phone-setup        # Prints each step, the address and a QR code
make device name=iphone # Prints a token once and copies it to the clipboard
```

In short:
1. **Trust the certificate, once per phone.** Skip this if the phone already trusts this Mac's certificate, for example for Health Data. Otherwise AirDrop the file that `make phone-setup` reveals in Finder, then install it under **Settings > Profile Downloaded** and turn on full trust under **Settings > General > About > Certificate Trust Settings**. Without AirDrop, `make phone-ca-serve` offers the file over Wi-Fi.
2. **Install the app.** Open the address in Safari, or scan the QR code, then tap **Share > Add to Home Screen > Open as Web App > Add**.
3. **Pair it.** Open **Flashcards** from the Home Screen, not from Safari, go to **Settings**, and paste the token. With the same Apple ID on both devices, the token pastes straight from the Mac's clipboard. Your decks appear on the **Study** tab after the first sync.
4. **Test it offline** with [the phone checklist](docs/phone_checklist.md).

Each device needs its own token: `make device name=ipad`. `make devices` lists them, and `make device-revoke name=ipad` blocks one, for example a lost phone.

## Studying
- **Study tab:** your courses (with the topic above a course that is grouped under one), then their chapters and sections, each with the cards due today and the new cards available today. **Study** starts a session for that scope. **More** offers practice, and so does tapping a section.
- **Session:** tap the card or **Show answer**, then rate how well you recalled it. Each rating button shows when you will see the card again. **Undo** (the arrow) takes back the last rating. The **⋯** menu requests a change, suspends the card, or shows its history. On the Mac, use <kbd>Space</kbd> to reveal, <kbd>1</kbd> to <kbd>4</kbd> to rate, <kbd>U</kbd> to undo and <kbd>Esc</kbd> to leave.
- **Ratings:** **Again** if you forgot. The card returns in a minute. **Hard** if you recalled it with real effort, **Good** if you recalled it, and **Easy** if it was effortless. Be honest, since the schedule depends on it.
- **Explain cards** ask you to explain a concept in your own words. Do it, ideally out loud, before revealing the points your answer should cover.
- **Scheduling** uses FSRS, which aims to show each card just before you would forget it. It targets 90% recall.
- **New cards per day** is 20 by default, and you can change it in **Settings**. When today's new cards are done, a session offers to add 10 more.
- **Practice** (all cards, or the ones you got wrong last time) shuffles the cards and does not change when they are due. Use it to cram before an exam, for example.
- **Browse** searches all cards by text, tag or id, and filters by course and status. A card's page shows its schedule and history, and lets you suspend or unsuspend it.
- **Sync** is automatic. The dot in the top corner shows the status. **Pending** only means changes are waiting for the Mac, which is normal away from home. Tap it to sync now, or to see any problem.

## Day to day
| Task | How |
|---|---|
| New or edited cards | Nothing to do: the next sync picks up every change in `content/flashcards/`. `make ingest` loads them right away and reports problems |
| Apply change requests | Run `/update-flashcards` in Claude Code. The requests are already in `content/flashcards/change_requests.jsonl` |
| Publish a new app version | `make deploy`. The phone offers **Update** the next time it opens on the same network |
| See what is stored | `make status`: data location, card and review counts, and deck problems |
| Check the setup | `make doctor` |
| Read the logs | `make logs` |

The server reads the decks of the branch that is checked out. If you study while a branch with draft cards is checked out, those cards appear. Switching back hides cards that are not on `main`, and they return with their history if they come back.

## Data and backups
- **Live data** is in `~/Library/Application Support/Flashcards`: the database, certificates, logs and backup worktree. It is never in the repository's working copy.
- **The phone keeps a full copy** of every card and your whole study history, so it works for as long as you like without the Mac.
- **Backups:** `make backup`, which runs daily after `make install`, commits a snapshot of the database to the `data-backups` branch on GitHub. It refuses to push if the repository is public. The snapshot holds your study history and change requests. Cards are rebuilt from the decks.
- **Restore** a snapshot:
  ```bash
  make service-uninstall
  git -C "$HOME/Library/Application Support/Flashcards/backup-worktree" log --oneline   # Find a version
  make restore file=/path/to/flashcards.db
  make service-install
  ```
  Devices re-send anything newer than the snapshot the next time they sync.

## Move to a new Mac
1. On the old Mac, sync every device, then run `make backup`.
2. On the new Mac, set the same local hostname as the old one, so the installed apps keep working. Clone the repository, then run `make setup`.
3. Restore the study history:
   ```bash
   git fetch origin data-backups
   git show origin/data-backups:flashcards.db > /tmp/flashcards.db
   make restore file=/tmp/flashcards.db
   ```
4. Run `make install`. The new Mac has a new certificate authority, so each phone must trust the new certificate (step 1 of "Connect a phone"). Its paired tokens still work, since they are in the restored database.

With a different hostname instead, connect each phone as a new device. On a phone, first sync with the old Mac. Then remove the app and install it again from the new address. Its history returns from the new Mac.

## Troubleshooting
| Symptom | Cause and fix |
|---|---|
| Sync stays on **Pending** | The phone cannot reach the Mac. Check that the Mac is awake and on the same Wi-Fi, then run `make doctor` |
| Safari warns about the certificate | The phone does not trust the certificate authority yet. Redo step 1 of "Connect a phone" |
| **The server no longer accepts this device's token** | The token was revoked, or the server's database was replaced. Run `make device name=iphone` and paste the new token |
| **Some decks on the Mac could not be read** | A deck file breaks the format. `make lint` shows where. The deck's cards stay as they were until it is fixed |
| The app shows an old version | Open it on the same Wi-Fi as the Mac, and wait for **Update** on the Study tab |
| `make install` fails at the certificates | Run `make certs` on its own, and enter your password when `mkcert` asks |

## Layout
```text
backend/    FastAPI app: deck parsing and ingest, sync service, change request export,
            backups, Alembic migrations and the CLI behind the make commands
frontend/   React PWA: screens, FSRS scheduling, local database and sync engine
scripts/    Certificates, background services, phone setup and diagnostics
docs/       Design document and the iPhone checklist
```

## Development
```bash
make dev          # The app at http://localhost:5173, with its own database in flashcard_app/.dev-data
make dev-device   # A token for the development database. Paste it in Settings
make check        # Content lint, code style, types, unit tests and browser tests
```

`make dev` reads the real decks, but writes change requests to `.dev-data/change_requests.jsonl`. After changing the API, run `make api-types`. After changing a database model, run `make migration m="describe the change"`. CI runs `make check` on every push to `main` and on pull requests.
