"""FastAPI dependencies: the one place that picks real clients. Tests override these with fakes.

Clients are created on first use, not at startup, so the app starts without an API key
and without touching the Chroma folder. They are then kept on `app.state` for reuse.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path

from fastapi import Request

from app.clients.chroma_store import ChromaStore
from app.clients.gemini import GeminiEmbedder, GeminiLLM, build_gemini_client
from app.clients.github import GitHubFetcher
from app.clients.interfaces import LLM, Embedder, JsonStore, RepoFetcher, VectorStore
from app.clients.json_store import JsonFileStore
from app.clients.local_embedder import LocalEmbedder, load_local_model
from app.core.config import Settings
from app.core.errors import ConfigError


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_fetcher(request: Request) -> RepoFetcher:
    settings = get_settings(request)
    return GitHubFetcher(
        timeout_s=settings.github_timeout_s,
        max_download_mb=settings.max_download_mb,
        max_unpacked_mb=settings.max_unpacked_mb,
    )


def get_json_store(request: Request) -> JsonStore:
    # Cheap and stateless: a new one per request is fine. The folder is made on first save.
    return JsonFileStore(Path(get_settings(request).data_dir))


# `async def` so these run on the event loop, one at a time: two first requests can't both
# create a client.
async def get_store(request: Request) -> VectorStore:
    state = request.app.state
    if state.store is None:
        state.store = ChromaStore(path=state.settings.chroma_dir)
    return state.store


async def get_embedder(request: Request) -> Embedder:
    state = request.app.state
    if state.embedder is None:
        build = _EMBEDDER_BUILDERS[state.settings.embed_provider]
        # Building may download a model: run it off the event loop.
        state.embedder = await asyncio.to_thread(build, state.settings)
    return state.embedder


async def get_llm(request: Request) -> LLM:
    state = request.app.state
    if state.llm is None:
        settings: Settings = state.settings
        _require_gemini_key(settings)
        state.llm = GeminiLLM(
            client=build_gemini_client(settings),
            model=settings.llm_model,
            backup_model=settings.backup_llm_model,
            temperature=settings.llm_temperature,
        )
    return state.llm


def _require_gemini_key(settings: Settings) -> None:
    if not settings.gemini_api_key.get_secret_value():
        raise ConfigError("GEMINI_API_KEY is not set. Add it to backend/.env")


def _build_local_embedder(settings: Settings) -> Embedder:
    return LocalEmbedder(load_local_model(settings.local_embed_model, settings.model_cache_dir))


def _build_gemini_embedder(settings: Settings) -> Embedder:
    _require_gemini_key(settings)
    return GeminiEmbedder(
        client=build_gemini_client(settings),
        model=settings.embed_model,
        dimensions=settings.embed_dimensions,
    )


# Strategy per provider, picked by EMBED_PROVIDER.
_EMBEDDER_BUILDERS: dict[str, Callable[[Settings], Embedder]] = {
    "local": _build_local_embedder,
    "gemini": _build_gemini_embedder,
}
