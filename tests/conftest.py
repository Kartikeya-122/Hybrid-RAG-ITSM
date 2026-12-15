import pytest

from rag.config import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    # _env_file=None: tests must never read a developer's real .env
    return Settings(_env_file=None, cache_dir=tmp_path / "cache", budget_usd=1.0)
