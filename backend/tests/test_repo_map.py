from pathlib import PurePosixPath

import pytest

from app.core.errors import RepoNotIndexedError
from app.services.file_walker import DEFAULT_LANGUAGE, LANGUAGE_BY_EXTENSION, SourceFile
from app.services.repo_map import (
    Dependency,
    Endpoint,
    build_repo_map,
    load_repo_map,
    save_repo_map,
)
from tests.fakes import FakeJsonStore


def source(path: str, text: str) -> SourceFile:
    language = LANGUAGE_BY_EXTENSION.get(PurePosixPath(path).suffix, DEFAULT_LANGUAGE)
    return SourceFile(path=path, language=language, size=len(text), text=text)


FASTAPI_APP = '''from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True}
'''

FASTAPI_ROUTER = '''from fastapi import APIRouter

router = APIRouter(prefix="/api/items")


@router.post("")
async def create_item():
    ...


@router.delete("/{item_id}")
async def delete_item(item_id: int):
    ...
'''

FLASK_APP = '''from flask import Blueprint, Flask

app = Flask(__name__)
bp = Blueprint("auth", __name__, url_prefix="/auth")


@app.route("/")
def index():
    return "hi"


@bp.route("/login", methods=["GET", "POST"])
def login():
    return "login"
'''

NOT_ROUTES = '''import functools
import pytest

cache = {}
PATH = "/dynamic"


@pytest.fixture
def client():
    ...


@functools.lru_cache
@app.get(PATH)
def dynamic():
    ...


@cache.get("key")
def not_a_route():
    ...
'''


# ---------- endpoints ----------


def test_fastapi_endpoints_with_method_path_handler_and_line() -> None:
    repo_map = build_repo_map([source("main.py", FASTAPI_APP)])

    assert repo_map.endpoints == [
        Endpoint(method="GET", path="/health", handler="health", file_path="main.py", line=6)
    ]


def test_router_prefix_from_the_same_file_is_added() -> None:
    repo_map = build_repo_map([source("routes/items.py", FASTAPI_ROUTER)])

    assert [(e.method, e.path, e.handler, e.line) for e in repo_map.endpoints] == [
        ("POST", "/api/items", "create_item", 6),
        ("DELETE", "/api/items/{item_id}", "delete_item", 11),
    ]


def test_flask_route_gives_one_endpoint_per_method() -> None:
    repo_map = build_repo_map([source("app.py", FLASK_APP)])

    assert [(e.method, e.path, e.handler) for e in repo_map.endpoints] == [
        ("GET", "/", "index"),
        ("GET", "/auth/login", "login"),
        ("POST", "/auth/login", "login"),
    ]


def test_other_decorators_and_non_literal_paths_are_ignored() -> None:
    repo_map = build_repo_map([source("misc.py", NOT_ROUTES)])

    assert repo_map.endpoints == []


def test_python_file_that_does_not_parse_is_skipped() -> None:
    files = [source("broken.py", "def oops(:\n"), source("main.py", FASTAPI_APP)]

    repo_map = build_repo_map(files)

    assert [e.handler for e in repo_map.endpoints] == ["health"]


# ---------- dependencies ----------


def test_requirements_txt() -> None:
    text = (
        "# web\n"
        "fastapi>=0.110\n"
        "\n"
        "uvicorn[standard]==0.29.0 ; python_version > '3.8'\n"
        "requests  # http\n"
        "-r dev.txt\n"
        "-e .\n"
    )

    repo_map = build_repo_map([source("backend/requirements.txt", text)])

    assert repo_map.dependencies == [
        Dependency(name="fastapi", version_spec=">=0.110", source_file="backend/requirements.txt"),
        Dependency(name="uvicorn", version_spec="==0.29.0",
                   source_file="backend/requirements.txt"),
        Dependency(name="requests", version_spec="", source_file="backend/requirements.txt"),
    ]


def test_pyproject_project_dependencies() -> None:
    text = '[project]\nname = "x"\ndependencies = ["httpx>=0.27", "pydantic"]\n'

    repo_map = build_repo_map([source("pyproject.toml", text)])

    assert [(d.name, d.version_spec) for d in repo_map.dependencies] == [
        ("httpx", ">=0.27"),
        ("pydantic", ""),
    ]


def test_package_json_dependencies_and_dev_dependencies() -> None:
    text = '{"dependencies": {"react": "^18.2.0"}, "devDependencies": {"vite": "^5.0.0"}}'

    repo_map = build_repo_map([source("frontend/package.json", text)])

    assert repo_map.dependencies == [
        Dependency(name="react", version_spec="^18.2.0", source_file="frontend/package.json"),
        Dependency(name="vite", version_spec="^5.0.0", source_file="frontend/package.json"),
    ]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("pyproject.toml", "this is [not toml"),
        ("pyproject.toml", '[tool.ruff]\nline-length = 100\n'),  # no [project] section
        ("package.json", "{not json"),
        ("package.json", '["a", "list"]'),
    ],
)
def test_broken_or_unusual_dependency_files_give_no_dependencies(path: str, text: str) -> None:
    assert build_repo_map([source(path, text)]).dependencies == []


# ---------- file tree, entry points, empty repo ----------


def test_file_tree_is_every_path_sorted() -> None:
    files = [source("b.py", "x = 1\n"), source("a/c.md", "# c\n")]

    assert build_repo_map(files).file_tree == ["a/c.md", "b.py"]


def test_entry_points_by_name_or_main_guard() -> None:
    files = [
        source("backend/app/main.py", "x = 1\n"),
        source("web/src/index.ts", "export {}\n"),
        source("scripts/run.py", 'def go():\n    ...\n\nif __name__ == "__main__":\n    go()\n'),
        source("utils.py", "def helper():\n    ...\n"),
    ]

    assert build_repo_map(files).entry_points == [
        "backend/app/main.py",
        "scripts/run.py",
        "web/src/index.ts",
    ]


def test_empty_repo_gives_empty_lists() -> None:
    repo_map = build_repo_map([])

    assert (repo_map.dependencies, repo_map.endpoints, repo_map.file_tree,
            repo_map.entry_points) == ([], [], [], [])


# ---------- save / load ----------


def test_save_then_load_gives_the_same_map() -> None:
    store = FakeJsonStore()
    repo_map = build_repo_map([source("main.py", FASTAPI_APP),
                               source("requirements.txt", "fastapi\n")])

    save_repo_map(store, "owner__repo", repo_map)

    assert load_repo_map(store, "owner__repo") == repo_map


def test_loading_an_unknown_repo_raises_not_indexed() -> None:
    with pytest.raises(RepoNotIndexedError):
        load_repo_map(FakeJsonStore(), "nobody__nothing")
