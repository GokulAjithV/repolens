# [backend] Question router

**Covers:** FR-8 · **Priority:** must · **Depends on:** #5

## Goal
Send each question to the source that can answer it.

## Spec
- `services/router.py`: `route(question) -> Route` where `Route` is `endpoints` | `dependencies` | `structure` | `search`.
- Keyword rules, case-insensitive:
  - `endpoints`: mentions endpoint(s), route(s), API(s) AND a listing word (list, all, what are, which)
  - `dependencies`: dependency/dependencies, packages, libraries, requirements
  - `structure`: structure, folder(s), layout, overview, "where do I start"
  - otherwise `search`
- Rules live in one table so they're easy to read and extend.
- The chosen route is logged on every question.

## Acceptance criteria
- [ ] "List all API endpoints" → `endpoints`
- [ ] "Where is the score updated?" → `search`
- [ ] "What libraries does this use?" → `dependencies`
- [ ] "How does the /login endpoint validate tokens?" → `search` (no listing word)

## Tests
- Table-driven pytest with at least 12 questions

## Out of scope
LLM-based classification (README "with more time").
