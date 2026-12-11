import pytest

from app.core.config import Settings
from app.core.errors import EmbeddingError, InvalidRepoUrlError, RepoNotFoundError
from app.services.ingest import IngestStats, ingest_repo, make_repo_id
from app.services.repo_map import load_repo_map
from tests.fakes import FakeEmbedder, FakeFetcher, FakeJsonStore, FakeStore

URL = "https://github.com/Owner/Repo"
REPO_FILES = {
    "app.py": "def f():\n    pass\n\ndef g():\n    pass\n",
    "README.md": "# Hello\n",
    "logo.png": b"\x89PNG\x00\x00",
}

pytestmark = pytest.mark.anyio


async def ingest(
    fetcher: FakeFetcher,
    embedder: FakeEmbedder | None = None,
    store: FakeStore | None = None,
    settings: Settings | None = None,
    json_store: FakeJsonStore | None = None,
) -> IngestStats:
    return await ingest_repo(
        URL,
        fetcher=fetcher,
        embedder=embedder or FakeEmbedder(),
        store=store or FakeStore(),
        json_store=json_store or FakeJsonStore(),
        settings=settings or Settings(_env_file=None),
    )


def test_repo_id_is_lowercase_owner_and_repo() -> None:
    assert make_repo_id("Owner", "My.Repo") == "owner__my.repo"


async def test_stats_have_correct_counts() -> None:
    store = FakeStore()

    stats = await ingest(FakeFetcher(REPO_FILES), store=store)

    assert stats.repo_id == "owner__repo"
    assert stats.files == 2  # app.py, README.md
    assert stats.skipped == 1  # logo.png
    assert stats.chunks == 3  # f, g, README window
    assert len(store.collections["owner__repo"]) == 3
    assert stats.seconds >= 0


async def test_fetcher_gets_owner_and_repo_from_url() -> None:
    fetcher = FakeFetcher(REPO_FILES)

    await ingest(fetcher)

    assert fetcher.calls == [("Owner", "Repo")]


async def test_reingest_leaves_one_clean_collection() -> None:
    store = FakeStore()

    await ingest(FakeFetcher(REPO_FILES), store=store)
    await ingest(FakeFetcher(REPO_FILES), store=store)

    assert list(store.collections) == ["owner__repo"]
    assert len(store.collections["owner__repo"]) == 3


async def test_reingest_drops_chunks_of_deleted_files() -> None:
    store = FakeStore()
    await ingest(FakeFetcher(REPO_FILES), store=store)

    await ingest(FakeFetcher({"README.md": "# Hello\n"}), store=store)

    assert [chunk.file_path for chunk, _ in store.collections["owner__repo"].values()] == [
        "README.md"
    ]


async def test_chunks_are_embedded_in_batches_with_file_prefix() -> None:
    embedder = FakeEmbedder()
    files = {f"m{i}.py": f"def f{i}():\n    pass\n" for i in range(5)}

    await ingest(FakeFetcher(files), embedder=embedder,
                 settings=Settings(_env_file=None, embed_batch_size=2))

    assert [len(batch) for batch in embedder.batches] == [2, 2, 1]
    assert embedder.batches[0][0].startswith("File: m0.py\nSymbol: f0\n")


async def test_embedding_failure_keeps_previous_index() -> None:
    store = FakeStore()
    await ingest(FakeFetcher(REPO_FILES), store=store)

    with pytest.raises(EmbeddingError):
        await ingest(FakeFetcher({"new.py": "x = 1\n"}), embedder=FakeEmbedder(fail=True),
                     store=store)

    assert len(store.collections["owner__repo"]) == 3


async def test_invalid_url_raises_before_fetching() -> None:
    fetcher = FakeFetcher(REPO_FILES)

    with pytest.raises(InvalidRepoUrlError):
        await ingest_repo("https://evil.com/x", fetcher=fetcher, embedder=FakeEmbedder(),
                          store=FakeStore(), json_store=FakeJsonStore(),
                          settings=Settings(_env_file=None))

    assert fetcher.calls == []


async def test_fetch_error_is_passed_on() -> None:
    with pytest.raises(RepoNotFoundError):
        await ingest(FakeFetcher({}, error=RepoNotFoundError("missing")))


async def test_temp_folder_is_deleted_after_success_and_failure() -> None:
    ok = FakeFetcher(REPO_FILES)
    await ingest(ok)

    failing = FakeFetcher({}, error=RepoNotFoundError("missing"))
    with pytest.raises(RepoNotFoundError):
        await ingest(failing)

    assert ok.dest is not None and not ok.dest.exists()
    assert failing.dest is not None and not failing.dest.exists()


async def test_one_log_line_per_ingest(captured_logs) -> None:
    await ingest(FakeFetcher(REPO_FILES))

    [entry] = [e for e in captured_logs.entries() if e["msg"] == "ingest completed"]
    assert entry["repo_id"] == "owner__repo"
    assert (entry["files"], entry["chunks"], entry["skipped"]) == (2, 3, 1)
    assert "seconds" in entry


async def test_texts_are_embedded_shortest_first_and_vectors_stay_with_their_chunk() -> None:
    # Sorting by length speeds up local embedding (a batch runs as slow as its longest text).
    embedder, store = FakeEmbedder(), FakeStore()
    files = {
        "long.py": "def long_one():\n" + "    x = 1\n" * 30,
        "short.py": "def s():\n    pass\n",
        "mid.py": "def mid():\n" + "    x = 1\n" * 5,
    }

    await ingest(FakeFetcher(files), embedder=embedder, store=store,
                 settings=Settings(_env_file=None, embed_batch_size=2))

    sent = [text for batch in embedder.batches for text in batch]
    assert sent == sorted(sent, key=len)
    # The fake vector starts with len(text): each chunk must keep its own vector.
    for chunk, vector in store.collections["owner__repo"].values():
        assert vector[0] == len(chunk.embed_text)


# ---------- repo map ----------

APP_WITH_ROUTE = '@app.get("/health")\ndef health():\n    ...\n'


async def test_repo_map_is_saved_and_counted() -> None:
    json_store = FakeJsonStore()
    files = {"main.py": APP_WITH_ROUTE, "requirements.txt": "fastapi\nhttpx\n"}

    stats = await ingest(FakeFetcher(files), json_store=json_store)

    assert (stats.endpoints, stats.dependencies) == (1, 2)
    repo_map = load_repo_map(json_store, "owner__repo")
    assert [e.path for e in repo_map.endpoints] == ["/health"]
    assert repo_map.file_tree == ["main.py", "requirements.txt"]


async def test_embedding_failure_keeps_previous_repo_map() -> None:
    json_store = FakeJsonStore()
    await ingest(FakeFetcher({"main.py": APP_WITH_ROUTE}), json_store=json_store)

    with pytest.raises(EmbeddingError):
        await ingest(FakeFetcher({"new.py": "x = 1\n"}), embedder=FakeEmbedder(fail=True),
                     json_store=json_store)

    assert load_repo_map(json_store, "owner__repo").file_tree == ["main.py"]


async def test_reingest_drops_the_cached_tour() -> None:
    json_store = FakeJsonStore()
    json_store.save("owner__repo", "tour", {"summary": "tour of the old code"})

    await ingest(FakeFetcher(REPO_FILES), json_store=json_store)

    assert ("owner__repo", "tour") not in json_store.documents
