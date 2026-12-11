"""Turn our errors into HTTP responses. Body is always {"error": <code>, "message": <text>}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.errors import (
    ConfigError,
    EmbeddingError,
    GitHubError,
    InvalidQuestionError,
    InvalidRepoUrlError,
    LLMError,
    RepoLensError,
    RepoNotFoundError,
    RepoNotIndexedError,
    RepoTooLargeError,
)

logger = logging.getLogger(__name__)

_ERROR_RESPONSES: dict[type[RepoLensError], tuple[int, str]] = {
    InvalidRepoUrlError: (422, "invalid_repo_url"),
    RepoNotFoundError: (404, "repo_not_found"),
    RepoNotIndexedError: (404, "repo_not_indexed"),
    RepoTooLargeError: (413, "repo_too_large"),
    GitHubError: (502, "github_error"),
    EmbeddingError: (502, "embedding_error"),
    LLMError: (502, "llm_error"),
    InvalidQuestionError: (422, "invalid_question"),
    ConfigError: (500, "config_error"),
}


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RepoLensError, _handle_repolens_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)


async def _handle_repolens_error(request: Request, exc: Exception) -> JSONResponse:
    status, code = _ERROR_RESPONSES.get(type(exc), (500, "internal_error"))
    logger.warning("request error", extra={"error": code, "status": status})
    return _error_response(status, code, str(exc))


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"])
    return _error_response(422, "invalid_request", f"{field}: {first['msg']}")


def _error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message})
