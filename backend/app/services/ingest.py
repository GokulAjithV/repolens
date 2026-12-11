"""Ingest: repo URL -> files -> chunks -> vectors -> one fresh collection per repo."""

import asyncio
import logging
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from app.clients.github import parse_repo_url
from app.clients.interfaces import Embedder, JsonStore, RepoFetcher, VectorStore
from app.core.config import Settings
from app.core.errors import EmbeddingError
from app.services.chunker import Chunk, chunk_file
from app.services.file_walker import WalkResult, walk_repo
from app.services.repo_map import RepoMap, build_repo_map, save_repo_map
from app.services.tour import forget_tour

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestStats:
    repo_id: str
    files: int
    chunks: int
    skipped: int
    endpoints: int
    dependencies: int
    seconds: float


def make_repo_id(owner: str, repo: str) -> str:
    """GitHub names are case-insensitive, so Owner/Repo and owner/repo share one collection."""
    return f"{owner}__{repo}".lower()


async def ingest_repo(
    repo_url: str,
    fetcher: RepoFetcher,
    embedder: Embedder,
    store: VectorStore,
    json_store: JsonStore,
    settings: Settings,
) -> IngestStats:
    started = time.perf_counter()
    owner, repo = parse_repo_url(repo_url)
    repo_id = make_repo_id(owner, repo)

    with tempfile.TemporaryDirectory(prefix="repolens-") as work_dir:
        root = await fetcher.fetch(owner, repo, Path(work_dir))
        # Walking, chunking and mapping are CPU and disk work: run them off the event loop.
        walk, chunks, repo_map = await asyncio.to_thread(_read_repo, root, settings)

    vectors = await _embed_in_batches(embedder, chunks, settings.embed_batch_size)
    # Reset only after embedding worked, so a failed re-ingest keeps the old index.
    await asyncio.to_thread(_replace_collection, store, repo_id, chunks, vectors)
    # Saved after the vectors, so a failed re-ingest keeps the old map and index together.
    await asyncio.to_thread(save_repo_map, json_store, repo_id, repo_map)
    await asyncio.to_thread(forget_tour, json_store, repo_id)  # rebuilt on the next GET /tour

    stats = IngestStats(
        repo_id=repo_id,
        files=len(walk.files),
        chunks=len(chunks),
        skipped=walk.skipped,
        endpoints=len(repo_map.endpoints),
        dependencies=len(repo_map.dependencies),
        seconds=round(time.perf_counter() - started, 2),
    )
    logger.info("ingest completed", extra=asdict(stats))
    return stats


def _read_repo(root: Path, settings: Settings) -> tuple[WalkResult, list[Chunk], RepoMap]:
    walk = walk_repo(root, settings.max_file_kb, settings.max_files)
    chunks = [
        chunk
        for source in walk.files
        for chunk in chunk_file(source, settings.window_lines, settings.window_overlap)
    ]
    return walk, chunks, build_repo_map(walk.files)


async def _embed_in_batches(
    embedder: Embedder, chunks: list[Chunk], batch_size: int
) -> list[list[float]]:
    """Returns one vector per chunk, in the same order as `chunks`."""
    texts = [chunk.embed_text for chunk in chunks]
    # Embed shortest first: a batch runs as slow as its longest text, so similar lengths
    # together measured 2x faster on CPU. `order[i]` is the chunk position of the i-th text sent.
    order = sorted(range(len(texts)), key=lambda position: len(texts[position]))
    vectors: list[list[float]] = [[] for _ in texts]
    for start in range(0, len(order), batch_size):
        positions = order[start : start + batch_size]
        batch_vectors = await embedder.embed_documents([texts[p] for p in positions])
        if len(batch_vectors) != len(positions):
            # Guards against one combined vector for many texts.
            raise EmbeddingError(
                f"Embedder returned {len(batch_vectors)} vectors for {len(positions)} texts"
            )
        for position, vector in zip(positions, batch_vectors, strict=True):
            vectors[position] = vector
    return vectors


def _replace_collection(
    store: VectorStore, repo_id: str, chunks: list[Chunk], vectors: list[list[float]]
) -> None:
    store.reset(repo_id)
    if chunks:
        store.add(repo_id, chunks, vectors)
