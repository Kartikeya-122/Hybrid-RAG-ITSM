"""Deterministic stand-in used by tests so they never hit a paid API."""

from __future__ import annotations

from collections.abc import Callable

from rag.llm.base import LLMProvider, LLMRequest, LLMResponse


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self, reply: str | Callable[[LLMRequest], str] = "fake answer") -> None:
        self._reply = reply
        self.calls: list[tuple[str, LLMRequest]] = []

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        self.calls.append((model, request))
        text = self._reply(request) if callable(self._reply) else self._reply
        # Rough 4-chars-per-token estimate is enough for budget tests.
        return LLMResponse(
            text=text,
            model=model,
            input_tokens=len(request.prompt) // 4,
            output_tokens=len(text) // 4,
        )
