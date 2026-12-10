import pytest

from app.clients.github import parse_repo_url
from app.core.errors import InvalidRepoUrlError


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo/", ("owner", "repo")),
        ("https://github.com/owner/repo.git", ("owner", "repo")),
        ("https://github.com/owner/repo.git/", ("owner", "repo")),
        ("https://github.com/my-org/my_repo.v2", ("my-org", "my_repo.v2")),
        ("  https://github.com/owner/repo  ", ("owner", "repo")),
    ],
)
def test_valid_urls_parse(url: str, expected: tuple[str, str]) -> None:
    assert parse_repo_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "http://evil.com/x",
        "http://github.com/owner/repo",
        "github.com/owner/repo",
        "https://evil.com/owner/repo",
        "https://github.com.evil.com/owner/repo",
        "https://evil.com/github.com/owner/repo",
        "https://www.github.com/owner/repo",
        "https://user@github.com/owner/repo",
        "https://github.com:8080/owner/repo",
        "https://github.com/onlyowner",
        "https://github.com/owner/repo/tree/main",
        "https://github.com/owner/repo?tab=readme",
        "https://github.com/owner/repo#readme",
        "https://github.com/../repo",
        "https://github.com/owner/..",
        "https://github.com/owner/.",
    ],
)
def test_invalid_urls_are_rejected(url: str) -> None:
    with pytest.raises(InvalidRepoUrlError):
        parse_repo_url(url)
