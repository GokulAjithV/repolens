"""JSON logging. Every line carries the current request ID."""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

APP_LOGGER_NAME = "app"
NO_REQUEST_ID = "-"
_HANDLER_NAME = "repolens-json"

# Set by the request-ID middleware for the duration of each request.
request_id_var: ContextVar[str] = ContextVar("request_id", default=NO_REQUEST_ID)

# Attributes every LogRecord has. Anything else came from `extra=` and is logged as a field.
_STANDARD_RECORD_ATTRS = set(
    logging.LogRecord("", logging.INFO, "", 0, "", None, None).__dict__
) | {"message", "asctime"}

# Fields the formatter sets itself. An `extra=` key with one of these names is dropped.
_CORE_FIELDS = {"ts", "level", "msg", "request_id", "logger", "exc"}


class JsonFormatter(logging.Formatter):
    """Formats a log record as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "ts": _iso_timestamp(record.created),
            "level": record.levelname,
            "msg": record.getMessage(),
            "request_id": request_id_var.get(),
            "logger": record.name,
        }
        entry.update(_extra_fields(record))
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging(level: str) -> None:
    """Send everything under the `app` logger to stdout as JSON. Safe to call more than once."""
    logger = logging.getLogger(APP_LOGGER_NAME)
    for handler in list(logger.handlers):
        if handler.get_name() == _HANDLER_NAME:
            logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(level.upper())
    logger.propagate = False


def _iso_timestamp(created: float) -> str:
    return datetime.fromtimestamp(created, tz=UTC).isoformat(timespec="milliseconds")


def _extra_fields(record: logging.LogRecord) -> dict[str, object]:
    return {
        key: value
        for key, value in record.__dict__.items()
        if key not in _STANDARD_RECORD_ATTRS and key not in _CORE_FIELDS
    }
