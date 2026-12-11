"""Ingest: repo URL -> files -> chunks -> vectors -> one fresh collection per repo."""

import asyncio
import logging
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from app.clients.github import parse_repo_url
from app.clients.interfaces import Embedder, RepoFetcher, VectorStore
from app.core.config import Settings
from app.core.errors import EmbeddingError
from app.services.chunker import Chunk, chunk_file
from app.services.file_walker import WalkResult, walk_repo

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestStats:
    repo_id: str
    files: int
    chunks: int
    skipped: int
    seconds: float


def make_repo_id(owner: str, repo: str) -> str:
    """GitHub names are case-insensitive, so Owner/Repo and owner/repo share one collection."""
    return f"{owner}__{repo}".lower()


async def ingest_repo(
    repo_url: str,
    fetcher: RepoFetcher,
    embedder: Embedder,
    store: VectorStore,
    settings: Settings,
) -> IngestStats:
    started = time.perf_counter()
    owner, repo = parse_repo_url(repo_url)
    repo_id = make_repo_id(owner, repo)

    with tempfile.TemporaryDirectory(prefix="repolens-") as work_dir:
        root = await fetcher.fetch(owner, repo, Path(work_dir))
        # Walking and chunking are CPU and disk work: run them off the event loop.
        walk, chunks = await asyncio.to_thread(_walk_and_chunk, root, settings)

    vectors = await _embed_in_batches(embedder, chunks, settings.embed_batch_size)
    # Reset only after embedding worked, so a failed re-ingest keeps the old index.
    await asyncio.to_thread(_replace_collection, store, repo_id, chunks, vectors)

    stats = IngestStats(
        repo_id=repo_id,
        files=len(walk.files),
        chunks=len(chunks),
        skipped=walk.skipped,
        seconds=round(time.perf_counter() - started, 2),
    )
    logger.info("ingest completed", extra=asdict(stats))
    return stats


def _walk_and_chunk(root: Path, settings: Settings) -> tuple[WalkResult, list[Chunk]]:
    walk = walk_repo(root, settings.max_file_kb, settings.max_files)
    chunks = [
        chunk
        for source in walk.files
        for chunk in chunk_file(source, settings.window_lines, settings.window_overlap)
    ]
    return walk, chunks


async def _embed_in_batches(
    embedder: Embedder, chunks: list[Chunk], batch_size: int
) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        batch_vectors = await embedder.embed_documents([chunk.embed_text for chunk in batch])
        if len(batch_vectors) != len(batch):
            # Guards against one combined vector for many texts.
            raise EmbeddingError(
                f"Embedder returned {len(batch_vectors)} vectors for {len(batch)} texts"
            )
        vectors.extend(batch_vectors)
    return vectors


def _replace_collection(
    store: VectorStore, repo_id: str, chunks: list[Chunk], vectors: list[list[float]]
) -> None:
    store.reset(repo_id)
    if chunks:
        store.add(repo_id, chunks, vectors)
