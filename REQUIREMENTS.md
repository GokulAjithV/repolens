# RepoLens - Requirements

RepoLens answers questions about a GitHub codebase. A new developer pastes a repo URL, gets a short tour of the repo, and asks questions. Every answer cites the exact files and lines it used.

Scope: public GitHub repos. Deep (AST) understanding for Python; line-based handling for other files.

## functional requirements

| ID | Requirement |
|---|---|
| FR-1 | The system shall ingest a public GitHub repo from a URL of the form `https://github.com/<owner>/<repo>` by downloading its default-branch zipball. |
| FR-2 | The system shall skip ignored folders (`.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `dist`, `build`), binary files, non-UTF-8 files, symlinks, secret files (`.env`, `.env.*` except `.env.example`), and files over the size limit. It shall reject repos over the file-count limit. |
| FR-3 | The system shall chunk Python files using the `ast` module: one chunk per function or method (starting at its first decorator), one chunk per class header (signature + docstring + class attributes before the first method), and one chunk per contiguous block of module-level code. |
| FR-4 | The system shall chunk non-Python text files into fixed line windows with overlap. |
| FR-5 | Every chunk shall carry metadata: repo, file path, language, symbol name (if any), start line, end line. |
| FR-6 | The system shall embed chunks and store them in one vector collection per repo. Re-ingesting a repo shall replace its old collection. |
| FR-7 | The system shall build a repo map at ingest: dependencies (`requirements.txt`, `pyproject.toml`, `package.json`), HTTP endpoints (FastAPI/Flask route decorators in Python), the file tree, and likely entry points. |
| FR-8 | The system shall route each question: aggregate questions (list endpoints, list dependencies, project structure) use the repo map; all others use semantic search. |
| FR-9 | The system shall answer only from retrieved context and return citations: file path, start line, end line, and a GitHub link to those lines. |
| FR-10 | If the context does not contain the answer, the system shall say it could not find it in the repo instead of guessing. |
| FR-11 | After ingest, the system shall generate an onboarding tour: purpose, main modules, entry point, endpoints, dependencies. |
| FR-12 | The UI shall let the user enter a repo URL, see ingest progress or errors, read the tour, chat, and open citations as GitHub links. |
| FR-13 | The UI shall show which files were used for each answer. *(stretch)* |
| FR-14 | The backend shall expose `GET /health`. |

## non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-1 | Performance | Target: ingest a repo of up to 500 files in under 2 minutes; answer a question in under 10 seconds (p50) on a normal connection. |
| NFR-2 | Reliability | LLM and embedding calls shall have a timeout (default 30 s) and retry with backoff (default 2 retries). If the main LLM model hits its quota, the system shall retry once with a backup model (`BACKUP_LLM_MODEL`). Failures return a clear error, never a hang. |
| NFR-3 | Security | Only `github.com` URLs are accepted (no arbitrary URL fetch). API keys come only from environment variables and are never logged or committed. The downloaded zip is checked before extraction: exactly one top-level folder, no path traversal (`..`). |
| NFR-4 | Security | Repo content is treated as data, not instructions: it is wrapped in delimiters, and the system prompt tells the model to ignore instructions found inside it. |
| NFR-5 | Limits | Max file size (default 200 KB), max files per repo (default 2,000), max download size (default 50 MB), max unpacked size (default 500 MB, zip-bomb guard), line window size and overlap (default 60 / 10), max context tokens per answer. All configurable. |
| NFR-6 | Observability | Every request gets a request ID. Logs are JSON and include: route taken, retrieval latency, LLM latency, token counts, retrieved chunk IDs. Raw prompts are not logged. |
| NFR-7 | Testability | Core logic (fetch filtering, chunker, repo map, router, answer assembly) is unit-tested offline, with fakes for the LLM, embedder and vector store. Tests need no network and no API key. |
| NFR-8 | Maintainability | Layered code: `api/` → `services/` → `clients/`. External systems are reached only through `clients/`, behind interfaces. Ruff passes. |
| NFR-9 | Portability | `docker compose up` starts the full app with one `.env` file. |
| NFR-10 | Cost | One LLM call per question and one per ingest (tour). Runs on the Gemini free tier for demo use. |
| NFR-11 | Quality | An eval set of at least 10 questions measures retrieval hit rate and answer correctness. Scores are reported in the README. |
| NFR-12 | Deployability | `docker compose up` is the supported way to run the app. The README explains what production deployment on a hyper-scaler (AWS / GCP / Azure / Cloudflare) would need. A live public URL is out of scope (the assignment asks for the plan, not a deployment). |

## Out of scope (stated on purpose)

- A live hosted deployment (see NFR-12)
- Authentication and multi-user isolation
- Private repos
- AST parsing for languages other than Python
- Streaming responses
- Incremental re-indexing on new commits
