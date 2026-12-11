import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.deps import get_json_store, get_llm
from app.main import create_app
from app.services.repo_map import Endpoint, RepoMap, save_repo_map
from tests.fakes import FakeJsonStore, FakeLLM

REPO = "owner__repo"
REPLY = {"summary": "A cricket API.", "main_modules": [{"path": "main.py", "description": "App"}],
         "key_dependencies": [], "suggested_questions": ["Where is auth handled?"]}


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, chroma_dir=str(tmp_path / "chroma"),
                    data_dir=str(tmp_path / "data"))


def make_client(settings: Settings, llm: FakeLLM) -> TestClient:
    json_store = FakeJsonStore()
    save_repo_map(json_store, REPO, RepoMap(
        dependencies=[], endpoints=[Endpoint("GET", "/health", "health", "main.py", 6)],
        file_tree=["main.py"], entry_points=["main.py"]))
    app = create_app(settings)
    app.dependency_overrides[get_json_store] = lambda: json_store
    app.dependency_overrides[get_llm] = lambda: llm
    return TestClient(app)


def test_tour_returns_the_tour(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM(json.dumps(REPLY)))

    response = client.get(f"/api/repos/{REPO}/tour")

    assert response.status_code == 200
    assert response.json() == {
        "summary": "A cricket API.",
        "main_modules": [{"path": "main.py", "description": "App"}],
        "entry_point": "main.py",
        "endpoint_count": 1,
        "key_dependencies": [],
        "suggested_questions": ["Where is auth handled?"],
    }


def test_unknown_repo_is_404(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM(json.dumps(REPLY)))

    response = client.get("/api/repos/nobody__nothing/tour")

    assert response.status_code == 404
    assert response.json()["error"] == "repo_not_indexed"


def test_llm_failure_still_returns_200_with_the_fallback_tour(test_settings: Settings) -> None:
    client = make_client(test_settings, FakeLLM(fail=True))

    response = client.get(f"/api/repos/{REPO}/tour")

    assert response.status_code == 200
    assert response.json()["summary"] == ""
    assert response.json()["endpoint_count"] == 1
