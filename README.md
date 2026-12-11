# RepoLens

Paste a public GitHub repo URL, get a short tour of the codebase, then ask questions about it.
Every answer cites the exact files and lines it used, and links to them on GitHub.
If the answer isn't in the repo, it says so instead of guessing.

This is my take-home for the Forward Deployed Engineer role (option 2: code documentation assistant).

![Answer with citations](docs/screenshots/04-code-answer.png)

**Video walkthrough:** https://www.loom.com/share/744dac728d5a420cace103b0ac8883a4

---

## Contents

- [a. Quick setup](#a-quick-setup)
- [b. Architecture overview](#b-architecture-overview)
- [c. Productionizing on a hyper-scaler](#c-productionizing-on-a-hyper-scaler)
- [d. RAG / LLM approach and decisions](#d-rag--llm-approach-and-decisions)
- [e. Key technical decisions](#e-key-technical-decisions)
- [f. Engineering standards](#f-engineering-standards)
- [g. How I used AI tools](#g-how-i-used-ai-tools)
- [h. What I'd do with more time](#h-what-id-do-with-more-time)
- [Screenshots](#screenshots)

---

## a. Quick setup

You need Docker and a Gemini API key (the free tier is enough).

```bash
git clone https://github.com/GokulAjithV/repolens.git
cd repolens
cp backend/.env.example backend/.env      # then set GEMINI_API_KEY in backend/.env
docker compose up --build
```

Open **http://localhost:8080**, click "Try an example" (or paste any public GitHub repo), then ask away.

- First build: ~2 min (packages + embedding model). Later builds are cached.
- Example repo (29 files) ingests in ~30–45 s.
- Data lives in a Docker volume: survives restarts; `docker compose down -v` wipes it.

**Without Docker (dev mode)**

```bash
# backend (Python 3.11)
cd backend
python -m venv .venv && .venv/Scripts/activate      # source .venv/bin/activate on Linux/macOS
pip install -r requirements.txt
cp .env.example .env                                # set GEMINI_API_KEY
uvicorn app.main:app --reload                       # http://localhost:8000

# frontend (Node 22)
cd frontend
npm install
npm run dev                                         # http://localhost:5173, proxies /api to :8000
```

**Tests, lint, evals**

```bash
cd backend && pytest          # 275 tests, offline: no network, no API key
cd backend && ruff check .
python evals/run.py --api http://localhost:8080   # backend venv active (httpx, pyyaml); app running; ~14 Gemini calls
```

---

## b. Architecture overview

```mermaid
flowchart LR
    UI[React UI<br/>nginx :8080] -->|/api| API[FastAPI]

    subgraph Ingest
        API --> F[GitHub zipball<br/>download + file walker]
        F --> C[Chunker<br/>Python AST / line windows]
        C --> E[Embedder<br/>fastembed bge-small, local CPU]
        E --> V[(Chroma<br/>one collection per repo)]
        F --> M[Repo map<br/>endpoints, deps, tree, entry points]
        M --> J[(JSON store)]
    end

    subgraph Question
        API --> R{Router<br/>keyword rules}
        R -->|search| V
        R -->|endpoints / deps / structure| J
        V --> P[Prompt builder<br/>numbered sources, token budget]
        J --> P
        P --> L[Gemini flash-lite<br/>backup: 3.8-flash]
        L --> A[Answer + only the cited sources<br/>file, lines, GitHub link]
    end
```

**Flows**

| Flow | Steps |
|---|---|
| Ingest `POST /api/ingest` | Download zip → skip binaries, secrets, big files → chunk → embed locally → Chroma. Build the repo map with `ast` (endpoints incl. router prefixes, dependencies, tree, entry points). No LLM. |
| Question `POST /api/chat` | Router: "list all…" questions → repo map; others → top-6 vector search. Numbered sources → Gemini → only cited sources returned. |
| Tour `GET /api/repos/{id}/tour` | Built on first request, cached. Facts from the map, prose from the LLM, checked against the map. |

**Code layout**

```
backend/app/
  api/        routes only: validate, call a service, map errors to HTTP
  services/   file_walker, chunker, repo_map, router, ingest, answer, tour
  clients/    the only code that talks to GitHub, Gemini, Chroma, disk (behind small Protocols)
  core/       settings, JSON logging, request-ID middleware, dependency wiring
backend/tests/  275 offline tests with fakes for LLM, embedder, vector store
frontend/       React + Vite + TypeScript + Tailwind, all API calls in src/api.ts
evals/          eval cases, runner, results
docs/specs/     one spec per GitHub issue
```

---

## c. Productionizing on a hyper-scaler

Example on GCP (Gemini → Vertex AI keeps it in one cloud). AWS equivalent: ECS Fargate, SQS, RDS pgvector, S3, Bedrock.

| Area | Today | Production |
|---|---|---|
| Ingest | One long HTTP request, timer-based progress | Job queue (Pub/Sub / Cloud Tasks) + worker; UI polls real job status |
| Compute | One container | Cloud Run for the API; separate workers for ingest/embedding |
| Vector store | Chroma on local disk | Cloud SQL + pgvector (one swap behind `VectorStore`) |
| Repo maps, tours | JSON files on a volume | Postgres or Cloud Storage (one swap behind `JsonStore`) |
| Frontend | nginx container | Static files on Cloud Storage + CDN |
| LLM | API key, free tier | Vertex AI, provisioned quota, backup model with its own short timeout |
| Secrets | `.env` file | Secret Manager |
| Users | None, public repos only | SSO, per-tenant isolation, GitHub App for private repos, rate limits |
| Freshness | Manual re-ingest | Push webhook → re-index changed files only |
| Observability | JSON logs with request ID | Cloud Logging, OpenTelemetry traces, latency/token/cost dashboards |
| Quality | Evals run by hand | Evals in CI as a deploy gate for prompt/model changes |
| Delivery | `docker compose up` | CI → Artifact Registry → Cloud Run, Terraform |
| Cost | Free tier | Answer cache per (repo, commit, question); token budgets per tenant |

---

## d. RAG / LLM approach and decisions

| Topic | Considered | Chosen | Why |
|---|---|---|---|
| **Chunking** | Fixed-size chunks · AST · tree-sitter | Python `ast` (function, class header, module block); 60-line windows for other files | Whole functions, exact line ranges for citations |
| **Embedding text** | Raw code · code + metadata | Path + symbol name + code | Names improve retrieval |
| **Embedding model** | Gemini · local fastembed | Local `bge-small-en-v1.5` | Gemini free tier hit 429 (each chunk = 1 request); local is free and offline |
| **LLM** | `gemini-3.8-flash` · `gemini-3.5-flash-lite` | flash-lite, 3.8-flash as backup | Measured: 2 s vs 22 s + 503s |
| **Vector DB** | Chroma · pgvector · cloud DBs | Chroma embedded, one collection per repo | No setup; one-file swap later |
| **Retrieval** | Top-k · bigger k · repo map + router | Top-6 search + repo map for "list all…" questions | Top-k can't list 43 endpoints |
| **Orchestration** | LangChain · LangGraph · plain Python | Plain Python | Linear flow; nothing a framework adds |
| **Prompt** | — | Answer only from context, cite `[n]`, fixed "not found" sentence, temperature 0.2 | Strict, and refusals are testable |
| **Context** | — | Numbered sources in `<context>` tags, 6,000-token budget | Predictable cost and latency |
| **Guardrails** | — | GitHub-only URLs, size and zip checks, `.env` skipped, context-tag escaping, no LLM call without sources, only cited sources returned, tour checked against the map | Repo content is untrusted |
| **Quality** | Manual checks · keyword evals · LLM judge | 275 offline tests + 14-case eval set | Numbers instead of "looks good" |
| **Observability** | — | JSON logs with request ID, route, latencies, tokens, model, chunk IDs; never the question or code | Debuggable without logging user data |

### Eval results

14 questions on [crease-brain](https://github.com/GokulAjithV/crease-brain) (my own FastAPI repo, so I can verify every answer): 8 code search, 3 repo map, 2 not in the repo, 1 prompt injection. Details: [`evals/results.md`](evals/results.md).

| Metric | What it checks | Score |
|---|---|---|
| Retrieval hit rate | The right file is cited | **90%** |
| Fact match | The answer contains the facts from the code (`bcrypt`, `HS256`, …) | **100%** |
| Route accuracy | Aggregate vs search questions routed correctly | **100%** |
| Refusal accuracy | "Does it send email?" → "I couldn't find this in the repo." (incl. the injection case) | **100%** |
| Cases passed | | **13 / 14** |
| Latency p50 / max | | **1.8 s / 14.2 s** (max = the 43-endpoint list) |

- **The one miss:** "How are live score updates sent?" was answered correctly but cited the README instead of `services/websocket.py`. Left as a miss.
- **Limits:** keyword scoring, one repo, ±1 case between runs.

---

## e. Key technical decisions

- **Code-aware depth over breadth.** Exact line ranges, symbol names, full endpoint paths. My first endpoint list missed `/api` on 41 of 43 paths; fixed by following `include_router` across files.
- **Repo map + router** for aggregate questions instead of a bigger top-k: complete and cheap.
- **Measure, then pick.** Embedding switch (429s), LLM swap (2 s vs 22 s), and sorting chunks by length before embedding (ingest 57 s → 31 s) all came from real runs.
- **Tour on first request, not at ingest.** Ingest stays fast and LLM-free; LLM output is validated against the map.
- **Small Protocols at external boundaries.** Offline tests with fakes; production swaps are one file.
- **Errors are designed.** One error shape; every failure shows as a readable snackbar; long waits show progress and time.
- **Cut on purpose:** streaming, a separate files-used panel (sources list covers it), live deployment (section c instead), real ingest progress.

---

## f. Engineering standards

| Followed | Skipped / partial |
|---|---|
| Layers: `api/` → `services/` → `clients/` | No frontend unit or end-to-end tests (checked by hand + evals) |
| Type hints, Pydantic models, settings from env | No auth or rate limiting (out of scope) |
| 275 offline tests with injected fakes; ruff; CI on every push | No type checker in CI |
| Typed exceptions → HTTP codes in one place | `clients/interfaces.py` imports from `services/` (breaks my layering rule) |
| Security: URL allowlist, size/zip limits, `.env` skipped, `SecretStr`, no secrets in images, non-root container | Lock file generated on Windows (no `uvloop` in the image) |
| Pinned Docker deps, multi-stage frontend, healthcheck, volume | |
| One spec per issue, small commits | |

---

## g. How I used AI tools

**Claude Code** as a pair programmer. It types; I decide, and I can explain every line.

**Keeping it on my terms, repeatably**
- [`CLAUDE.md`](CLAUDE.md) in the repo: architecture rules, allowed patterns, standards, don'ts. Every session starts from it.
- Specs first ([`REQUIREMENTS.md`](REQUIREMENTS.md), [`docs/specs/`](docs/specs)), one issue at a time.
- Plan → my approval → tests → review → code (≤150 lines) → review, with "riskiest line + breaking input" on every diff.
- Real runs after each issue; most design changes came from them.
- A log of what changed and why, plus a private list of lines to study.

| Do | Don't |
|---|---|
| Plan with file and function names first | Generate a whole feature at once |
| Tests first, read as the spec | Edit a test to make it pass |
| Check SDK docs before API calls | Trust library calls from memory |
| Ask for the riskiest line | Add dependencies without asking |
| Run on real data | Treat "tests pass" as "it works" |

Design decisions and trade-offs are mine. This README was drafted with Claude from my notes (I was ill on the last day) and reviewed by me.

---

## h. What I'd do with more time

| Area | Next steps |
|---|---|
| Quality | LLM-as-judge in evals, more cases and repos; rank code above docs; hybrid search (BM25 + vectors); fall back to search when the map can't answer |
| Reliability | Faster backup-model fallback; background ingest jobs; streaming; split very large functions |
| Product | More languages (tree-sitter); private repos; chat history; follow-up questions |
| Engineering | Frontend tests; shared models module; mypy; Linux-built lock file; slimmer image |

**Edge cases not handled:** nested or double-mounted routers; class attributes after the first method; code like `scores[1]` in an answer could look like a citation (UI only links real sources); pinned dependency files list every package.

---

## Screenshots

| | |
|---|---|
| ![Home](docs/screenshots/01-home.png) Home | ![Ingest progress](docs/screenshots/02-ingest-progress.png) Ingest: elapsed timer and stage text |
| ![Tour](docs/screenshots/03-tour.png) Stats and onboarding tour | ![Code answer](docs/screenshots/04-code-answer.png) Code search answer with line citations |
| ![Endpoints](docs/screenshots/05-endpoints-from-repo-map.png) "List all API endpoints", answered from the repo map | ![Not in repo](docs/screenshots/06-not-in-repo.png) Not in the repo: refuses instead of guessing |
| ![Mobile](docs/screenshots/07-mobile.png) Mobile | ![Error](docs/screenshots/08-error-snackbar.png) Every server error shows as a snackbar |
