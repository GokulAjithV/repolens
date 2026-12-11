"""GitHub client: the only place that talks to GitHub."""

import asyncio
import re
import zipfile
from pathlib import Path, PurePosixPath

import httpx

from app.core.errors import (
    GitHubError,
    InvalidRepoUrlError,
    RepoNotFoundError,
    RepoTooLargeError,
)

_ZIPBALL_URL = "https://api.github.com/repos/{owner}/{repo}/zipball"
_BYTES_PER_MB = 1024 * 1024

# https://github.com/<owner>/<repo>, optional ".git" and/or trailing "/". Nothing else.
# Owner: letters, digits, hyphens (GitHub's rule). Repo: letters, digits, ".", "_", "-".
_REPO_URL = re.compile(
    r"https://github\.com/(?P<owner>[A-Za-z0-9-]+)/(?P<repo>[A-Za-z0-9._-]+?)(?:\.git)?/?"
)


def parse_repo_url(url: str) -> tuple[str, str]:
    """Return (owner, repo) from a GitHub repo URL, or raise InvalidRepoUrlError."""
    match = _REPO_URL.fullmatch(url.strip())
    if match is None:
        raise InvalidRepoUrlError("Use a URL like https://github.com/<owner>/<repo>")

    owner, repo = match["owner"], match["repo"]
    if repo in {".", ".."}:
        raise InvalidRepoUrlError("Use a URL like https://github.com/<owner>/<repo>")
    return owner, repo


class GitHubFetcher:
    """RepoFetcher for public GitHub repos: download the zipball, then unzip in a worker thread."""

    def __init__(
        self,
        timeout_s: float,
        max_download_mb: int,
        max_unpacked_mb: int,
        transport: httpx.AsyncBaseTransport | None = None,  # tests pass a fake server
    ) -> None:
        self._timeout_s = timeout_s
        self._max_download_mb = max_download_mb
        self._max_unpacked_mb = max_unpacked_mb
        self._transport = transport

    async def fetch(self, owner: str, repo: str, dest: Path) -> Path:
        async with httpx.AsyncClient(timeout=self._timeout_s, transport=self._transport) as client:
            zip_path = await download_repo(owner, repo, dest, client, self._max_download_mb)
        # Unzipping is CPU and disk work: keep it off the event loop.
        return await asyncio.to_thread(extract_zip, zip_path, dest / "repo", self._max_unpacked_mb)


async def download_repo(
    owner: str, repo: str, dest: Path, client: httpx.AsyncClient, max_download_mb: int
) -> Path:
    """Download the default-branch zipball into `dest`. Returns the zip path.

    Removes any partial file if the download fails.
    """
    zip_path = dest / "repo.zip"
    try:
        await _stream_to_file(client, owner, repo, zip_path, max_download_mb * _BYTES_PER_MB)
    except BaseException:
        zip_path.unlink(missing_ok=True)
        raise
    return zip_path


def extract_zip(zip_path: Path, dest: Path, max_unpacked_mb: int) -> Path:
    """Extract a GitHub zipball into `dest`. Returns the repo root folder.

    Checks the layout and total unpacked size before writing anything (zip-bomb guard).
    This is blocking disk work: call it from a worker thread in async code.
    """
    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = archive.infolist()
            top_folder = _single_top_folder(members)
            _check_unpacked_size(members, max_unpacked_mb * _BYTES_PER_MB)
            archive.extractall(dest)
    except zipfile.BadZipFile as exc:
        raise GitHubError("GitHub sent a file that is not a valid zip") from exc
    return dest / top_folder


async def _stream_to_file(
    client: httpx.AsyncClient, owner: str, repo: str, zip_path: Path, limit_bytes: int
) -> None:
    url = _ZIPBALL_URL.format(owner=owner, repo=repo)
    try:
        async with client.stream("GET", url, follow_redirects=True) as response:
            _check_status(response.status_code, owner, repo)
            received = 0
            with zip_path.open("wb") as file:
                async for chunk in response.aiter_bytes():
                    received += len(chunk)
                    if received > limit_bytes:
                        raise RepoTooLargeError(f"{owner}/{repo} is over the download limit")
                    file.write(chunk)
    except httpx.HTTPError as exc:
        raise GitHubError(f"Could not download {owner}/{repo} from GitHub") from exc


def _check_status(status: int, owner: str, repo: str) -> None:
    if status == 404:
        raise RepoNotFoundError(f"No public repo {owner}/{repo} on GitHub")
    if status != 200:
        raise GitHubError(f"GitHub returned {status} for {owner}/{repo}")


def _single_top_folder(members: list[zipfile.ZipInfo]) -> str:
    """GitHub zipballs hold exactly one folder (owner-repo-sha). Reject anything else."""
    tops = {info.filename.split("/")[0] for info in members}
    if len(tops) != 1:
        raise GitHubError("Unexpected zip layout: expected one top-level folder")

    top = tops.pop()
    for info in members:
        inside_top = info.filename.startswith(top + "/")
        if top in {"", ".", ".."} or not inside_top or ".." in PurePosixPath(info.filename).parts:
            raise GitHubError("Unexpected zip layout: unsafe or misplaced path")
    return top


def _check_unpacked_size(members: list[zipfile.ZipInfo], limit_bytes: int) -> None:
    total = sum(info.file_size for info in members)
    if total > limit_bytes:
        raise RepoTooLargeError("Repo is over the unpacked size limit")
