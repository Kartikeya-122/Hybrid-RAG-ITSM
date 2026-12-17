import pytest

from rag.llm import BudgetExceeded, LLMRequest, LLMRouter
from rag.llm.fake import FakeProvider
from rag.llm.pricing import estimate_cost


def make_router(settings, fake, **kw):
    return LLMRouter(settings, providers={"ollama": fake, "gemini": fake, "anthropic": fake}, **kw)


def test_routes_task_to_configured_model(settings):
    settings.model_judge = "anthropic:claude-haiku-5-5"
    fake = FakeProvider("hi")
    resp = make_router(settings, fake).complete("judge", LLMRequest(prompt="x"))
    assert resp.text == "hi"
    assert fake.calls[0][0] == "claude-haiku-5-5"


def test_identical_request_is_served_from_cache(settings):
    fake = FakeProvider("hi")
    router = make_router(settings, fake)
    first = router.complete("generate", LLMRequest(prompt="same"))
    second = router.complete("generate", LLMRequest(prompt="same"))
    assert len(fake.calls) == 1
    assert not first.cached and second.cached and second.cost_usd == 0.0


def test_different_task_models_do_not_share_cache(settings):
    settings.model_judge = "anthropic:claude-haiku-5-5"
    fake = FakeProvider("hi")
    router = make_router(settings, fake)
    router.complete("generate", LLMRequest(prompt="same"))
    router.complete("judge", LLMRequest(prompt="same"))
    assert len(fake.calls) == 2


def test_tasks_on_the_same_model_share_the_cache(settings):
    # Same model + same request is the same answer, whichever task asked,
    # so the second call is (correctly) free.
    settings.model_judge = settings.model_generate
    fake = FakeProvider("hi")
    router = make_router(settings, fake)
    router.complete("generate", LLMRequest(prompt="same"))
    assert router.complete("judge", LLMRequest(prompt="same")).cached
    assert len(fake.calls) == 1


def test_local_models_cost_nothing(settings):
    # The fake reports tokens; an ollama route must still be priced at $0,
    # not at the pessimistic fallback for unknown model names.
    settings.model_generate = "ollama:qwen2.5:7b"
    router = make_router(settings, FakeProvider("hi"))
    assert router.complete("generate", LLMRequest(prompt="x")).cost_usd == 0.0
    settings.model_generate = "gemini:mystery-model"
    assert router.complete("generate", LLMRequest(prompt="y" * 400)).cost_usd > 0.0


def test_budget_guard_stops_spending(settings):
    settings.budget_usd = 0.0
    fake = FakeProvider("hi")
    with pytest.raises(BudgetExceeded):
        make_router(settings, fake).complete("generate", LLMRequest(prompt="x"))
    assert fake.calls == []


def test_cost_estimate_and_pessimistic_fallback():
    assert estimate_cost("claude-haiku-5-5", 1_000_000, 0) == 1.00
    assert estimate_cost("mystery-model", 1_000_000, 0) == 5.00
