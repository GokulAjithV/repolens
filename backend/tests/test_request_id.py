import re

import pytest
from fastapi.testclient import TestClient

from app.core.middleware import REQUEST_ID_HEADER

GENERATED_ID = re.compile(r"[0-9a-f]{32}")


def test_request_id_generated_when_missing(client: TestClient) -> None:
    response = client.get("/health")

    assert GENERATED_ID.fullmatch(response.headers[REQUEST_ID_HEADER])


def test_request_id_echoed_when_provided(client: TestClient) -> None:
    response = client.get("/health", headers={REQUEST_ID_HEADER: "abc-123"})

    assert response.headers[REQUEST_ID_HEADER] == "abc-123"


@pytest.mark.parametrize(
    "bad_id",
    ["has space", "new\\nline", "<script>", "x" * 65],
)
def test_invalid_request_id_is_replaced(client: TestClient, bad_id: str) -> None:
    response = client.get("/health", headers={REQUEST_ID_HEADER: bad_id})

    returned = response.headers[REQUEST_ID_HEADER]
    assert returned != bad_id
    assert GENERATED_ID.fullmatch(returned)


def test_each_request_gets_its_own_id(client: TestClient) -> None:
    first = client.get("/health").headers[REQUEST_ID_HEADER]
    second = client.get("/health").headers[REQUEST_ID_HEADER]

    assert first != second


def test_log_lines_carry_the_response_request_id(client: TestClient, captured_logs) -> None:
    response = client.get("/health", headers={REQUEST_ID_HEADER: "trace-42"})

    entries = captured_logs.entries()
    assert entries, "expected at least one log line for the request"
    assert all(entry["request_id"] == response.headers[REQUEST_ID_HEADER] for entry in entries)


def test_request_log_line_has_request_details(client: TestClient, captured_logs) -> None:
    client.get("/health")

    entry = next(e for e in captured_logs.entries() if e["msg"] == "request completed")
    assert entry["method"] == "GET"
    assert entry["path"] == "/health"
    assert entry["status"] == 200
    assert isinstance(entry["duration_ms"], float)
