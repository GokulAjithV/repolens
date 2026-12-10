"""Walk an extracted repo and return the text files worth indexing."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import RepoTooLargeError

IGNORED_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"})

LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".md": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".html": "html",
    ".css": "css",
    ".sh": "shell",
    ".sql": "sql",
    ".go": "go",
    ".java": "java",
    ".rs": "rust",
    ".rb": "ruby",
}
DEFAULT_LANGUAGE = "text"

_BINARY_SNIFF_BYTES = 8192
_BYTES_PER_KB = 1024


@dataclass(frozen=True)
class SourceFile:
    path: str  # relative to the repo root, "/" separators
    language: str
    size: int  # bytes
    text: str


@dataclass(frozen=True)
class WalkResult:
    files: list[SourceFile]  # sorted by path
    skipped: int  # files opened and rejected (ignored dirs are never opened, so not counted)


def walk_repo(root: Path, max_file_kb: int, max_files: int) -> WalkResult:
    """Return the text files under `root`, skipping ignored dirs, secrets, binaries and big files.

    Raises RepoTooLargeError as soon as more than `max_files` files are kept.
    """
    max_bytes = max_file_kb * _BYTES_PER_KB
    files: list[SourceFile] = []
    skipped = 0

    for path in _candidate_paths(root):
        source = _read_source_file(root, path, max_bytes)
        if source is None:
            skipped += 1
            continue
        files.append(source)
        if len(files) > max_files:
            raise RepoTooLargeError(f"Repo has more than {max_files} indexable files")

    files.sort(key=lambda source: source.path)
    return WalkResult(files=files, skipped=skipped)


def _candidate_paths(root: Path) -> Iterator[Path]:
    for dir_path, dir_names, file_names in os.walk(root):
        # Editing dir_names in place stops os.walk from going into ignored dirs.
        dir_names[:] = [name for name in dir_names if name not in IGNORED_DIRS]
        for name in file_names:
            yield Path(dir_path) / name


def _read_source_file(root: Path, path: Path, max_bytes: int) -> SourceFile | None:
    """Return the file as a SourceFile, or None if it should be skipped."""
    if path.is_symlink() or _is_secret_env_file(path.name):
        return None
    try:
        size = path.stat().st_size
        if size > max_bytes:
            return None
        data = path.read_bytes()
    except OSError:
        return None

    if b"\0" in data[:_BINARY_SNIFF_BYTES]:
        return None
    try:
        text = data.decode("utf-8-sig")  # -sig drops a leading BOM, which would break ast.parse
    except UnicodeDecodeError:
        return None

    return SourceFile(
        path=path.relative_to(root).as_posix(),
        language=_language_for(path),
        size=size,
        text=text,
    )


def _is_secret_env_file(name: str) -> bool:
    """`.env` and `.env.*` may hold real keys; `.env.example` is safe to index."""
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def _language_for(path: Path) -> str:
    return LANGUAGE_BY_EXTENSION.get(path.suffix.lower(), DEFAULT_LANGUAGE)
