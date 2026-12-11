# [frontend] Ingest screen, tour, chat with citation links

**Covers:** FR-12 · **Priority:** must · **Depends on:** #4, #7, #8

## Goal
A clean, simple UI a reviewer understands in 10 seconds.

## Spec
- Layout: left = repo panel (URL input, ingest stats, tour); right = chat.
- `src/api.ts`: typed functions `ingest`, `getTour`, `chat`. Base URL from env (`VITE_API_URL`), default `/api`.
- Ingest: URL input + button; loading state; error message from the API shown plainly.
- Tour: summary, main modules, entry point, key dependencies, 3 suggested-question chips (click = ask).
- Chat: message list; answer text renders `[n]` markers as links; below each answer a citation list `path:start-end` linking to GitHub (new tab); route shown as a small badge.
- Empty, loading and error states for every call.
- Chat UI adapted from Sentri's `ChatWindow`.

### User feedback (user's rule: nobody should sit wondering what's happening)
- **Every server error is shown to the user** in a snackbar/toast (or inline alert). Never silent, never only in the console.
  - API errors: show `message` from the `{"error", "message"}` body (e.g. "No public repo owner/repo on GitHub").
  - Network down, server unreachable, timeout, non-JSON response: a plain fallback message ("Can't reach the server. Try again.").
  - Covers every call: ingest, tour, chat.
- **Long ingest is always explained while it runs.**
  - Measured: crease-brain (188 chunks) takes ~31 s; the first ingest after a server start adds ~90 s for the one-time model download. Bigger repos take longer.
  - Show: a progress indicator, an elapsed-time counter, and a message saying what is happening and that it can take a minute or two.
  - Past a threshold (e.g. 20 s), update the message ("Still working: large repos take longer").
  - Button disabled while running, so a second click doesn't start a second ingest.
- **Decided (11 Dec 2026, deadline cut):** no backend progress endpoint. `POST /api/ingest` stays one blocking call; the UI shows elapsed time plus general stage text, changed on a timer ("Downloading and reading files…" → "Building the search index…" → "Still working: large repos take longer"). Real step progress (job ID + polling, or streaming) goes to the README as a next step.

### UI polish budget (11 Dec 2026)
- ~45 min moved here from the dropped live deploy. The assignment grades "creativity in UI/UX" and expects "a well designed application".
- Spend it after the full flow works: layout, empty states, citation styling, tour card. If time is left, revisit the files-used panel (spec 10).

## Acceptance criteria
- [x] Full flow works: URL → ingest → tour → question → cited answer
- [x] Citation links open the exact lines on GitHub
- [x] Errors are shown, never a blank screen
- [x] Every server or network error reaches the user as a snackbar/alert with a readable message
- [x] During ingest the user always sees what is happening and how long it has been running
- [x] Looks clean at 1280px and usable at mobile width

## Tests
- Manual checklist in the PR (no frontend unit tests in this timebox; noted in README)

## Out of scope
Auth, multiple repos side by side, dark mode toggle.
