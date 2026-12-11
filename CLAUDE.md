# CLAUDE.md - rules for AI coding assistants on RepoLens

## Project
RepoLens: ingest a public GitHub repo, then answer questions about it with file + line citations.
Work items: one spec per GitHub issue, mirrored in `docs/specs/` (spec number + 1 = GitHub issue number).
Decisions: `DECISIONS.md`.

@docs/PROJECT_CONTEXT.md
@REQUIREMENTS.md

## Workflow (spec-driven)
1. Read the issue / spec first. Work on ONE issue at a time.
2. Before writing code, show a short plan: files to add or change, functions and their signatures, tests to add. Wait for my approval.
3. Implement in small steps. Keep each change focused on the issue.
4. Write or update tests with every module. Run `ruff check .` and `pytest` before saying you're done.
5. End with a summary: what changed, what's left, any assumption you made.

## Architecture
- `backend/app/api/` — FastAPI routes only. Validate input, call a service, return a response. No business logic.
- `backend/app/services/` — business logic: chunker, repo map, router, ingest, answer.
- `backend/app/clients/` — the only place that talks to external systems (GitHub, Gemini, Chroma). Each client implements a small `Protocol` from `clients/interfaces.py`.
- `backend/app/core/` — config (pydantic-settings), logging, request-ID middleware.
- `frontend/` — React + Vite + TypeScript + Tailwind. API calls live in one `src/api.ts`.

## Design principles (use when they solve a real problem, never by default)
Simple first. Add a principle or pattern only when the code in front of us needs it. In your plan, name the pattern and the problem it solves. If you can't name the problem, don't use it.

### SOLID, applied pragmatically
- **Single responsibility:** one module = one job (fetch, walk, chunk, map, route, answer). Split a function when it does two things, not before.
- **Open/closed:** new behaviour by adding code, not editing working code — only where we already expect variation (new languages in the chunker, new routes in the router).
- **Liskov:** any fake or real client must be swappable behind its interface without the caller noticing.
- **Interface segregation:** small Protocols with only the methods a caller uses (`Embedder.embed`, not one giant `AIClient`).
- **Dependency inversion:** services depend on Protocols in `clients/interfaces.py`, not on Gemini or Chroma directly. Wire real clients in one place (FastAPI `Depends`), fakes in tests.

### Patterns that fit this project
| Pattern | Where | Why it earns its place |
|---|---|---|
| Adapter | `clients/` (GitHub, Gemini, Chroma) | Hides SDK details; lets tests use fakes |
| Strategy | Chunker per language (Python AST vs line windows); handler per route | Real variation already exists; picked by a dict lookup, not `if/elif` chains that keep growing |
| Dependency injection | FastAPI `Depends`, constructor arguments | Makes services testable offline |
| Factory (a plain function) | `get_chunker(language)`, `build_clients(settings)` | One place decides which implementation to use |

### When NOT to
- No abstract base class or Protocol for something with one implementation and no need for a fake in tests.
- No class for stateless logic — use a plain function.
- No singletons, registries, metaclasses, or "manager" classes.
- No pattern added "for future flexibility". YAGNI: build for the current issue.
- If a pattern makes the code longer and harder to read for no current gain, leave it out and say so in the plan.

## Coding standards
- Python 3.11+, type hints on every function, Pydantic models for API input and output.
- Small functions with clear names. No clever one-liners.
- Config values (limits, top-k, timeouts, model names) come from settings, never hard-coded.
- Errors: raise specific exceptions in services; convert them to HTTP errors in `api/` only.
- Logging: use the JSON logger from `core/logging.py`. Never log API keys, raw prompts or full file contents.

## Testing
- pytest. Tests must run offline: no network, no API key.
- Use fakes for the LLM, embedder and vector store (inject them; do not monkeypatch globals).
- Test behaviour, not implementation details. Each spec's acceptance criteria should map to tests.

## Don'ts
- Don't add a dependency without asking me first.
- Don't change files unrelated to the current issue.
- Don't edit or delete a test just to make it pass. If a test looks wrong, tell me why.
- Don't invent library APIs. If unsure about an SDK call, say so and check the docs.
- Don't commit secrets, `.env`, or generated data (`chroma_data/`).

## Commands
- Backend: `cd backend; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload`
- Tests: `cd backend; pytest`
- Lint: `cd backend; ruff check .`
- Frontend: `cd frontend; npm run dev`
- Full app: `docker compose up --build`

## Definition of done
Acceptance criteria met · tests added and passing · ruff clean · no unrelated changes · commit message says `Closes #<issue>`.