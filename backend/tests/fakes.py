"""In-memory fakes for the client Protocols. Tests inject these instead of GitHub, Gemini, Chroma."""

from pathlib import Path

from app.clients.interfaces import LLMResult, ScoredChunk
from app.core.errors import EmbeddingError, LLMError, RepoNotIndexedError
from app.services.chunker import Chunk


class FakeFetcher:
    """Writes the given files into a fake repo folder instead of downloading."""

    def __init__(self, files: dict[str, str | bytes], error: Exception | None = None) -> None:
        self.files = files
        self.error = error
        self.calls: list[tuple[str, str]] = []
        self.dest: Path | None = None

    async def fetch(self, owner: str, repo: str, dest: Path) -> Path:
        self.calls.append((owner, repo))
        self.dest = dest
        if self.error:
            raise self.error
        root = dest / f"{owner}-{repo}-abc123"
        for rel_path, content in self.files.items():
            path = root / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            data = content.encode() if isinstance(content, str) else content
            path.write_bytes(data)
        return root


class FakeEmbedder:
    """Returns a small made-up vector per text. Records what it was asked to embed."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.batches: list[list[str]] = []

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self.fail:
            raise EmbeddingError("fake embedding failure")
        self.batches.append(texts)
        return [_vector(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return _vector(text)


class FakeStore:
    """One dict per repo: chunk id -> (chunk, vector)."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, tuple[Chunk, list[float]]]] = {}
        self.queries: list[tuple[str, int]] = []

    def reset(self, repo_id: str) -> None:
        self.collections[repo_id] = {}

    def add(self, repo_id: str, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        collection = self.collections.setdefault(repo_id, {})
        for chunk, vector in zip(chunks, vectors, strict=True):
            if chunk.id in collection:
                raise ValueError(f"duplicate chunk id {chunk.id}")
            collection[chunk.id] = (chunk, vector)

    def query(self, repo_id: str, vector: list[float], k: int) -> list[ScoredChunk]:
        """First k chunks in the order they were added, best score first. Raises like Chroma."""
        self.queries.append((repo_id, k))
        if repo_id not in self.collections:
            raise RepoNotIndexedError(f"{repo_id} is not indexed")
        chunks = [chunk for chunk, _ in self.collections[repo_id].values()][:k]
        return [ScoredChunk(chunk=chunk, score=0.9 - 0.1 * i) for i, chunk in enumerate(chunks)]


def _vector(text: str) -> list[float]:
    return [float(len(text)), 1.0, 0.0]


class FakeJsonStore:
    """In-memory JSON documents: (repo_id, name) -> data. Raises like JsonFileStore."""

    def __init__(self) -> None:
        self.documents: dict[tuple[str, str], dict] = {}

    def save(self, repo_id: str, name: str, data: dict) -> None:
        self.documents[(repo_id, name)] = data

    def delete(self, repo_id: str, name: str) -> None:
        self.documents.pop((repo_id, name), None)

    def load(self, repo_id: str, name: str) -> dict:
        if (repo_id, name) not in self.documents:
            raise RepoNotIndexedError(f"{repo_id} has no {name}")
        return self.documents[(repo_id, name)]


class FakeLLM:
    """Returns a fixed reply. Records (system, prompt) of every call."""

    def __init__(self, reply: str = "It is in [1].", fail: bool = False) -> None:
        self.reply = reply
        self.fail = fail
        self.calls: list[tuple[str, str]] = []

    async def generate(self, system: str, prompt: str) -> LLMResult:
        self.calls.append((system, prompt))
        if self.fail:
            raise LLMError("fake LLM failure")
        return LLMResult(text=self.reply, input_tokens=100, output_tokens=20, model="fake-model")
