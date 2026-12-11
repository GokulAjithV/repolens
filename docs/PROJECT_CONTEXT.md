# RepoLens — Project context

Read this with `CLAUDE.md` (how to work) and `REQUIREMENTS.md` (what to build). Work items live in GitHub issues #1–#13, mirrored in `docs/specs/`.

## Why this project exists
- Take-home assignment for a Forward Deployed Engineer role at Newpage Solutions (option 2: code documentation assistant).
- **Deadline: Friday 11 Dec 2026, 9 PM IST.** Time is the main constraint.
- They grade: a working solution, reasoning on RAG choices, clean/tested/containerised code, how AI tools are used, and a well-designed UI.
- Their rule: **"a solid, well-engineered basic solution beats an over-engineered complex one."** When in doubt, choose the simpler option.
- The README is written by me (the developer), not generated. Do not write or rewrite README prose unless I ask for a specific technical snippet.

## What the product does
1. User pastes a public GitHub repo URL.
2. Backend downloads it, chunks Python files by AST (other files by line windows), embeds chunks into Chroma, and builds a **repo map** (dependencies, HTTP endpoints, file tree, entry points).
3. An **onboarding tour** is generated from the repo map.
4. User asks questions. A **router** sends aggregate questions ("list all endpoints") to the repo map and everything else to vector search.
5. The answer cites exact files and lines, with GitHub links. If the repo doesn't contain the answer, it says so.

## Architecture
```
Ingest:  URL → fetch + walk → AST chunker → embed → Chroma
                    └──────→ repo map (JSON)
Query:   question → router → build context (guardrails) → Gemini → answer + citations
                       ├─ search: Chroma top-k
                       └─ aggregate: repo map
```

## Target folder layout
```
repolens/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, middleware, router includes
│   │   ├── api/                 # routes only: health, ingest, chat, tour
│   │   ├── services/            # file_walker, chunker, repo_map, router, ingest, answer, tour
│   │   ├── clients/             # interfaces.py (Protocols), github.py, gemini.py, chroma_store.py
│   │   └── core/                # config.py, logging.py, errors.py, deps.py
│   ├── tests/                   # mirrors app/; fakes in tests/fakes.py
│   ├── requirements.txt
│   ├── requirements.lock.txt
│   └── .env.example
├── frontend/                    # React + Vite + TS + Tailwind; API calls in src/api.ts
├── evals/                       # cases.yaml, run.py, results.md
├── docs/                        # PROJECT_CONTEXT.md, specs/, screenshots/
├── scripts/
├── docker-compose.yml
├── CLAUDE.md
├── REQUIREMENTS.md
└── DECISIONS.md                 # written by me
```

## Tech stack
| Layer | Choice | Notes |
|---|---|---|
| Backend | FastAPI, Python 3.11+ | Pydantic v2 models, pydantic-settings |
| LLM + embeddings | Gemini via the `google-genai` SDK | Model names come from settings (`LLM_MODEL`, `EMBED_MODEL`). **Check the current SDK docs before writing calls; don't guess method names.** |
| Vector store | Chroma, persistent, one collection per repo | Collection name: `owner__repo` |
| Parsing | Python `ast` | Use `lineno` / `end_lineno`; include decorator lines in a function's range |
| HTTP | httpx | For GitHub zipball download |
| Tests / lint | pytest, ruff | Tests offline, fakes injected |
| Frontend | React, Vite, TypeScript, Tailwind | |
| Packaging | Docker Compose | backend + frontend (nginx serves build, proxies `/api`) |

No LangChain or LangGraph. Plain Python functions and small classes.

## Core data models (backend)
```python
SourceFile:  path: str (relative), language: str, size: int, text: str

Chunk:       id: str ("<path>:<start>-<end>"), repo_id: str, file_path: str, language: str,
             symbol: str | None, kind: "function" | "class" | "module" | "window",
             start_line: int, end_line: int, text: str
             # embed_text = f"File: {file_path}\nSymbol: {symbol}\n{text}" (not stored as text)

RepoMap:     dependencies: [{name, version_spec, source_file}]
             endpoints:    [{method, path, handler, file_path, line}]
             file_tree:    [str]
             entry_points: [str]

Citation:    n: int, file_path, start_line, end_line, symbol, url
Answer:      text: str, citations: [Citation], route: "search" | "endpoints" | "dependencies" | "structure"
Tour:        summary, main_modules [{path, description}], entry_point, endpoint_count,
             key_dependencies [str], suggested_questions [str]
```

