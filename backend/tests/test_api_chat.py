from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.deps import get_embedder, get_json_store, get_llm, get_store
from app.main import create_app
from app.services.chunker import Chunk
from tests.fakes import FakeEmbedder, FakeJsonStore, FakeLLM, FakeStore

REPO = "owner__repo"
QUESTION = "Where is the score updated?"
SCORE_CHUNK = Chunk(id="app/score.py:10-20", file_path="app/score.py", language="python",
                    symbol="update_score", kind="function", start_line=10, end_line=20,
                    text="def update_score(match):\n    match.runs += 1\n")


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, chroma_dir=str(tmp_path / "chroma"),
                    data_dir=str(tmp_path / "data"))


def indexed_store() -> FakeStore:
    store = FakeStore()
    store.reset(REPO)
    store.add(REPO, [SCORE_CHUNK], [[0.0]])
    return store


def make_client(settings: Settings, llm: FakeLLM | None = None,
                store: FakeStore | None = None) -> TestClient:
    """App with fakes swapped in. `llm=None` keeps the real (Gemini) LLM dependency."""
    app = create_app(settings)
    fakes = {get_embedder: FakeEmbedder(), get_store: store or indexed_store(),
             get_json_store: FakeJsonStore(), get_llm: llm}
    for dependency, fake in fakes.items():
        if fake is not None:
            app.dependency_overrides[dependency] = lambda fake=fake: fake
    return TestClient(app)


def post_chat(client: TestClient, body: dict | None = None):
    return client.post("/api/chat", json={"repo_id": REPO, "question": QUESTION}
                       if body is None else body)


def test_chat_returns_answer_citations_and_route(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM("Runs go up in `update_score` [1]."))

    response = post_chat(client)

    assert response.status_code == 200
    assert response.json() == {
        "text": "Runs go up in `update_score` [1].",
        "route": "search",
        "citations": [{
            "n": 1, "file_path": "app/score.py", "start_line": 10, "end_line": 20,
            "symbol": "update_score",
            "url": "https://github.com/owner/repo/blob/HEAD/app/score.py#L10-L20",
        }],
    }


def test_unknown_repo_is_404(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM(), store=FakeStore())

    response = post_chat(client, {"repo_id": "nobody__nothing", "question": QUESTION})

    assert response.status_code == 404
    assert response.json()["error"] == "repo_not_indexed"


@pytest.mark.parametrize("question", ["   ", "x" * 2001])
def test_empty_or_too_long_question_is_422(test_settings: Settings, question: str) -> None:
    client = make_client(test_settings, FakeLLM())

    response = post_chat(client, {"repo_id": REPO, "question": question})

    assert response.status_code == 422
    assert response.json()["error"] == "invalid_question"


def test_missing_field_is_422_invalid_request(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM())

    response = post_chat(client, {"repo_id": REPO})

    assert response.status_code == 422
    assert response.json()["error"] == "invalid_request"


def test_llm_failure_is_502(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM(fail=True))

    response = post_chat(client)

    assert response.status_code == 502
    assert response.json()["error"] == "llm_error"


def test_missing_api_key_is_a_clear_500(test_settings: Settings) -> None:
    # Real LLM dependency, no GEMINI_API_KEY in test settings.
    client = make_client(test_settings, llm=None)

    response = post_chat(client)

    assert response.status_code == 500
    assert response.json()["error"] == "config_error"
    assert "GEMINI_API_KEY" in response.json()["message"]
