from __future__ import annotations

from pydantic import SecretStr

from rag.llm.base import LLMProvider, LLMRequest, LLMResponse


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: SecretStr | None) -> None:
        if api_key is None:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key.get_secret_value())

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        kwargs: dict = {}
        if request.system:
            kwargs["system"] = request.system
        msg = self._client.messages.create(
            model=model,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            messages=[{"role": "user", "content": request.prompt}],
            **kwargs,
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        return LLMResponse(
            text=text,
            model=model,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
        )
