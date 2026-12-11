from fastapi import FastAPI
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import chat, health, ingest, tour
from app.api.error_handlers import register_error_handlers
from app.core.config import Settings
from app.core.logging import configure_logging
from app.core.middleware import request_id_middleware


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests pass their own Settings so they never read a local `.env`."""
    settings = settings or Settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="RepoLens")
    # Clients are created on first use (see core/deps.py), not here.
    app.state.settings = settings
    app.state.store = None
    app.state.embedder = None
    app.state.llm = None

    app.add_middleware(BaseHTTPMiddleware, dispatch=request_id_middleware)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(ingest.router)
    app.include_router(chat.router)
    app.include_router(tour.router)
    return app


app = create_app()
