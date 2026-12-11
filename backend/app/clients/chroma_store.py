"""Chroma vector store: one collection per repo, saved to disk. Vectors come from our embedder."""

import hashlib
import re
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings as ChromaSettings
from chromadb.errors import NotFoundError

from app.clients.interfaces import ScoredChunk
from app.core.errors import RepoNotIndexedError
from app.services.chunker import Chunk

_COSINE = {"hnsw": {"space": "cosine"}}


class ChromaStore:
    def __init__(self, path: str | Path) -> None:
        self._client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )

    def reset(self, repo_id: str) -> None:
        name = collection_name(repo_id)
        try:
            self._client.delete_collection(name)
        except NotFoundError:
            pass
        # embedding_function=None: we always pass vectors, so Chroma never loads its own model.
        self._client.create_collection(name, configuration=_COSINE, embedding_function=None)

    def add(self, repo_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        collection = self._collection(repo_id)
        batch_size = self._client.get_max_batch_size()
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            collection.add(
                ids=[chunk.id for chunk in batch],
                embeddings=vectors[start : start + batch_size],
                documents=[chunk.text for chunk in batch],
                metadatas=[_to_metadata(chunk) for chunk in batch],
            )

    def query(self, repo_id: str, vector: list[float], k: int) -> list[ScoredChunk]:
        collection = self._collection(repo_id)
        result = collection.query(
            query_embeddings=[vector],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        rows = zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
            strict=True,
        )
        return [
            # Cosine distance: 0 = same direction. Score: higher = more similar.
            ScoredChunk(chunk=_to_chunk(chunk_id, text, metadata), score=1 - distance)
            for chunk_id, text, metadata, distance in rows
        ]

    def _collection(self, repo_id: str) -> Collection:
        try:
            return self._client.get_collection(collection_name(repo_id), embedding_function=None)
        except NotFoundError as exc:
            raise RepoNotIndexedError(f"Repo {repo_id} is not ingested yet") from exc


def collection_name(repo_id: str) -> str:
    """A valid, unique Chroma name: letters, digits, '_' and '-', starting and ending with a
    letter or digit. The hash keeps "my.repo" and "my-repo" apart after '.' becomes '-'."""
    safe = re.sub(r"[^a-z0-9_-]", "-", repo_id.lower())
    digest = hashlib.sha1(repo_id.encode()).hexdigest()[:8]
    return f"repo-{safe}-{digest}"


def _to_metadata(chunk: Chunk) -> dict[str, str | int]:
    return {
        "file_path": chunk.file_path,
        "language": chunk.language,
        "symbol": chunk.symbol or "",
        "kind": chunk.kind,
        "start_line": chunk.start_line,
        "end_line": chunk.end_line,
    }


def _to_chunk(chunk_id: str, text: str, metadata: dict) -> Chunk:
    return Chunk(
        id=chunk_id,
        file_path=metadata["file_path"],
        language=metadata["language"],
        symbol=metadata["symbol"] or None,
        kind=metadata["kind"],
        start_line=metadata["start_line"],
        end_line=metadata["end_line"],
        text=text,
    )
