# iPhone Checklist

The browser tests emulate an iPhone, but cannot test an installed app on a real device. Run this after installing on a new phone, and after any release that changes offline behavior or the study screen.

## Installation
- [ ] Safari opens the app URL with no certificate warning.
- [ ] **Add to Home Screen** creates a Flashcards icon, which opens with no Safari toolbar.
- [ ] Pasting the token in Settings pairs the app, and the decks appear on the Study tab.

## Offline
- [ ] With the Mac off and the phone in airplane mode, the installed app opens and shows the decks.
- [ ] A study session works offline: questions, answers, math and code all render.
- [ ] Force-quitting during a session and reopening keeps every rating made so far.
- [ ] Data is still there after restarting the iPhone, and after several days without opening the app.

## Studying
- [ ] **Show answer** and the four rating buttons are easy to reach with one thumb, and clear of the home indicator.
- [ ] Tapping the question also reveals the answer.
- [ ] A long answer scrolls, while the rating buttons stay in place.
- [ ] Wide code blocks, tables and display math scroll sideways instead of widening the page.
- [ ] **Undo** brings back the previous card.
- [ ] Typing a change request does not zoom the page, and the keyboard does not hide the **Send request** button.

## Sync
- [ ] Ratings made offline reach the Mac after reconnecting to Wi-Fi and opening the app, and `make status` counts them.
- [ ] Ratings made in the Mac's browser change what is due on the phone after it syncs.
- [ ] A change request appears in `content/flashcards/change_requests.jsonl` after the phone syncs.
- [ ] A card added with `/create-flashcards` appears on the phone after the next sync, with no `make` command.
- [ ] `make doctor` passes, and the server works again after restarting the Mac and logging in.

## Updates
- [ ] After `make deploy`, the app offers **Update** on the Study tab, never during a session.
- [ ] Study history survives the update.
