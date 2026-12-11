"""Gemini client: the only place that talks to Google's Gemini API."""

import httpx
import httpx2  # the google-genai SDK sends its requests through httpx2 (a dependency of the SDK)
from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.core.errors import EmbeddingError

# gemini-embedding-2 has no task_type; Google's docs recommend these prefixes for retrieval.
_DOCUMENT_PREFIX = "title: none | text: "
_QUERY_PREFIX = "task: code retrieval | query: "

_CALL_ERRORS = (errors.APIError, httpx.HTTPError, httpx2.HTTPError)


def build_gemini_client(settings: Settings) -> genai.Client:
    """One SDK client with our timeout and retry settings.

    The SDK retries with exponential backoff on 408, 429, 500, 502, 503, 504, 529.
    """
    return genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        http_options=types.HttpOptions(
            timeout=int(settings.llm_timeout_s * 1000),  # the SDK expects milliseconds
            retry_options=types.HttpRetryOptions(attempts=settings.llm_retries + 1),
        ),
    )


class GeminiEmbedder:
    def __init__(self, client: genai.Client, model: str, dimensions: int) -> None:
        self._client = client
        self._model = model
        self._dimensions = dimensions

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._embed([_DOCUMENT_PREFIX + text for text in texts])

    async def embed_query(self, text: str) -> list[float]:
        [vector] = await self._embed([_QUERY_PREFIX + text])
        return vector

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        # Each text in its own Content. A plain list of strings would give ONE combined vector.
        contents = [types.Content(parts=[types.Part(text=text)]) for text in texts]
        config = types.EmbedContentConfig(output_dimensionality=self._dimensions)
        try:
            response = await self._client.aio.models.embed_content(
                model=self._model, contents=contents, config=config
            )
        except _CALL_ERRORS as exc:
            raise EmbeddingError(f"Gemini embedding failed: {_describe(exc)}") from exc
        return [list(embedding.values or []) for embedding in response.embeddings or []]


def _describe(exc: Exception) -> str:
    if isinstance(exc, errors.APIError):
        return f"{exc.code} {exc.status}"
    return type(exc).__name__
