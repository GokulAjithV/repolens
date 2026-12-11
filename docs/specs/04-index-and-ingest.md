# [backend] Embed, store in Chroma, and POST /ingest

**Covers:** FR-6, NFR-2, NFR-7 · **Priority:** must · **Depends on:** #3

## Goal
One call turns a repo URL into a searchable index.

## Spec
- `clients/interfaces.py`: `Protocol`s — `Embedder.embed(texts) -> list[vector]`, `VectorStore.reset(repo_id)`, `.add(repo_id, chunks, vectors)`, `.query(repo_id, vector, k) -> list[ScoredChunk]`, `LLM.generate(system, prompt) -> LLMResult(text, input_tokens, output_tokens)`.
- `clients/gemini.py`: Gemini embedder + LLM; timeout + retry with backoff from settings.
- `clients/chroma_store.py`: persistent Chroma; one collection per repo (`repo_id` = `owner__repo`); metadata = chunk fields.
- `services/ingest.py`: fetch → walk → chunk → embed in batches → reset collection → add. Returns stats: files, chunks, skipped, seconds.
- `POST /api/ingest` body `{"repo_url": str}` → `{"repo_id", "files", "chunks", "skipped", "seconds"}`.
- Errors: bad URL → 422; repo not found → 404; too large → 413; LLM/embedding failure → 502 with a clear message.

## Acceptance criteria
- [ ] Ingesting the same repo twice leaves one clean collection (no duplicates)
- [ ] Response returns correct counts
- [ ] Each error case returns the right status and message
- [ ] Log line per ingest with repo_id, counts and duration

## Tests
- Ingest service with fake fetcher, fake embedder and in-memory fake store
- API test for success and each error status

## Out of scope
Background jobs / progress streaming (ingest is synchronous for now).
