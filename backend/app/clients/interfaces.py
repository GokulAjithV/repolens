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


class JsonStore(Protocol):
    """Small JSON documents per repo (repo map, tour). Plain dicts in and out."""

    def save(self, repo_id: str, name: str, data: dict) -> None:
        """Replace the document `name` for this repo."""
        ...

    def delete(self, repo_id: str, name: str) -> None:
        """Remove the document if it exists."""
        ...

    def load(self, repo_id: str, name: str) -> dict:
        """Raises RepoNotIndexedError if the document doesn't exist."""
        ...


@dataclass(frozen=True)
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    model: str  # which model answered (main or backup)


class LLM(Protocol):
    async def generate(self, system: str, prompt: str) -> LLMResult:
        ...
