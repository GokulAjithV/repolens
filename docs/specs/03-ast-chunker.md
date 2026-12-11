# [backend] AST chunker with line-window fallback

**Covers:** FR-3, FR-4, FR-5 · **Priority:** must · **Depends on:** #2

## Goal
Split code at meaningful boundaries so a function is never cut in half, and every chunk knows exactly where it lives.

## Spec
- `services/chunker.py`: `chunk_file(file: SourceFile) -> list[Chunk]`.
- `Chunk`: `id`, `file_path`, `language`, `symbol` (e.g. `ScoreService.update_score`, or `None`), `kind` (`function` | `class` | `module` | `window`), `start_line`, `end_line`, `text`.
- Python (via `ast`):
  - One chunk per top-level function and per method (symbol = `Class.method`), including decorators and docstring.
  - One chunk per class header: signature + docstring + class-level assignments (not the method bodies).
  - One `module` chunk for remaining top-level code (imports, constants, `if __name__ == "__main__"`).
  - If the file has a `SyntaxError`, fall back to line windows.
- Other files: line windows of 60 lines with 10 lines overlap (configurable).
- Chunk `id` is stable: `<file_path>:<start_line>-<end_line>`.
- Text sent for embedding is prefixed with `File: <path>\nSymbol: <symbol>\n` (stored separately from the raw text).

## Acceptance criteria
- [ ] A function with a decorator is one chunk, starting at the decorator line
- [ ] Methods are chunked with `Class.method` symbols
- [ ] Line numbers match the source file exactly (1-based, inclusive)
- [ ] Broken Python falls back to windows instead of crashing
- [ ] Non-Python files produce overlapping windows with correct line ranges

## Tests
- Small inline Python sources covering: function, decorated function, class with methods, module code, syntax error
- Window chunking on a 130-line text

## Out of scope
tree-sitter / AST for other languages (README "with more time").
