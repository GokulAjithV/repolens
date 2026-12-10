import json
import logging

from app.core.logging import JsonFormatter, request_id_var


def make_record(msg: str = "hello", **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, msg, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_log_line_is_json_with_required_fields() -> None:
    entry = json.loads(JsonFormatter().format(make_record()))

    assert entry["msg"] == "hello"
    assert entry["level"] == "INFO"
    assert entry["ts"]
    assert "request_id" in entry


def test_request_id_is_dash_outside_a_request() -> None:
    entry = json.loads(JsonFormatter().format(make_record()))

    assert entry["request_id"] == "-"


def test_request_id_comes_from_context() -> None:
    token = request_id_var.set("req-1")
    try:
        entry = json.loads(JsonFormatter().format(make_record()))
    finally:
        request_id_var.reset(token)

    assert entry["request_id"] == "req-1"


def test_extra_fields_are_included() -> None:
    entry = json.loads(JsonFormatter().format(make_record(route="search", chunks=3)))

    assert entry["route"] == "search"
    assert entry["chunks"] == 3


def test_extra_fields_cannot_overwrite_core_fields() -> None:
    token = request_id_var.set("real-id")
    try:
        record = make_record(request_id="spoofed", level="high", ts=0, logger="fake")
        entry = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)

    assert entry["request_id"] == "real-id"
    assert entry["level"] == "INFO"
    assert entry["ts"] != 0
    assert entry["logger"] == "app.test"
