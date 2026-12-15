import pytest

from rag.config import ModelRef, Settings


def test_model_ref_parse():
    ref = ModelRef.parse("gemini:gemini-2.5-flash")
    assert (ref.provider, ref.model) == ("gemini", "gemini-2.5-flash")
    assert str(ref) == "gemini:gemini-2.5-flash"


@pytest.mark.parametrize("bad", ["gemini", "gemini:", "openai:gpt", ""])
def test_model_ref_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        ModelRef.parse(bad)


def test_settings_validates_model_refs():
    with pytest.raises(ValueError):
        Settings(_env_file=None, model_generate="nonsense")


def test_task_routing_defaults(settings):
    assert settings.model_for("generate").provider == "gemini"
    assert settings.model_for("judge").provider == "anthropic"


def test_secrets_are_masked(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret")
    s = Settings(_env_file=None)
    assert "super-secret" not in repr(s)
    assert s.gemini_api_key.get_secret_value() == "super-secret"
