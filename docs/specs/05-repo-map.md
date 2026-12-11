# [backend] Repo map: dependencies, endpoints, file tree, entry points

**Covers:** FR-7 · **Priority:** must · **Depends on:** #2

## Goal
Answer "list all X" questions completely. Top-k search returns only a few chunks, so these facts are extracted once at ingest.

## Spec
- `services/repo_map.py`: `build_repo_map(files) -> RepoMap`, saved as JSON next to the Chroma data, keyed by `repo_id`.
- `RepoMap`:
  - `dependencies`: list of `{name, version_spec, source_file}` from `requirements.txt`, `pyproject.toml` (`[project].dependencies`), `package.json` (`dependencies`, `devDependencies`).
  - `endpoints`: list of `{method, path, handler, file_path, line}` from Python decorators: `@app.get/post/put/patch/delete(...)`, `@router.<method>(...)`, Flask `@app.route(path, methods=[...])`.
  - `file_tree`: list of relative paths.
  - `entry_points`: files named `main.py`, `app.py`, `manage.py`, `server.py`, `index.ts/js`, or containing `if __name__ == "__main__"`.
- Built during ingest (#4) and returned in the ingest stats as counts.

## Acceptance criteria
- [ ] Endpoints found with correct method, path, handler name and line
- [ ] Dependencies parsed from all three file types
- [ ] Missing files don't crash the builder (empty lists)

## Tests
- Inline FastAPI and Flask sources → expected endpoints
- Sample `requirements.txt`, `pyproject.toml`, `package.json` → expected dependencies

## Out of scope
Endpoints in non-Python frameworks (Express, Spring).
