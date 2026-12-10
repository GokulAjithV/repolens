import json
import logging
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import APP_LOGGER_NAME, JsonFormatter
from app.main import create_app


class ListHandler(logging.Handler):
    """Keeps formatted log lines in memory so tests can read them."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))

    def entries(self) -> list[dict]:
        return [json.loads(line) for line in self.lines]


@pytest.fixture
def anyio_backend() -> str:
    """Async tests (marked @pytest.mark.anyio) run on asyncio only."""
    return "asyncio"


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: never read a developer's local .env during tests.
    return Settings(_env_file=None)


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


@pytest.fixture
def captured_logs(client: TestClient) -> Iterator[ListHandler]:
    """Capture JSON log lines from the app logger. Depends on `client` so logging is configured first."""
    handler = ListHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger(APP_LOGGER_NAME)
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)
