"""Application settings, loaded from environment variables and `.env`."""

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SecretStr keeps the key out of repr() and logs.
    gemini_api_key: SecretStr = SecretStr("")
    llm_model: str = "gemini-3.8-flash"
    backup_llm_model: str = "gemini-3.5-flash-lite"
    embed_model: str = "gemini-embedding-2"

    chroma_dir: str = "./chroma_data"
    data_dir: str = "./data"  # repo maps (and tours): small JSON per repo

    max_file_kb: int = 200
    max_files: int = 2000
    top_k: int = 6
    max_download_mb: int = 50
    max_unpacked_mb: int = 500

    github_timeout_s: float = 60

    window_lines: int = 60
    window_overlap: int = 10

    embed_batch_size: int = 50
    # "local": fastembed on CPU, no limits. "gemini": Gemini API (free tier: 100 chunks/min).
    embed_provider: Literal["local", "gemini"] = "local"
    local_embed_model: str = "BAAI/bge-small-en-v1.5"
    model_cache_dir: str = "./model_cache"
    embed_dimensions: int = 768  # Gemini only; the local model's size is fixed (384)

    llm_timeout_s: float = 30
    llm_retries: int = 2

    log_level: str = "INFO"
