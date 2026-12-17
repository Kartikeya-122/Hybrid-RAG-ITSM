"""OllamaProvider against a fake HTTP transport: no server or GPU needed."""

import json

import httpx
import pytest

from rag.llm import LLMError, LLMRequest
from rag.llm.ollama import OllamaProvider


def provider_with(handler) -> OllamaProvider:
    return OllamaProvider(transport=httpx.MockTransport(handler), num_ctx=4096)


def test_sends_chat_request_and_parses_reply():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"message": {"content": "Hello [1]"}, "prompt_eval_count": 12, "eval_count": 3},
        )

    resp = provider_with(handler).complete(
        "qwen2.5:7b", LLMRequest(prompt="hi", system="rules", max_tokens=50)
    )
    body = seen["body"]
    assert seen["path"] == "/api/chat"
    assert body["model"] == "qwen2.5:7b" and body["stream"] is False
    assert body["messages"] == [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "hi"},
    ]
    assert body["options"]["num_predict"] == 50
    assert body["options"]["num_ctx"] == 4096
    assert body["options"]["temperature"] == 0.0
    assert "format" not in body  # plain text unless JSON mode is asked for
    assert (resp.text, resp.input_tokens, resp.output_tokens) == ("Hello [1]", 12, 3)
    assert resp.cost_usd == 0.0


def test_json_mode_sets_format():
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["format"] == "json"
        return httpx.Response(200, json={"message": {"content": "{}"}})

    provider_with(handler).complete("m", LLMRequest(prompt="x", json_mode=True))


def test_missing_model_gives_a_helpful_error():
    handler = lambda r: httpx.Response(404, json={"error": "model not found"})  # noqa: E731
    with pytest.raises(LLMError, match="ollama pull m"):
        provider_with(handler).complete("m", LLMRequest(prompt="x"))


def test_server_down_is_an_llm_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError, match="ollama serve"):
        provider_with(handler).complete("m", LLMRequest(prompt="x"))


def test_server_error_is_an_llm_error():
    handler = lambda r: httpx.Response(500, text="out of memory")  # noqa: E731
    with pytest.raises(LLMError, match="HTTP 500"):
        provider_with(handler).complete("m", LLMRequest(prompt="x"))
