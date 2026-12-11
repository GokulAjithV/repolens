# [devops] Docker Compose and fresh-clone check

**Covers:** NFR-9 · **Priority:** must · **Depends on:** #9

## Goal
A reviewer runs the whole app with one command.

## Spec
- `backend/Dockerfile`: slim Python image, install from `requirements.lock.txt`, run uvicorn, non-root user.
- `frontend/Dockerfile`: multi-stage — Node builds the app, nginx serves `dist/` and proxies `/api` to the backend (pattern from Sentri's `nginx.conf`).
- `docker-compose.yml`: `backend` + `frontend`; `env_file: backend/.env`; named volume for `chroma_data`; healthcheck on `/health`.
- `.dockerignore` files so `.venv`, `node_modules`, `.env` never enter images.

## Acceptance criteria
- [x] Fresh clone into a new folder → copy `.env.example` → `docker compose up --build` → app works at `http://localhost:8080`
- [x] No secrets baked into images
- [x] Data survives `docker compose restart`

## Out of scope
Cloud deployment (documented in README section c).
