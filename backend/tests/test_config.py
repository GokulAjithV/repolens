from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ENV_EXAMPLE = Path(__file__).resolve().parent.parent / ".env.example"


def test_env_example_values_load() -> None:
    settings = Settings(_env_file=ENV_EXAMPLE)

    # Swapped on 2026-12-11: 3.8-flash took 22 s for one word and returned 503; lite took 2 s.
    assert settings.llm_model == "gemini-3.5-flash-lite"
    assert settings.backup_llm_model == "gemini-3.8-flash"
    assert settings.embed_model == "gemini-embedding-2"
    assert settings.max_file_kb == 200
    assert settings.max_files == 2000
    assert settings.top_k == 6
    assert settings.llm_timeout_s == 30
    assert settings.llm_retries == 2
    assert settings.max_download_mb == 50
    assert settings.max_unpacked_mb == 500
    assert settings.github_timeout_s == 60
    assert settings.window_lines == 60
    assert settings.window_overlap == 10
    assert settings.embed_batch_size == 50
    assert settings.embed_dimensions == 768
    assert settings.embed_provider == "local"
    assert settings.local_embed_model == "BAAI/bge-small-en-v1.5"
    assert settings.data_dir == "./data"
    assert settings.llm_temperature == 0.2
    assert settings.max_context_tokens == 6000
    assert settings.max_question_chars == 2000


def test_unknown_embed_provider_is_rejected() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, embed_provider="openai")


def test_app_starts_with_env_example_values() -> None:
    client = TestClient(create_app(Settings(_env_file=ENV_EXAMPLE)))

    assert client.get("/health").status_code == 200


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAX_FILES", "50")
    monkeypatch.setenv("BACKUP_LLM_MODEL", "some-other-model")

    settings = Settings(_env_file=None)

    assert settings.max_files == 50
    assert settings.backup_llm_model == "some-other-model"


def test_api_key_is_hidden_in_repr() -> None:
    settings = Settings(_env_file=None, gemini_api_key="super-secret-key")

    assert "super-secret-key" not in repr(settings)
    assert "super-secret-key" not in str(settings)
    assert settings.gemini_api_key.get_secret_value() == "super-secret-key"
