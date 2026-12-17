"""Adapter for a local Ollama server (https://ollama.com): models run on this machine.

Why local: no per-token cost, no vendor outages or model retirements, and no
document text leaves the machine. Ollama exposes a small HTTP API on
localhost:11434; we call /api/chat directly with httpx instead of adding an SDK.
"""

from __future__ import annotations

import httpx

from rag.llm.base import LLMError, LLMProvider, LLMRequest, LLMResponse


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout_s: float = 300.0,
        num_ctx: int = 8192,
        keep_alive: str = "10m",
        transport: httpx.BaseTransport | None = None,  # tests inject a fake transport
    ) -> None:
        self._num_ctx = num_ctx
        self._keep_alive = keep_alive
        # One generous timeout, no retries: a local server is either up or not,
        # and the first call after a model swap includes loading it into the GPU.
        self._client = httpx.Client(base_url=base_url, timeout=timeout_s, transport=transport)

    def complete(self, model: str, request: LLMRequest) -> LLMResponse:
        messages = []
        if request.system:
            messages.append({"role": "system", "content": request.system})
        messages.append({"role": "user", "content": request.prompt})
        body: dict = {
            "model": model,
            "messages": messages,
            "stream": False,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
                # Ollama's default context window is small; a prompt longer than it is
                # silently truncated from the start, which would cut off our rules.
                "num_ctx": self._num_ctx,
                "seed": 0,  # with temperature 0, makes eval runs repeatable
            },
        }
        if request.json_mode:
            body["format"] = "json"  # constrained decoding: output is valid JSON

        try:
            r = self._client.post("/api/chat", json=body)
        except httpx.HTTPError as e:
            raise LLMError(
                f"ollama:{model} failed: {type(e).__name__}: {e} (is `ollama serve` running?)"
            ) from e
        if r.status_code == 404:
            raise LLMError(f"ollama:{model} not found - run `ollama pull {model}`")
        if r.status_code != 200:
            raise LLMError(f"ollama:{model} failed: HTTP {r.status_code}: {r.text[:200]}")

        data = r.json()
        return LLMResponse(
            text=data.get("message", {}).get("content", ""),
            model=model,
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            cost_usd=0.0,
        )
