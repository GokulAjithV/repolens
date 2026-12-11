# [backend] Onboarding tour

**Covers:** FR-11 · **Priority:** must (plain version) · **Depends on:** #5, #7

> **Scope cut (11 Dec 2026, deadline):** plain version only. One prompt, no prompt tuning, no extra fields. UI shows it as one simple card with the question chips (spec 09).

> **Changed while building (11 Dec 2026):** built on the first `GET /tour` and cached, not during ingest, so ingest needs no LLM key and stays fast. Re-ingest deletes the cached tour. The root README is stored in the repo map for this.

## Goal
Give a new developer a 1-minute picture of the repo right after ingest.

## Spec
- `services/tour.py`: `build_tour(repo_id) -> Tour` — one LLM call over the repo map (file tree, entry points, endpoints, dependencies) plus the top-level README if present.
- `Tour`: `summary` (2–3 sentences), `main_modules` (≤ 6, each path + one line), `entry_point`, `endpoint_count`, `key_dependencies` (≤ 8), `suggested_questions` (3).
- Generated once at ingest and cached as JSON; `GET /api/repos/{repo_id}/tour` returns it.
- If the LLM call fails, return a tour built from the repo map only (no summary) instead of an error.

## Acceptance criteria
- [ ] Tour available right after ingest
- [ ] LLM failure → fallback tour, not a 500
- [ ] Suggested questions are clickable in the UI (#9)

## Tests
- Fake LLM returning valid JSON → parsed Tour
- Fake LLM raising → fallback Tour

## Out of scope
Diagrams of the codebase.
