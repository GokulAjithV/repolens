"""JSON documents on disk: <root>/<repo_id>/<name>.json."""

import json
import re
from pathlib import Path

from app.core.errors import RepoNotIndexedError

# repo_id is "owner__repo", lowercase. Anything else (e.g. "../x" from a URL) is refused,
# so a request can never read or write outside `root`.
_SAFE_REPO_ID = re.compile(r"[a-z0-9][a-z0-9._-]*")


class JsonFileStore:
    def __init__(self, root: Path) -> None:
        self._root = root  # created on first save, not here

    def save(self, repo_id: str, name: str, data: dict) -> None:
        path = self._path(repo_id, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write a temp file, then rename: a crash mid-write never leaves half a document.
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(path)

    def delete(self, repo_id: str, name: str) -> None:
        self._path(repo_id, name).unlink(missing_ok=True)

    def load(self, repo_id: str, name: str) -> dict:
        try:
            return json.loads(self._path(repo_id, name).read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise RepoNotIndexedError(f"Repo {repo_id} is not indexed. Ingest it first.") from exc

    def _path(self, repo_id: str, name: str) -> Path:
        if not _SAFE_REPO_ID.fullmatch(repo_id):
            raise RepoNotIndexedError(f"Repo {repo_id} is not indexed. Ingest it first.")
        return self._root / repo_id / f"{name}.json"
