# Decisions

One entry per decision. **Write the "Why" and "Trade-off" lines in your own words** — the README is built from this file.

Format:
```
## D-<n>: <decision>
- Options: <what I considered>
- Chosen: <what I picked>
- Why: <1–2 lines, my words>
- Trade-off: <what I give up>
```

## D-1: Which assignment option
- Options: Chat with docs · Code documentation assistant · Meeting intelligence · Career assistant
- Chosen: Code documentation assistant
- Why:
- Trade-off:

## D-2: Repo layout
- Options: One repo (backend/ + frontend/) · Two repos
- Chosen: One repo
- Why:
- Trade-off:

## D-3: Chunking for code
- Options: Fixed-size character chunks (what I used in Sentri) · AST chunks per function/class · tree-sitter for all languages
- Chosen: Python `ast` for .py files (function, method, class header, contiguous module blocks), 60-line windows with 10-line overlap for other files
- Why:
- Trade-off:

## D-4: Aggregate questions ("list all endpoints")
- Options: Plain top-k vector search · Bigger k · A repo map built at ingest + a router
- Chosen: Repo map + router
- Why:
- Trade-off:

## D-5: Router logic
- Options: LLM classifier · Keyword rules
- Chosen: Keyword rules
- Why:
- Trade-off:

## D-6: Orchestration framework
- Options: LangChain · LangGraph (used in Sentri) · Plain Python
- Chosen: Plain Python
- Why:
- Trade-off:

## D-7: LLM and embeddings
- Options: Gemini · OpenAI · Local embedding model (fastembed `bge-small`, used in Sentri)
- Chosen: LLM: Gemini `gemini-3.8-flash`, backup `gemini-3.5-flash-lite` on quota errors. Embeddings: local fastembed `BAAI/bge-small-en-v1.5` by default (`EMBED_PROVIDER=local`); `gemini-embedding-2` selectable. Switched after measuring the free tier: 100 embed requests/min, each chunk = 1 request. No embedding fallback: query and chunks must use the same model
- Why:
- Trade-off:

## D-8: Vector store
- Options: Chroma (embedded) · pgvector · OpenSearch · Pinecone · Free-tier cloud vector DB (Qdrant Cloud, Pinecone, Chroma Cloud, Supabase pgvector)
- Chosen: Chroma embedded, one collection per repo. Cloud stays a one-file swap behind the `VectorStore` Protocol
- Why:
- Trade-off:

## D-9: What I reused from Sentri
- Reused: zipball download + file walker, chat UI base
- Rewritten: chunking, retrieval flow, tests
- Why:

## D-10: Deployment
- Options: Deploy to Render/VM · Local Docker only
- Chosen: Both: deploy the Docker image to a free host (host TBD) for reviewers, plus `docker compose up` locally
- Why:

## D-11: Sync or async GitHub download
- Options: Sync httpx in a plain `def` route (worker thread) · Async httpx
- Chosen: Async download; CPU and disk work (unzip, walk, chunk) runs in a worker thread
- Why:
- Trade-off:

## D-12: Module-level code chunks
- Options: One module chunk with gaps (original spec) · One chunk per contiguous block
- Chosen: One chunk per contiguous block
- Why:
- Trade-off:
