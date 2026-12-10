from fastapi import FastAPI
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import health
from app.core.config import Settings
from app.core.logging import configure_logging
from app.core.middleware import request_id_middleware


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests pass their own Settings so they never read a local `.env`."""
    settings = settings or Settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="RepoLens")
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_id_middleware)
    app.include_router(health.router)
    return app


app = create_app()
