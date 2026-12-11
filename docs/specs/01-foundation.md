# [backend] Foundation: config, JSON logging, request ID, CI

**Covers:** FR-14, NFR-3, NFR-6, NFR-8 · **Priority:** must · **Depends on:** none

## Goal
A clean base every later issue builds on.

## Spec
- `core/config.py`: pydantic-settings `Settings` loaded from `.env` — `GEMINI_API_KEY`, `LLM_MODEL`, `EMBED_MODEL`, `CHROMA_DIR`, `MAX_FILE_KB=200`, `MAX_FILES=2000`, `TOP_K=6`, `LLM_TIMEOUT_S=30`, `LLM_RETRIES=2`.
- `core/logging.py`: JSON log formatter. Every line has `ts`, `level`, `msg`, `request_id`.
- Middleware: reads `X-Request-ID` or generates one; returns it in the response header; makes it available to the logger.
- `GET /health` → `{"status": "ok"}`.
- `.github/workflows/ci.yml`: on push and PR, install backend deps, run `ruff check .` and `pytest`.

## Acceptance criteria
- [ ] App starts with only `.env.example` values copied to `.env`
- [ ] `/health` returns 200 with `{"status": "ok"}`
- [ ] Every response has an `X-Request-ID` header; log lines carry the same ID
- [ ] CI runs on push and passes

## Tests
- `/health` returns 200
- Request ID is generated when missing and echoed when provided

## Out of scope
Auth, rate limiting.
