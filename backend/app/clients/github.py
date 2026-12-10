"""GitHub client: the only place that talks to GitHub."""

import re

from app.core.errors import InvalidRepoUrlError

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
