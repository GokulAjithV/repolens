"""Repo map: facts read once at ingest, so "list all X" questions get complete answers.

Top-k search returns only a few chunks; endpoints, dependencies and the file tree are
extracted here in full instead.
"""

import ast
import json
import re
import tomllib
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath

from app.clients.interfaces import JsonStore
from app.services.file_walker import SourceFile

_DOCUMENT_NAME = "repo_map"
_ROUTE_METHODS = frozenset({"get", "post", "put", "patch", "delete"})
_ENTRY_POINT_NAMES = frozenset(
    {"main.py", "app.py", "manage.py", "server.py", "index.ts", "index.js"}
)
_MAIN_GUARD = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']\s*:""", re.MULTILINE)
# "name[extras] <version spec> ; marker": group 1 = name, group 2 = version spec.
_REQUIREMENT = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*([^;]*)")


@dataclass(frozen=True)
class Dependency:
    name: str
    version_spec: str  # "" when not pinned
    source_file: str


@dataclass(frozen=True)
class Endpoint:
    method: str  # "GET", "POST", ...
    path: str  # includes a router prefix set in the same file
    handler: str
    file_path: str
    line: int  # line of the route decorator


@dataclass(frozen=True)
class RepoMap:
    dependencies: list[Dependency]
    endpoints: list[Endpoint]
    file_tree: list[str]
    entry_points: list[str]


def build_repo_map(files: list[SourceFile]) -> RepoMap:
    files = sorted(files, key=lambda file: file.path)
    dependencies: list[Dependency] = []
    endpoints: list[Endpoint] = []
    for file in files:
        dependencies.extend(_dependencies(file))
        if file.language == "python":
            endpoints.extend(_endpoints(file))
    return RepoMap(
        dependencies=dependencies,
        endpoints=endpoints,
        file_tree=[file.path for file in files],
        entry_points=[file.path for file in files if _is_entry_point(file)],
    )


def save_repo_map(store: JsonStore, repo_id: str, repo_map: RepoMap) -> None:
    store.save(repo_id, _DOCUMENT_NAME, asdict(repo_map))


def load_repo_map(store: JsonStore, repo_id: str) -> RepoMap:
    data = store.load(repo_id, _DOCUMENT_NAME)
    return RepoMap(
        dependencies=[Dependency(**item) for item in data["dependencies"]],
        endpoints=[Endpoint(**item) for item in data["endpoints"]],
        file_tree=data["file_tree"],
        entry_points=data["entry_points"],
    )


# ---------- dependencies ----------


def _dependencies(file: SourceFile) -> list[Dependency]:
    parse = _DEPENDENCY_PARSERS.get(PurePosixPath(file.path).name)
    if parse is None:
        return []
    return [
        Dependency(name=name, version_spec=spec, source_file=file.path)
        for name, spec in parse(file.text)
    ]


def _parse_requirements_txt(text: str) -> list[tuple[str, str]]:
    pairs = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        # "-r other.txt", "-e .", "--index-url ..." are options, not packages.
        if line and not line.startswith("-"):
            pairs.extend(_parse_requirement(line))
    return pairs


def _parse_pyproject_toml(text: str) -> list[tuple[str, str]]:
    try:
        project = tomllib.loads(text).get("project", {})
    except tomllib.TOMLDecodeError:
        return []
    specs = project.get("dependencies", []) if isinstance(project, dict) else []
    pairs = []
    for spec in specs:
        if isinstance(spec, str):
            pairs.extend(_parse_requirement(spec))
    return pairs


def _parse_package_json(text: str) -> list[tuple[str, str]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, dict):
        return []
    pairs = []
    for section in ("dependencies", "devDependencies"):
        packages = data.get(section)
        if isinstance(packages, dict):
            pairs.extend((name, str(version)) for name, version in packages.items())
    return pairs


def _parse_requirement(spec: str) -> list[tuple[str, str]]:
    """One PEP 508 string -> [(name, version spec)], or [] if it isn't one."""
    match = _REQUIREMENT.match(spec)
    if match is None:
        return []
    return [(match[1], match[2].strip())]


# Strategy per dependency file, picked by file name (at any depth, e.g. backend/requirements.txt).
_DEPENDENCY_PARSERS: dict[str, Callable[[str], list[tuple[str, str]]]] = {
    "requirements.txt": _parse_requirements_txt,
    "pyproject.toml": _parse_pyproject_toml,
    "package.json": _parse_package_json,
}


# ---------- endpoints ----------


def _endpoints(file: SourceFile) -> list[Endpoint]:
    try:
        tree = ast.parse(file.text)
    except (SyntaxError, ValueError):  # ValueError: null bytes in the source
        return []
    prefixes = _router_prefixes(tree)
    endpoints = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for decorator in node.decorator_list:
            for method, path in _routes(decorator, prefixes):
                endpoints.append(
                    Endpoint(method=method, path=path, handler=node.name,
                             file_path=file.path, line=decorator.lineno)
                )
    return sorted(endpoints, key=lambda endpoint: endpoint.line)


def _router_prefixes(tree: ast.Module) -> dict[str, str]:
    """`router = APIRouter(prefix="/api")` or `bp = Blueprint(..., url_prefix="/x")` at module level."""
    prefixes = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)):
            continue
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        for keyword in node.value.keywords:
            if keyword.arg in ("prefix", "url_prefix") and _is_str(keyword.value):
                prefixes[node.targets[0].id] = keyword.value.value
    return prefixes


def _routes(decorator: ast.expr, prefixes: dict[str, str]) -> list[tuple[str, str]]:
    """[(method, full path)] for a route decorator like `@app.get("/x")`; [] for anything else."""
    if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)):
        return []
    path = _route_path(decorator)
    if path is None:
        return []
    action = decorator.func.attr
    if action in _ROUTE_METHODS:
        methods = [action.upper()]
    elif action == "route":
        methods = _flask_methods(decorator)
    else:
        return []
    owner = decorator.func.value
    prefix = prefixes.get(owner.id, "") if isinstance(owner, ast.Name) else ""
    return [(method, prefix + path) for method in methods]


def _route_path(call: ast.Call) -> str | None:
    """The literal path argument, if it looks like a URL path ("/x" or "" under a prefix)."""
    candidates = call.args[:1] + [kw.value for kw in call.keywords if kw.arg in ("path", "rule")]
    for value in candidates:
        if _is_str(value) and (value.value == "" or value.value.startswith("/")):
            return value.value
    return None


def _flask_methods(call: ast.Call) -> list[str]:
    for keyword in call.keywords:
        if keyword.arg == "methods" and isinstance(keyword.value, ast.List | ast.Tuple):
            return [item.value.upper() for item in keyword.value.elts if _is_str(item)]
    return ["GET"]  # Flask's default


def _is_str(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


# ---------- entry points ----------


def _is_entry_point(file: SourceFile) -> bool:
    if PurePosixPath(file.path).name in _ENTRY_POINT_NAMES:
        return True
    return file.language == "python" and _MAIN_GUARD.search(file.text) is not None
