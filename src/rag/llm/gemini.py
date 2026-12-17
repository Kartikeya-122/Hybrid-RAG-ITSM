from __future__ import annotations

from pydantic import SecretStr

from rag.llm.base import LLMError, LLMProvider, LLMRequest, LLMResponse


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(
        self, api_key: SecretStr | None, timeout_s: float = 90.0, max_attempts: int = 3
    ) -> None:
        if api_key is None:
            raise ValueError("GEMINI_API_KEY is not set")
        from google import genai  # imported lazily: keeps tests/startup fast
        from google.genai import types

        # Bounded: each attempt times out, and only transient statuses are retried.
        http = types.HttpOptions(
            timeout=int(timeout_s * 1000),
            retry_options=types.HttpRetryOptions(
                attempts=max_attempts,
                initial_delay=2.0,
                max_delay=20.0,
                http_status_codes=[429, 500, 502, 503, 504],
            ),
        )
        self._client = genai.Client(api_key=api_key.get_secret_value(), http_options=http)

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=request.system,
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
            response_mime_type="application/json" if request.json_mode else None,
        )
        try:  # the SDK already retries transient errors; this catches the final failure
            resp = self._client.models.generate_content(
                model=model, contents=request.prompt, config=config
            )
        except Exception as e:  # noqa: BLE001 - deliberately broad: normalise every SDK error
            raise LLMError(f"gemini:{model} failed: {type(e).__name__}: {e}") from e
        usage = resp.usage_metadata
        # Gemini 2.5 models "think" before answering. Those thought tokens are
        # billed at the output price, so they must count towards the budget.
        out = 0
        if usage:
            out = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        return LLMResponse(
            text=resp.text or "",  # None when the reply was cut off or blocked
            model=model,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=out,
        )
