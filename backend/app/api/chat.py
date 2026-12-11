from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.clients.interfaces import LLM, Embedder, JsonStore, VectorStore
from app.core.config import Settings
from app.core.deps import get_embedder, get_json_store, get_llm, get_settings, get_store
from app.services.answer import answer_question

router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    repo_id: str
    question: str  # length is checked in the service, against MAX_QUESTION_CHARS


class CitationOut(BaseModel):
    n: int
    file_path: str
    start_line: int | None
    end_line: int | None
    symbol: str | None
    url: str


class ChatResponse(BaseModel):
    text: str
    citations: list[CitationOut]
    route: str


@router.post("/chat")
async def chat(
    body: ChatRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    store: Annotated[VectorStore, Depends(get_store)],
    json_store: Annotated[JsonStore, Depends(get_json_store)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> ChatResponse:
    answer = await answer_question(
        body.repo_id,
        body.question,
        embedder=embedder,
        store=store,
        json_store=json_store,
        llm=llm,
        settings=settings,
    )
    return ChatResponse(
        text=answer.text,
        citations=[CitationOut(**asdict(citation)) for citation in answer.citations],
        route=answer.route.value,
    )
