import pytest

from app.services.router import Route, route

QUESTIONS = [
    # endpoints: topic word AND a listing word
    ("List all API endpoints", Route.ENDPOINTS),
    ("what are the routes?", Route.ENDPOINTS),
    ("Which endpoints does the app expose?", Route.ENDPOINTS),
    ("How many endpoints are there?", Route.ENDPOINTS),
    ("Show me every API", Route.ENDPOINTS),
    ("LIST ALL ENDPOINTS", Route.ENDPOINTS),
    # dependencies: topic word AND a listing/usage word
    ("What libraries does this use?", Route.DEPENDENCIES),
    ("List the dependencies", Route.DEPENDENCIES),
    ("Which packages are installed?", Route.DEPENDENCIES),
    ("what are the requirements", Route.DEPENDENCIES),
    # structure
    ("Give me an overview of the project", Route.STRUCTURE),
    ("What is the folder structure?", Route.STRUCTURE),
    ("Where do I start?", Route.STRUCTURE),
    ("Explain the project layout", Route.STRUCTURE),
    # search: everything else
    ("Where is the score updated?", Route.SEARCH),
    ("How does the /login endpoint validate tokens?", Route.SEARCH),  # topic, no listing word
    ("How does the payment library retry failed calls?", Route.SEARCH),  # topic, no listing word
    ("Is there rapid scoring?", Route.SEARCH),  # "api" inside "rapid" is not a match
    ("Explain the routing logic for deliveries", Route.SEARCH),  # "routing" is not "route"
    ("", Route.SEARCH),
]


@pytest.mark.parametrize(("question", "expected"), QUESTIONS)
def test_route(question: str, expected: Route) -> None:
    assert route(question) == expected


def test_route_value_is_the_plain_string_the_api_returns() -> None:
    assert route("List all API endpoints") == "endpoints"


def test_route_is_logged_without_the_question(captured_logs) -> None:
    route("What libraries does this use? secret-token-123")

    [entry] = [e for e in captured_logs.entries() if e["msg"] == "question routed"]
    assert entry["route"] == "dependencies"
    assert "secret-token-123" not in str(entry)
