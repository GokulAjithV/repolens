from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.clients.interfaces import Embedder, RepoFetcher, VectorStore
from app.core.config import Settings
from app.core.deps import get_embedder, get_fetcher, get_settings, get_store
from app.services.ingest import ingest_repo

router = APIRouter(prefix="/api")


class IngestRequest(BaseModel):
    repo_url: str


class IngestResponse(BaseModel):
    repo_id: str
    files: int
    chunks: int
    skipped: int
    seconds: float


@router.post("/ingest")
async def ingest(
    body: IngestRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    fetcher: Annotated[RepoFetcher, Depends(get_fetcher)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    store: Annotated[VectorStore, Depends(get_store)],
) -> IngestResponse:
    stats = await ingest_repo(
        body.repo_url, fetcher=fetcher, embedder=embedder, store=store, settings=settings
    )
    return IngestResponse(**asdict(stats))
