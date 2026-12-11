from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.deps import get_embedder, get_fetcher, get_store
from app.core.errors import GitHubError, RepoNotFoundError, RepoTooLargeError
from app.main import create_app
from tests.fakes import FakeEmbedder, FakeFetcher, FakeStore

URL = "https://github.com/owner/repo"
FILES = {"app.py": "def f():\n    pass\n", "README.md": "# hi\n"}


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, chroma_dir=str(tmp_path / "chroma"),
                    data_dir=str(tmp_path / "data"))


def make_client(
    settings: Settings,
    fetcher: FakeFetcher | None = None,
    embedder: FakeEmbedder | None = None,
    store: FakeStore | None = None,
) -> TestClient:
    """App with fakes swapped in. A dependency left as None uses the real one."""
    app = create_app(settings)
    for dependency, fake in [(get_fetcher, fetcher), (get_embedder, embedder), (get_store, store)]:
        if fake is not None:
            app.dependency_overrides[dependency] = lambda fake=fake: fake
    return TestClient(app)


def post_ingest(client: TestClient, body: dict | None = None):
    return client.post("/api/ingest", json={"repo_url": URL} if body is None else body)


def test_ingest_returns_counts(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeFetcher(FILES), FakeEmbedder(), FakeStore())

    response = post_ingest(client)

    assert response.status_code == 200
    body = response.json()
    assert body["repo_id"] == "owner__repo"
    assert (body["files"], body["chunks"], body["skipped"]) == (2, 2, 0)
    assert (body["endpoints"], body["dependencies"]) == (0, 0)
    assert body["seconds"] >= 0


@pytest.mark.parametrize(
    ("fetch_error", "status", "code"),
    [
        (RepoNotFoundError("No public repo owner/repo on GitHub"), 404, "repo_not_found"),
        (RepoTooLargeError("owner/repo is over the download limit"), 413, "repo_too_large"),
        (GitHubError("GitHub returned 500 for owner/repo"), 502, "github_error"),
    ],
)
def test_fetch_errors_map_to_status(
    test_settings: Settings, fetch_error: Exception, status: int, code: str
) -> None:
    client = make_client(test_settings, FakeFetcher({}, error=fetch_error), FakeEmbedder(),
                         FakeStore())

    response = post_ingest(client)

    assert response.status_code == status
    assert response.json() == {"error": code, "message": str(fetch_error)}


def test_bad_url_is_422(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeFetcher(FILES), FakeEmbedder(), FakeStore())

    response = post_ingest(client, {"repo_url": "https://evil.com/x"})

    assert response.status_code == 422
    assert response.json()["error"] == "invalid_repo_url"


def test_missing_field_is_422_in_the_same_error_shape(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeFetcher(FILES), FakeEmbedder(), FakeStore())

    response = post_ingest(client, {})

    assert response.status_code == 422
    assert response.json()["error"] == "invalid_request"
    assert "message" in response.json()


def test_embedding_failure_is_502(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeFetcher(FILES), FakeEmbedder(fail=True), FakeStore())

    response = post_ingest(client)

    assert response.status_code == 502
    assert response.json()["error"] == "embedding_error"


def test_missing_api_key_is_a_clear_500(test_settings: Settings) -> None:
    # Real Gemini embedder, no GEMINI_API_KEY: the app must not crash, the request gets a clear error.
    gemini_settings = test_settings.model_copy(update={"embed_provider": "gemini"})
    client = make_client(gemini_settings, FakeFetcher(FILES), store=FakeStore())

    response = post_ingest(client)

    assert response.status_code == 500
    assert response.json()["error"] == "config_error"
    assert "GEMINI_API_KEY" in response.json()["message"]


def test_error_responses_carry_the_request_id(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeFetcher({}, error=RepoNotFoundError("missing")),
                         FakeEmbedder(), FakeStore())

    response = client.post("/api/ingest", json={"repo_url": URL},
                           headers={"X-Request-ID": "trace-7"})

    assert response.headers["X-Request-ID"] == "trace-7"


def test_app_starts_without_api_key_or_chroma_folder(test_settings: Settings) -> None:
    # Clients are created on first use, not at startup.
    client = TestClient(create_app(test_settings))

    assert client.get("/health").status_code == 200
    assert not Path(test_settings.chroma_dir).exists()
    assert not Path(test_settings.data_dir).exists()