## API contract
| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/health` | — | `{"status": "ok"}` |
| POST | `/api/ingest` | `{"repo_url"}` | `{"repo_id", "files", "chunks", "skipped", "endpoints", "dependencies", "seconds"}` |
| GET | `/api/repos/{repo_id}/tour` | — | `Tour` |
| POST | `/api/chat` | `{"repo_id", "question"}` | `Answer` |

Errors: 422 bad input · 404 repo not found / unknown repo_id · 413 repo too large · 502 upstream (GitHub/Gemini) failure. Body: `{"error": "<code>", "message": "<human text>"}`.

GitHub line link: `https://github.com/<owner>/<repo>/blob/HEAD/<path>#L<start>-L<end>`

## Settings (`backend/.env`)
`GEMINI_API_KEY`, `LLM_MODEL`, `EMBED_MODEL`, `CHROMA_DIR=./chroma_data`, `DATA_DIR=./data` (repo maps, tours), `MAX_FILE_KB=200`, `MAX_FILES=2000`, `TOP_K=6`, `MAX_CONTEXT_TOKENS=6000`, `WINDOW_LINES=60`, `WINDOW_OVERLAP=10`, `LLM_TIMEOUT_S=30`, `LLM_RETRIES=2`, `LOG_LEVEL=INFO`.

## Reuse from Sentri (my earlier project: github.com/GokulAjithV/sentri)
Adapt, don't copy blindly. I must be able to explain every line.
| Sentri file | Use for | Change needed |
|---|---|---|
| `sentri-core/app/rag/embedder.py` → `download_github_repo` | `clients/github.py` | No token needed for public repos; return extracted root; typed errors (404, too large) |
| `sentri-core/app/rag/embedder.py` → file walk in `chunk_code_files` | `services/file_walker.py` | Separate walking from chunking; add size/binary limits |
| `sentri-core/app/rag/embedder.py` → `RecursiveCharacterTextSplitter` | **Replace** | AST chunker + line windows (issue #3) |
| `sentri-core/app/rag/vector_store.py` | `clients/chroma_store.py` | Use chromadb directly (no LangChain), collection per repo, reset on re-ingest |
| `sentri-client/src/components/ChatWindow.tsx` | Chat UI base | Render `[n]` citations as links, citation list, route badge |
| `sentri-client/nginx.conf` | Frontend container | Proxy `/api` to backend |

## Demo and eval repo
- Main: `https://github.com/GokulAjithV/crease-brain` (FastAPI backend; I know its code, so eval answers are easy to check).
- Second: one small public Python repo I didn't write, to show it generalises.

## Build order (GitHub issues)
| # | Issue | Priority |
|---|---|---|
| 1 | Foundation: config, JSON logging, request ID, CI | must |
| 2 | GitHub fetcher + file walker | must |
| 3 | AST chunker + line-window fallback | must |
| 4 | Embed, Chroma, POST /ingest | must |
| 5 | Repo map | must |
| 6 | Question router | must |
| 7 | Answer service + POST /chat + guardrails | must |
| 8 | Onboarding tour | must (plain only, see cuts) |
| 9 | Frontend: ingest, tour, chat, citations | must |
| 10 | Files-used panel | **cut** |
| 11 | Evals | must |
| 12 | Docker Compose + fresh-clone check | must |
| 13 | README, screenshots, Loom (written by me) | must |

Cut order if behind: streaming (already out) → tour polish → #10 → eval polish. Never cut tests, Docker, README.

### Cuts applied (11 Dec 2026, ~4.5 h before the deadline; table numbers above are spec numbers, GitHub = +1)
| Cut | Effect |
|---|---|
| Spec 10 / GitHub #11 Files-used panel | Not built; citation list covers "which files were used" |
| Spec 08 / GitHub #9 Tour | Plain version only: one prompt, no polish |
| Ingest progress | Timer-based stage text in the UI; no backend progress endpoint |
| Review rhythm for GitHub #6, #7, #9 | One stop per issue (plan + tests together), not tests → stop → code → stop |

| Live deploy (NFR-12) | Dropped after reading the assignment: it asks for a README section on productionizing for a hyper-scaler, not a hosted URL. Time (~45 min) goes to UI polish, which is graded ("We expect a well designed application") |

Kept on purpose: evals in full (spec 11). Loom video: required (the recruiter's email asks for it).

## Dev environment
- Windows, PowerShell. Activate venv: `.\.venv\Scripts\Activate.ps1`.
- When generating files from PowerShell, avoid `>` redirection (UTF-16); use `Set-Content -Encoding ascii` or write files directly.
- Repo uses LF line endings (`.gitattributes`).
- Internet is a mobile hotspot: prefer few, small dependency installs.

## Current status
- Done: repo created, scaffold (FastAPI `/health`, Vite app), requirements, specs, issues, CLAUDE.md.
- Next: issue #1.
