import io
import zipfile
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app.clients.github import GitHubFetcher, download_repo, extract_zip
from app.core.errors import GitHubError, RepoNotFoundError, RepoTooLargeError

MB = 1024 * 1024
ZIPBALL_URL = "https://api.github.com/repos/owner/repo/zipball"


def make_zip(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buffer.getvalue()


def mock_client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# ---------- download_repo ----------


@pytest.mark.anyio
async def test_download_saves_zip_and_follows_redirect(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == ZIPBALL_URL:
            return httpx.Response(302, headers={"Location": "https://codeload.github.com/x.zip"})
        return httpx.Response(200, content=b"zip-bytes")

    async with mock_client(handler) as client:
        zip_path = await download_repo("owner", "repo", tmp_path, client, max_download_mb=1)

    assert zip_path.read_bytes() == b"zip-bytes"


@pytest.mark.anyio
async def test_missing_repo_raises_not_found(tmp_path: Path) -> None:
    async with mock_client(lambda request: httpx.Response(404)) as client:
        with pytest.raises(RepoNotFoundError):
            await download_repo("owner", "repo", tmp_path, client, max_download_mb=1)


@pytest.mark.parametrize("status", [403, 500, 503])
@pytest.mark.anyio
async def test_github_error_status_raises_github_error(tmp_path: Path, status: int) -> None:
    async with mock_client(lambda request: httpx.Response(status)) as client:
        with pytest.raises(GitHubError):
            await download_repo("owner", "repo", tmp_path, client, max_download_mb=1)


@pytest.mark.anyio
async def test_network_failure_raises_github_error(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    async with mock_client(handler) as client:
        with pytest.raises(GitHubError):
            await download_repo("owner", "repo", tmp_path, client, max_download_mb=1)


@pytest.mark.anyio
async def test_download_over_limit_raises_and_leaves_no_file(tmp_path: Path) -> None:
    body = b"x" * (MB + MB // 2)  # 1.5 MB, limit is 1 MB

    async with mock_client(lambda request: httpx.Response(200, content=body)) as client:
        with pytest.raises(RepoTooLargeError):
            await download_repo("owner", "repo", tmp_path, client, max_download_mb=1)

    assert list(tmp_path.iterdir()) == []


# ---------- extract_zip ----------


def write_zip(tmp_path: Path, entries: dict[str, bytes]) -> Path:
    zip_path = tmp_path / "repo.zip"
    zip_path.write_bytes(make_zip(entries))
    return zip_path


def test_extract_returns_repo_root_without_zip_prefix(tmp_path: Path) -> None:
    zip_path = write_zip(tmp_path, {
        "owner-repo-abc123/README.md": b"# hi",
        "owner-repo-abc123/src/app.py": b"print('hi')",
    })
    dest = tmp_path / "out"

    root = extract_zip(zip_path, dest, max_unpacked_mb=1)

    assert root == dest / "owner-repo-abc123"
    assert (root / "src" / "app.py").read_text() == "print('hi')"


def test_unpacked_size_over_limit_raises_before_writing(tmp_path: Path) -> None:
    # Zeros compress to almost nothing: a tiny zip that unpacks past the limit.
    zip_path = write_zip(tmp_path, {"owner-repo-abc/big.bin": b"\0" * (2 * MB)})
    dest = tmp_path / "out"

    with pytest.raises(RepoTooLargeError):
        extract_zip(zip_path, dest, max_unpacked_mb=1)

    assert not dest.exists() or list(dest.iterdir()) == []


@pytest.mark.parametrize(
    "entries",
    [
        {"one/a.py": b"", "two/b.py": b""},     # two top-level folders
        {"a.py": b""},                          # file at the top, no folder
        {"../outside/a.py": b""},               # path traversal
    ],
)
def test_unexpected_zip_layout_raises_github_error(tmp_path: Path, entries: dict) -> None:
    zip_path = write_zip(tmp_path, entries)

    with pytest.raises(GitHubError):
        extract_zip(zip_path, tmp_path / "out", max_unpacked_mb=1)


def test_corrupt_zip_raises_github_error(tmp_path: Path) -> None:
    zip_path = tmp_path / "repo.zip"
    zip_path.write_bytes(b"not a zip")

    with pytest.raises(GitHubError):
        extract_zip(zip_path, tmp_path / "out", max_unpacked_mb=1)


# ---------- GitHubFetcher (download + extract, as used by ingest) ----------


@pytest.mark.anyio
async def test_fetcher_downloads_and_returns_repo_root(tmp_path: Path) -> None:
    zip_bytes = make_zip({"owner-repo-abc/app.py": b"x = 1\n"})
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=zip_bytes))
    fetcher = GitHubFetcher(timeout_s=5, max_download_mb=1, max_unpacked_mb=1, transport=transport)

    root = await fetcher.fetch("owner", "repo", tmp_path)

    assert (root / "app.py").read_text() == "x = 1\n"
