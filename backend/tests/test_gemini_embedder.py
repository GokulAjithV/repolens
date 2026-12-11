"""GeminiEmbedder with a stub in place of the SDK client: offline, no API key."""

from types import SimpleNamespace

import httpx
import httpx2
import pytest
from google.genai import errors, types

from app.clients.gemini import GeminiEmbedder
from app.core.errors import EmbeddingError

pytestmark = pytest.mark.anyio


class StubModels:
    """Stands in for `client.aio.models`. Returns one vector per Content it receives."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[dict] = []

    async def embed_content(self, *, model, contents, config) -> types.EmbedContentResponse:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error:
            raise self.error
        return types.EmbedContentResponse(
            embeddings=[types.ContentEmbedding(values=[float(i), 0.5]) for i in range(len(contents))]
        )


def make_embedder(models: StubModels) -> GeminiEmbedder:
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    return GeminiEmbedder(client=client, model="gemini-embedding-2", dimensions=768)


def texts_sent(call: dict) -> list[str]:
    return [content.parts[0].text for content in call["contents"]]


async def test_each_text_is_sent_as_its_own_content() -> None:
    # A plain list of strings would give ONE combined vector for gemini-embedding-2.
    models = StubModels()

    vectors = await make_embedder(models).embed_documents(["a", "b", "c"])

    [call] = models.calls
    assert all(isinstance(content, types.Content) for content in call["contents"])
    assert len(call["contents"]) == 3
    assert vectors == [[0.0, 0.5], [1.0, 0.5], [2.0, 0.5]]


async def test_documents_use_the_retrieval_document_prefix() -> None:
    models = StubModels()

    await make_embedder(models).embed_documents(["def f(): pass"])

    assert texts_sent(models.calls[0]) == ["title: none | text: def f(): pass"]


async def test_query_uses_the_code_retrieval_prefix() -> None:
    models = StubModels()

    vector = await make_embedder(models).embed_query("where is the score updated?")

    assert texts_sent(models.calls[0]) == [
        "task: code retrieval | query: where is the score updated?"
    ]
    assert vector == [0.0, 0.5]


async def test_model_and_dimensions_are_passed_on() -> None:
    models = StubModels()

    await make_embedder(models).embed_documents(["x"])

    call = models.calls[0]
    assert call["model"] == "gemini-embedding-2"
    assert call["config"].output_dimensionality == 768


async def test_no_texts_means_no_api_call() -> None:
    models = StubModels()

    assert await make_embedder(models).embed_documents([]) == []
    assert models.calls == []


@pytest.mark.parametrize(
    "error",
    [
        errors.ClientError(429, {"error": {"message": "quota", "status": "RESOURCE_EXHAUSTED"}}),
        errors.ServerError(503, {"error": {"message": "unavailable", "status": "UNAVAILABLE"}}),
        httpx.ConnectTimeout("timed out"),
        httpx2.ConnectTimeout("timed out"),  # the SDK sends requests through httpx2
    ],
)
async def test_api_and_network_errors_become_embedding_error(error: Exception) -> None:
    embedder = make_embedder(StubModels(error=error))

    with pytest.raises(EmbeddingError):
        await embedder.embed_documents(["x"])
    with pytest.raises(EmbeddingError):
        await embedder.embed_query("x")
