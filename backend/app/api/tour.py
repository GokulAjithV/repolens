from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.clients.interfaces import LLM, JsonStore
from app.core.config import Settings
from app.core.deps import get_json_store, get_llm, get_settings
from app.services.tour import get_tour

router = APIRouter(prefix="/api")


class ModuleOut(BaseModel):
    path: str
    description: str


class TourResponse(BaseModel):
    summary: str
    main_modules: list[ModuleOut]
    entry_point: str | None
    endpoint_count: int
    key_dependencies: list[str]
    suggested_questions: list[str]


@router.get("/repos/{repo_id}/tour")
async def tour(
    repo_id: str,
    settings: Annotated[Settings, Depends(get_settings)],
    json_store: Annotated[JsonStore, Depends(get_json_store)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> TourResponse:
    result = await get_tour(repo_id, json_store, llm, settings)
    return TourResponse(**asdict(result))
