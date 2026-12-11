"""Runs against a real embedded Chroma in a temp folder. Offline: vectors are given, nothing is embedded."""

from pathlib import Path

import pytest

from app.clients.chroma_store import ChromaStore
from app.core.errors import RepoNotIndexedError
from app.services.chunker import Chunk


def make_chunk(n: int, symbol: str | None = None) -> Chunk:
    return Chunk(
        id=f"app/m.py:{n}-{n + 1}",
        file_path="app/m.py",
        language="python",
        symbol=symbol,
        kind="function" if symbol else "module",
        start_line=n,
        end_line=n + 1,
        text=f"line {n}\nline {n + 1}",
    )


X, Y, Z = [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]


@pytest.fixture
def store(tmp_path: Path) -> ChromaStore:
    return ChromaStore(path=tmp_path / "chroma")


def test_query_returns_nearest_chunk_with_all_fields(store: ChromaStore) -> None:
    named, unnamed = make_chunk(1, symbol="Score.update"), make_chunk(10)
    store.reset("owner__repo")
    store.add("owner__repo", [named, unnamed], [X, Y])

    [best, second] = store.query("owner__repo", [0.9, 0.1, 0.0], k=2)

    assert best.chunk == named
    assert second.chunk == unnamed  # symbol None survives the round trip
    assert best.score > second.score


def test_k_larger_than_collection_returns_all(store: ChromaStore) -> None:
    store.reset("owner__repo")
    store.add("owner__repo", [make_chunk(1), make_chunk(10)], [X, Y])

    assert len(store.query("owner__repo", X, k=10)) == 2


def test_reset_empties_the_collection(store: ChromaStore) -> None:
    store.reset("owner__repo")
    store.add("owner__repo", [make_chunk(1)], [X])

    store.reset("owner__repo")

    assert store.query("owner__repo", X, k=5) == []


def test_reset_works_for_a_new_repo(store: ChromaStore) -> None:
    store.reset("never__seen")

    assert store.query("never__seen", X, k=5) == []


def test_query_unknown_repo_raises(store: ChromaStore) -> None:
    with pytest.raises(RepoNotIndexedError):
        store.query("not__ingested", X, k=5)


def test_repos_are_kept_apart(store: ChromaStore) -> None:
    store.reset("a__one")
    store.reset("b__two")
    store.add("a__one", [make_chunk(1)], [X])
    store.add("b__two", [make_chunk(20)], [X])

    [only] = store.query("b__two", X, k=5)

    assert only.chunk.start_line == 20


def test_repo_names_that_differ_only_by_dot_or_dash_stay_separate(store: ChromaStore) -> None:
    store.reset("owner__my.repo")
    store.reset("owner__my-repo")
    store.add("owner__my.repo", [make_chunk(1)], [X])
    store.add("owner__my-repo", [make_chunk(2), make_chunk(3)], [Y, Z])

    assert len(store.query("owner__my.repo", X, k=5)) == 1
    assert len(store.query("owner__my-repo", X, k=5)) == 2


def test_repo_name_ending_in_symbol_is_accepted(store: ChromaStore) -> None:
    # Chroma collection names must start and end with a letter or digit.
    store.reset("owner__repo_")
    store.add("owner__repo_", [make_chunk(1)], [X])

    assert len(store.query("owner__repo_", X, k=1)) == 1


def test_data_survives_a_new_store_on_the_same_folder(tmp_path: Path) -> None:
    first = ChromaStore(path=tmp_path / "chroma")
    first.reset("owner__repo")
    first.add("owner__repo", [make_chunk(1)], [X])

    second = ChromaStore(path=tmp_path / "chroma")

    assert len(second.query("owner__repo", X, k=1)) == 1
