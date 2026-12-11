"""Local embeddings with fastembed (ONNX model on CPU). No API key, no rate limits."""

import asyncio
from collections.abc import Callable, Iterable

from fastembed import TextEmbedding

from app.core.errors import EmbeddingError


def load_local_model(model_name: str, cache_dir: str) -> TextEmbedding:
    """Downloads the model into `cache_dir` on first use (~67 MB for bge-small), then loads it.

    Slow the first time: call it from a worker thread.
    """
    try:
        return TextEmbedding(model_name=model_name, cache_dir=cache_dir)
    except Exception as exc:  # download or ONNX errors come in many types
        raise EmbeddingError(f"Could not load local embedding model {model_name}") from exc


class LocalEmbedder:
    def __init__(self, model: TextEmbedding) -> None:
        self._model = model

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        # Embedding is CPU work: keep it off the event loop.
        return await asyncio.to_thread(_vectors, self._model.passage_embed, texts)

    async def embed_query(self, text: str) -> list[float]:
        [vector] = await asyncio.to_thread(_vectors, self._model.query_embed, text)
        return vector


def _vectors(embed: Callable[..., Iterable], texts: str | list[str]) -> list[list[float]]:
    """Run a fastembed call and turn its numpy arrays into plain float lists."""
    try:
        return [vector.tolist() for vector in embed(texts)]
    except Exception as exc:  # ONNX runtime errors come in many types
        raise EmbeddingError("Local embedding failed") from exc
