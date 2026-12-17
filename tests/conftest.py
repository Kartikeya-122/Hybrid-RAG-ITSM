import pytest

from rag.config import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    # _env_file=None: tests must never read a developer's real .env.
    # The Ollama URL points at a closed port, so a test that forgets to inject a
    # fake provider fails loudly instead of silently calling a real local model.
    return Settings(
        _env_file=None,
        cache_dir=tmp_path / "cache",
        budget_usd=1.0,
        ollama_base_url="http://127.0.0.1:9",
    )
