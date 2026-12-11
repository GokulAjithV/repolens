import pytest

from app.services.chunker import Chunk, chunk_file, chunk_windows
from app.services.file_walker import SourceFile

WINDOW = {"window_lines": 60, "window_overlap": 10}


def make_file(text: str, path: str = "notes.txt", language: str = "text") -> SourceFile:
    return SourceFile(path=path, language=language, size=len(text.encode()), text=text)


def numbered_lines(count: int) -> str:
    return "".join(f"line {n}\n" for n in range(1, count + 1))


def ranges(chunks: list[Chunk]) -> list[tuple[int, int]]:
    return [(c.start_line, c.end_line) for c in chunks]


def test_130_lines_give_three_overlapping_windows() -> None:
    chunks = chunk_windows(make_file(numbered_lines(130)), **WINDOW)

    assert ranges(chunks) == [(1, 60), (51, 110), (101, 130)]


def test_window_text_matches_source_lines_exactly() -> None:
    chunks = chunk_windows(make_file(numbered_lines(130)), **WINDOW)

    for chunk in chunks:
        expected = "\n".join(f"line {n}" for n in range(chunk.start_line, chunk.end_line + 1))
        assert chunk.text == expected


@pytest.mark.parametrize(
    ("line_count", "expected"),
    [
        (10, [(1, 10)]),
        (60, [(1, 60)]),
        (61, [(1, 60), (51, 61)]),
    ],
)
def test_window_edges(line_count: int, expected: list[tuple[int, int]]) -> None:
    assert ranges(chunk_windows(make_file(numbered_lines(line_count)), **WINDOW)) == expected


@pytest.mark.parametrize("text", ["", "\n\n  \n"])
def test_empty_or_blank_file_gives_no_chunks(text: str) -> None:
    assert chunk_windows(make_file(text), **WINDOW) == []


def test_window_chunk_fields() -> None:
    [chunk] = chunk_windows(make_file("a\nb\n", path="docs/readme.md", language="markdown"), **WINDOW)

    assert chunk.id == "docs/readme.md:1-2"
    assert chunk.file_path == "docs/readme.md"
    assert chunk.language == "markdown"
    assert chunk.kind == "window"
    assert chunk.symbol is None


def test_only_real_newlines_split_lines() -> None:
    # \r\n and \r are newlines; form feed (\x0c) is not, matching how Python counts lines.
    [chunk] = chunk_windows(make_file("a\r\nb\rc\x0cd\n"), **WINDOW)

    assert (chunk.start_line, chunk.end_line) == (1, 3)
    assert chunk.text == "a\nb\nc\x0cd"


def test_overlap_not_smaller_than_window_raises() -> None:
    with pytest.raises(ValueError):
        chunk_windows(make_file(numbered_lines(5)), window_lines=10, window_overlap=10)


def test_chunk_file_uses_windows_for_non_python() -> None:
    chunks = chunk_file(make_file(numbered_lines(5), path="app.ts", language="typescript"), **WINDOW)

    assert [c.kind for c in chunks] == ["window"]


def test_embed_text_has_file_and_symbol_prefix() -> None:
    chunk = Chunk(
        id="a.py:1-2", file_path="a.py", language="python", symbol="Service.run",
        kind="function", start_line=1, end_line=2, text="def run():\n    pass",
    )

    assert chunk.embed_text == "File: a.py\nSymbol: Service.run\ndef run():\n    pass"


def test_embed_text_without_symbol_skips_symbol_line() -> None:
    chunk = Chunk(
        id="n.txt:1-1", file_path="n.txt", language="text", symbol=None,
        kind="window", start_line=1, end_line=1, text="hello",
    )

    assert chunk.embed_text == "File: n.txt\nhello"
