"""Split source files into chunks with exact line ranges, for embedding and citations."""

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


# Strategy per language. Anything not listed uses line windows.
_CHUNKERS: dict[str, ChunkerFn] = {}


def chunk_file(file: SourceFile, window_lines: int, window_overlap: int) -> list[Chunk]:
    chunker = _CHUNKERS.get(file.language, chunk_windows)
    return chunker(file, window_lines, window_overlap)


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
