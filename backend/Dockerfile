# RepoLens backend: FastAPI + Chroma + the local fastembed model.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first: Docker reuses this layer until the lock file changes.
COPY requirements.lock.txt .
RUN pip install -r requirements.lock.txt

# Non-root user. /data is where the named volume mounts (Chroma vectors + repo maps).
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data /app/model_cache \
    && chown app:app /data /app/model_cache
USER app

ENV MODEL_CACHE_DIR=/app/model_cache \
    CHROMA_DIR=/data/chroma \
    DATA_DIR=/data/maps

# Bake the embedding model into the image, so the first ingest doesn't download ~70 MB.
# Must match LOCAL_EMBED_MODEL (default in app/core/config.py).
ARG LOCAL_EMBED_MODEL=BAAI/bge-small-en-v1.5
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='${LOCAL_EMBED_MODEL}', cache_dir='/app/model_cache')"

COPY --chown=app:app app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
