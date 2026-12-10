import os
from pathlib import Path

import pytest

from app.core.errors import RepoTooLargeError
from app.services.file_walker import SourceFile, walk_repo

LIMITS = {"max_file_kb": 200, "max_files": 100}


def write(root: Path, rel_path: str, content: bytes | str = "x = 1\n") -> None:
    path = root / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode() if isinstance(content, str) else content
    path.write_bytes(data)


def paths(root: Path, **limits: int) -> list[str]:
    return [f.path for f in walk_repo(root, **{**LIMITS, **limits}).files]


def test_paths_are_relative_with_forward_slashes_and_sorted(tmp_path: Path) -> None:
    write(tmp_path, "b.py")
    write(tmp_path, "src/pkg/a.py")

    assert paths(tmp_path) == ["b.py", "src/pkg/a.py"]


def test_source_file_has_text_size_and_language(tmp_path: Path) -> None:
    write(tmp_path, "app.py", "print('hi')\n")

    [source] = walk_repo(tmp_path, **LIMITS).files

    assert source == SourceFile(path="app.py", language="python", size=12, text="print('hi')\n")


def test_ignored_dirs_are_skipped_at_any_depth(tmp_path: Path) -> None:
    for ignored in [".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"]:
        write(tmp_path, f"{ignored}/file.py")
    write(tmp_path, "src/node_modules/deep.js")
    write(tmp_path, "build.py")  # a file named like an ignored dir is kept

    assert paths(tmp_path) == ["build.py"]


def test_binary_and_non_utf8_files_are_skipped(tmp_path: Path) -> None:
    write(tmp_path, "logo.png", b"\x89PNG\r\n\x1a\n\x00\x00")
    write(tmp_path, "latin1.txt", b"caf\xe9")
    write(tmp_path, "ok.py")

    assert paths(tmp_path) == ["ok.py"]


def test_files_over_size_limit_are_skipped(tmp_path: Path) -> None:
    write(tmp_path, "exactly_1kb.txt", "a" * 1024)
    write(tmp_path, "over_1kb.txt", "a" * 1025)

    assert paths(tmp_path, max_file_kb=1) == ["exactly_1kb.txt"]


def test_env_files_are_skipped_except_example(tmp_path: Path) -> None:
    write(tmp_path, ".env", "GEMINI_API_KEY=secret")
    write(tmp_path, "backend/.env.local", "TOKEN=secret")
    write(tmp_path, ".env.example", "GEMINI_API_KEY=your-key-here")

    assert paths(tmp_path) == [".env.example"]


def test_skipped_counts_rejected_files_not_ignored_dirs(tmp_path: Path) -> None:
    write(tmp_path, "logo.png", b"\x00\x01")
    write(tmp_path, "big.txt", "a" * 2048)
    write(tmp_path, ".env", "SECRET=1")
    write(tmp_path, "node_modules/lib.js")  # never opened, so not counted
    write(tmp_path, "ok.py")

    result = walk_repo(tmp_path, max_file_kb=1, max_files=100)

    assert result.skipped == 3


def test_too_many_files_raises(tmp_path: Path) -> None:
    for i in range(3):
        write(tmp_path, f"f{i}.py")

    with pytest.raises(RepoTooLargeError):
        walk_repo(tmp_path, max_file_kb=200, max_files=2)


def test_file_count_at_limit_is_allowed(tmp_path: Path) -> None:
    for i in range(2):
        write(tmp_path, f"f{i}.py")

    assert len(paths(tmp_path, max_files=2)) == 2


@pytest.mark.parametrize(
    ("filename", "language"),
    [
        ("app.py", "python"),
        ("index.ts", "typescript"),
        ("App.tsx", "typescript"),
        ("main.js", "javascript"),
        ("README.md", "markdown"),
        ("pyproject.toml", "toml"),
        ("config.yaml", "yaml"),
        ("package.json", "json"),
        ("requirements.txt", "text"),
        ("Dockerfile", "text"),
        ("notes.unknownext", "text"),
    ],
)
def test_language_comes_from_extension(tmp_path: Path, filename: str, language: str) -> None:
    write(tmp_path, filename)

    [source] = walk_repo(tmp_path, **LIMITS).files

    assert source.language == language


def test_symlinks_are_skipped(tmp_path: Path) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text("secret = 1\n")
    repo = tmp_path / "repo"
    write(repo, "real.py")
    try:
        os.symlink(outside, repo / "link.py")
    except OSError:
        pytest.skip("creating symlinks needs extra rights on this machine")

    assert paths(repo) == ["real.py"]
