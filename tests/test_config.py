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
    # Local-first: every task runs on Ollama by default, and the checker is a
    # different model family from the writer.
    assert settings.model_for("generate") == ModelRef(provider="ollama", model="qwen2.5:7b")
    assert settings.model_for("verify") == ModelRef(provider="ollama", model="llama3.1:8b")
    assert settings.model_for("judge").model != settings.model_for("generate").model


def test_model_names_may_contain_colons():
    # Ollama tags look like 'qwen2.5:7b'; only the first colon separates the provider.
    ref = ModelRef.parse("ollama:qwen2.5:7b")
    assert (ref.provider, ref.model) == ("ollama", "qwen2.5:7b")


def test_routing_can_point_a_task_at_another_provider():
    s = Settings(_env_file=None, model_verify="anthropic:claude-haiku-5-5")
    assert s.model_for("verify").provider == "anthropic"


def test_secrets_are_masked(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret")
    s = Settings(_env_file=None)
    assert "super-secret" not in repr(s)
    assert s.gemini_api_key.get_secret_value() == "super-secret"


def test_load_cached_prefers_local_files_and_falls_back_to_download():
    from rag.hf import load_cached

    calls = []

    class Model:
        def __init__(self, name, local_files_only=False, **kw):
            calls.append(local_files_only)
            if local_files_only and name == "not-downloaded":
                raise OSError("not in cache")

    load_cached(Model, "cached")
    assert calls == [True]  # no network when the files are already there
    calls.clear()
    load_cached(Model, "not-downloaded", max_length=512)
    assert calls == [True, False]  # one local try, then a download


def test_blank_secrets_mean_unset(monkeypatch):
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "  ")
    s = Settings(_env_file=None)
    assert s.api_key is None and s.anthropic_api_key is None
