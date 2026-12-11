"""Small interfaces for external systems. Services depend on these; tests pass fakes."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.services.chunker import Chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    score: float  # higher = more similar to the query


class RepoFetcher(Protocol):
    async def fetch(self, owner: str, repo: str, dest: Path) -> Path:
        """Download and unpack the repo under `dest`. Returns the repo root folder."""
        ...


class Embedder(Protocol):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, in the same order."""
        ...

    async def embed_query(self, text: str) -> list[float]:
        ...


class VectorStore(Protocol):
    def reset(self, repo_id: str) -> None:
        """Delete the repo's collection (if any) and start an empty one."""
        ...

    def add(self, repo_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        ...

    def query(self, repo_id: str, vector: list[float], k: int) -> list[ScoredChunk]:
        ...
