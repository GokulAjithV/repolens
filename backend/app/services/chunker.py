"""Split source files into chunks with exact line ranges, for embedding and citations."""

import ast
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.services.file_walker import SourceFile

ChunkKind = Literal["function", "class", "module", "window"]

# Only these count as line breaks, the same as Python's own line counting.
# str.splitlines() also splits on form feed and other characters, which would shift line numbers.
_NEWLINE = re.compile(r"\r\n|\r|\n")


@dataclass(frozen=True)
class Chunk:
    id: str  # "<file_path>:<start_line>-<end_line>"
    file_path: str
    language: str
    symbol: str | None  # "func", "Class", "Class.method", or None
    kind: ChunkKind
    start_line: int  # 1-based, inclusive
    end_line: int  # 1-based, inclusive
    text: str

    @property
    def embed_text(self) -> str:
        """Text sent to the embedder: file and symbol prefix help retrieval. Not stored as `text`."""
        header = f"File: {self.file_path}\n"
        if self.symbol:
            header += f"Symbol: {self.symbol}\n"
        return header + self.text


ChunkerFn = Callable[[SourceFile, int, int], list[Chunk]]


def chunk_windows(file: SourceFile, window_lines: int, window_overlap: int) -> list[Chunk]:
    """Fixed windows of `window_lines` lines, each overlapping the previous by `window_overlap`."""
    step = window_lines - window_overlap
    if window_overlap < 0 or step <= 0:
        raise ValueError("window_overlap must be at least 0 and smaller than window_lines")

    lines = _split_lines(file.text)
    if _is_blank(lines):
        return []

    chunks = []
    start = 1
    while True:
        end = min(start + window_lines - 1, len(lines))
        chunks.append(_make_chunk(file, lines, start, end, kind="window", symbol=None))
        if end == len(lines):
            return chunks
        start += step


_FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)


def chunk_python(file: SourceFile, window_lines: int, window_overlap: int) -> list[Chunk]:
    """One chunk per top-level function, per method, per class header, and per block of other
    top-level code. Falls back to line windows if the file doesn't parse."""
    try:
        tree = ast.parse(file.text)
    except (SyntaxError, ValueError):
        return chunk_windows(file, window_lines, window_overlap)

    lines = _split_lines(file.text)
    chunks: list[Chunk] = []
    covered: set[int] = set()  # lines already inside a function or class chunk

    for node in tree.body:
        if isinstance(node, _FUNCTION_NODES):
            chunks.append(_node_chunk(file, lines, node, "function", node.name))
        elif isinstance(node, ast.ClassDef):
            chunks.extend(_class_chunks(file, lines, node))
        else:
            continue
        start, end = _span(node)
        covered.update(range(start, end + 1))

    chunks.extend(_module_chunks(file, lines, covered))
    return sorted(chunks, key=lambda chunk: chunk.start_line)


# Strategy per language. Anything not listed uses line windows.
_CHUNKERS: dict[str, ChunkerFn] = {"python": chunk_python}


def chunk_file(file: SourceFile, window_lines: int, window_overlap: int) -> list[Chunk]:
    chunker = _CHUNKERS.get(file.language, chunk_windows)
    return chunker(file, window_lines, window_overlap)


def _span(node: ast.stmt) -> tuple[int, int]:
    """1-based inclusive (start, end) of a node, starting at its first decorator if any."""
    decorators = getattr(node, "decorator_list", [])
    start = min([node.lineno] + [decorator.lineno for decorator in decorators])
    return start, node.end_lineno or node.lineno


def _node_chunk(
    file: SourceFile, lines: list[str], node: ast.stmt, kind: ChunkKind, symbol: str
) -> Chunk:
    start, end = _span(node)
    return _make_chunk(file, lines, start, end, kind=kind, symbol=symbol)


def _class_chunks(file: SourceFile, lines: list[str], node: ast.ClassDef) -> list[Chunk]:
    """Class header (up to the first method) plus one chunk per method."""
    methods = [child for child in node.body if isinstance(child, _FUNCTION_NODES)]
    start, end = _span(node)
    if methods:
        first_method_start, _ = _span(methods[0])
        end = max(start, first_method_start - 1)
    start, end = _trim_blank_edges(lines, start, end) or (start, start)

    chunks = [_make_chunk(file, lines, start, end, kind="class", symbol=node.name)]
    for method in methods:
        chunks.append(_node_chunk(file, lines, method, "function", f"{node.name}.{method.name}"))
    return chunks


def _module_chunks(file: SourceFile, lines: list[str], covered: set[int]) -> list[Chunk]:
    """One chunk per contiguous block of top-level lines not inside a function or class."""
    free_lines = [n for n in range(1, len(lines) + 1) if n not in covered]
    chunks = []
    for start, end in _consecutive_runs(free_lines):
        trimmed = _trim_blank_edges(lines, start, end)
        if trimmed:
            chunks.append(_make_chunk(file, lines, *trimmed, kind="module", symbol=None))
    return chunks


def _consecutive_runs(numbers: list[int]) -> list[tuple[int, int]]:
    """[1, 2, 3, 7, 8] -> [(1, 3), (7, 8)]"""
    runs: list[tuple[int, int]] = []
    for n in numbers:
        if runs and n == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], n)
        else:
            runs.append((n, n))
    return runs


def _trim_blank_edges(lines: list[str], start: int, end: int) -> tuple[int, int] | None:
    """Move start/end inward past blank lines. None if the range is all blank."""
    while start <= end and not lines[start - 1].strip():
        start += 1
    while end >= start and not lines[end - 1].strip():
        end -= 1
    return (start, end) if start <= end else None


def _split_lines(text: str) -> list[str]:
    lines = _NEWLINE.split(text)
    if lines[-1] == "":  # text ended with a newline (or was empty)
        lines.pop()
    return lines


def _is_blank(lines: list[str]) -> bool:
    return not any(line.strip() for line in lines)


def _make_chunk(
    file: SourceFile,
    lines: list[str],
    start: int,
    end: int,
    kind: ChunkKind,
    symbol: str | None,
) -> Chunk:
    """Build a chunk from 1-based inclusive line numbers."""
    return Chunk(
        id=f"{file.path}:{start}-{end}",
        file_path=file.path,
        language=file.language,
        symbol=symbol,
        kind=kind,
        start_line=start,
        end_line=end,
        text="\n".join(lines[start - 1 : end]),
    )
