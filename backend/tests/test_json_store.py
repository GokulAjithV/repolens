"""JsonFileStore on a real folder in tmp_path."""

from pathlib import Path

import pytest

from app.clients.json_store import JsonFileStore
from app.core.errors import RepoNotIndexedError


def test_save_then_load(tmp_path: Path) -> None:
    store = JsonFileStore(tmp_path / "data")

    store.save("owner__repo", "repo_map", {"endpoints": [{"path": "/x"}]})

    assert store.load("owner__repo", "repo_map") == {"endpoints": [{"path": "/x"}]}


def test_save_replaces_the_old_document(tmp_path: Path) -> None:
    store = JsonFileStore(tmp_path)
    store.save("owner__repo", "repo_map", {"v": 1})

    store.save("owner__repo", "repo_map", {"v": 2})

    assert store.load("owner__repo", "repo_map") == {"v": 2}


def test_missing_document_raises_not_indexed(tmp_path: Path) -> None:
    with pytest.raises(RepoNotIndexedError):
        JsonFileStore(tmp_path).load("owner__repo", "repo_map")


def test_folder_is_created_on_first_save_not_before(tmp_path: Path) -> None:
    root = tmp_path / "data"

    store = JsonFileStore(root)
    assert not root.exists()

    store.save("owner__repo", "repo_map", {})
    assert root.exists()


@pytest.mark.parametrize("repo_id", ["../secrets", "..", "a/b", "a\\b", "Owner__Repo", ""])
def test_unsafe_repo_id_is_refused_without_touching_disk(tmp_path: Path, repo_id: str) -> None:
    store = JsonFileStore(tmp_path / "data")

    with pytest.raises(RepoNotIndexedError):
        store.load(repo_id, "repo_map")
    with pytest.raises(RepoNotIndexedError):
        store.save(repo_id, "repo_map", {})

    assert not (tmp_path / "data").exists()


def test_delete_removes_the_document_and_ignores_a_missing_one(tmp_path: Path) -> None:
    store = JsonFileStore(tmp_path)
    store.save("owner__repo", "tour", {"summary": "old"})

    store.delete("owner__repo", "tour")
    store.delete("owner__repo", "tour")  # already gone: no error

    with pytest.raises(RepoNotIndexedError):
        store.load("owner__repo", "tour")
