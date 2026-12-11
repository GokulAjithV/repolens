"""LocalEmbedder with a stub in place of the fastembed model: offline, no model download."""

import numpy as np
import pytest

from app.clients.local_embedder import LocalEmbedder
from app.core.errors import EmbeddingError

pytestmark = pytest.mark.anyio


class StubModel:
    """Stands in for fastembed.TextEmbedding. Returns numpy vectors, like the real one."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.passages: list[list[str]] = []
        self.queries: list[str] = []

    def passage_embed(self, texts):
        if self.error:
            raise self.error
        texts = list(texts)
        self.passages.append(texts)
        return (np.array([float(i), 0.5], dtype=np.float32) for i in range(len(texts)))

    def query_embed(self, query):
        if self.error:
            raise self.error
        self.queries.append(query)
        yield np.array([9.0, 0.5], dtype=np.float32)


async def test_documents_give_one_plain_float_list_per_text() -> None:
    model = StubModel()

    vectors = await LocalEmbedder(model).embed_documents(["a", "b", "c"])

    assert model.passages == [["a", "b", "c"]]
    assert vectors == [[0.0, 0.5], [1.0, 0.5], [2.0, 0.5]]
    assert all(type(value) is float for vector in vectors for value in vector)


async def test_query_uses_the_query_embedding() -> None:
    model = StubModel()

    vector = await LocalEmbedder(model).embed_query("where is the score updated?")

    assert model.queries == ["where is the score updated?"]
    assert vector == [9.0, 0.5]


async def test_no_texts_means_no_model_call() -> None:
    model = StubModel()

    assert await LocalEmbedder(model).embed_documents([]) == []
    assert model.passages == []


async def test_model_failure_becomes_embedding_error() -> None:
    embedder = LocalEmbedder(StubModel(error=RuntimeError("onnx failed")))

    with pytest.raises(EmbeddingError):
        await embedder.embed_documents(["x"])
    with pytest.raises(EmbeddingError):
        await embedder.embed_query("x")
