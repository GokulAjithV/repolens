from textwrap import dedent

from app.services.chunker import Chunk, chunk_file
from app.services.file_walker import SourceFile

WINDOW = {"window_lines": 60, "window_overlap": 10}


def chunk_py(source: str) -> list[Chunk]:
    text = dedent(source).lstrip("\n")
    file = SourceFile(path="app/score.py", language="python", size=len(text), text=text)
    return chunk_file(file, **WINDOW)


def summary(chunks: list[Chunk]) -> list[tuple[str, str | None, int, int]]:
    return [(c.kind, c.symbol, c.start_line, c.end_line) for c in chunks]


def test_plain_function_is_one_chunk() -> None:
    chunks = chunk_py("""
        def add(a, b):
            return a + b
    """)

    assert summary(chunks) == [("function", "add", 1, 2)]
    assert chunks[0].text == "def add(a, b):\n    return a + b"


def test_decorated_function_starts_at_first_decorator() -> None:
    chunks = chunk_py("""
        import functools

        @functools.cache
        @other
        def fib(n):
            return n
    """)

    assert summary(chunks) == [
        ("module", None, 1, 1),
        ("function", "fib", 3, 6),
    ]


def test_class_gives_header_and_one_chunk_per_method() -> None:
    chunks = chunk_py('''
        class ScoreService:
            """Keeps scores."""
            max_score = 100

            def update(self, run):
                return run

            @staticmethod
            async def reset():
                pass
    ''')

    assert summary(chunks) == [
        ("class", "ScoreService", 1, 3),
        ("function", "ScoreService.update", 5, 6),
        ("function", "ScoreService.reset", 8, 10),
    ]


def test_class_without_methods_is_one_chunk() -> None:
    chunks = chunk_py("""
        @dataclass
        class Point:
            x: int
            y: int
    """)

    assert summary(chunks) == [("class", "Point", 1, 4)]


def test_remaining_top_level_code_becomes_module_blocks() -> None:
    chunks = chunk_py("""
        import os
        import sys

        LIMIT = 5

        async def run():
            pass

        if __name__ == "__main__":
            run()
    """)

    assert summary(chunks) == [
        ("module", None, 1, 4),
        ("function", "run", 6, 7),
        ("module", None, 9, 10),
    ]


def test_nested_function_stays_inside_parent() -> None:
    chunks = chunk_py("""
        def outer():
            def inner():
                pass
            return inner
    """)

    assert summary(chunks) == [("function", "outer", 1, 4)]


def test_syntax_error_falls_back_to_windows() -> None:
    chunks = chunk_py("""
        def broken(:
            pass
    """)

    assert [c.kind for c in chunks] == ["window"]
    assert (chunks[0].start_line, chunks[0].end_line) == (1, 2)


def test_empty_python_file_gives_no_chunks() -> None:
    assert chunk_py("") == []


def test_chunk_text_matches_source_lines_exactly() -> None:
    source = dedent('''
        import os

        class A:
            """Doc."""

            @property
            def name(self):
                return "a"

        def main():
            print(A().name)
    ''').lstrip("\n")
    lines = source.split("\n")

    for chunk in chunk_py(source):
        assert chunk.text == "\n".join(lines[chunk.start_line - 1 : chunk.end_line])


def test_ids_are_unique_and_chunks_ordered_by_line() -> None:
    chunks = chunk_py("""
        import os

        class A:
            x = 1

            def f(self):
                pass

        def g():
            pass
    """)

    assert len({c.id for c in chunks}) == len(chunks)
    assert [c.start_line for c in chunks] == sorted(c.start_line for c in chunks)
    assert chunks[0].id == "app/score.py:1-1"


def test_form_feed_does_not_shift_line_numbers() -> None:
    # Form feed (\x0c) is not a line break for Python. str.splitlines() would treat it as one.
    chunks = chunk_py("x = 1  # page\x0cbreak\ndef f():\n    pass\n")

    assert summary(chunks) == [("module", None, 1, 1), ("function", "f", 2, 3)]
    assert chunks[1].text == "def f():\n    pass"


def test_windows_line_endings_are_handled() -> None:
    chunks = chunk_py("def f():\r\n    pass\r\n")

    assert summary(chunks) == [("function", "f", 1, 2)]
    assert chunks[0].text == "def f():\n    pass"
