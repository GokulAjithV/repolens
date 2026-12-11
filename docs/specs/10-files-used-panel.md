# [frontend] Files-used panel

**Covers:** FR-13 · **Priority:** stretch · **Depends on:** #9

> **CUT (11 Dec 2026, deadline):** not built for the take-home. The answer's citation list (spec 09) already shows which files were used. Mention in README as a next step.

## Goal
Show at a glance which parts of the repo an answer came from.

## Spec
- A collapsible file tree (from the repo map's `file_tree`) in the repo panel.
- When an answer arrives, files in its citations are highlighted and expanded; clicking a file opens it on GitHub.

## Acceptance criteria
- [ ] Highlight updates with each new answer
- [ ] Works for repos with up to 2,000 files without freezing (collapsed by default)

## Out of scope
Showing file contents inside the app.
