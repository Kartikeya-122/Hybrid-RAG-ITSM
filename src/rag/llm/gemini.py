from __future__ import annotations

from pydantic import SecretStr

from rag.llm.base import LLMProvider, LLMRequest, LLMResponse


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: SecretStr | None) -> None:
        if api_key is None:
            raise ValueError("GEMINI_API_KEY is not set")
        from google import genai  # imported lazily: keeps tests/startup fast

        self._client = genai.Client(api_key=api_key.get_secret_value())

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=request.system,
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
        )
        resp = self._client.models.generate_content(
            model=model, contents=request.prompt, config=config
        )
        usage = resp.usage_metadata
        return LLMResponse(
            text=resp.text or "",
            model=model,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=(usage.candidates_token_count or 0) if usage else 0,
        )
