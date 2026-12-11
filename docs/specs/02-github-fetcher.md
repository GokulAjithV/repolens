# [backend] GitHub fetcher and file walker

**Covers:** FR-1, FR-2, NFR-3, NFR-5 · **Priority:** must · **Depends on:** #1

## Goal
Turn a GitHub URL into a list of source files on local disk that are safe and useful to index.

## Spec
- `clients/github.py`: `parse_repo_url(url) -> (owner, repo)`; reject anything that isn't `https://github.com/<owner>/<repo>` (optional trailing `/` or `.git`).
- Download the default-branch zipball to a temp dir and extract it. Adapted from Sentri's `download_github_repo`.
- `services/file_walker.py`: `walk_repo(root) -> list[SourceFile]` where `SourceFile` = path (relative), language, size, text.
- Skip ignored dirs (`.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `dist`, `build`), binary files, files over `MAX_FILE_KB`.
- If file count exceeds `MAX_FILES`, raise `RepoTooLargeError`.
- Language from extension (`.py` → python, `.ts` → typescript, etc.; unknown text → `text`).

## Acceptance criteria
- [ ] Valid URLs parse; `http://evil.com/x`, `https://github.com/onlyowner`, and non-GitHub hosts are rejected
- [ ] Ignored dirs, binaries and oversized files are skipped
- [ ] Too many files → `RepoTooLargeError`
- [ ] Paths are relative to the repo root (no zipball folder prefix)

## Tests
- URL parsing: valid and invalid cases
- Walker on a temp folder built in the test (no network)

## Out of scope
Private repos, branches other than default.
