"""Task routing + disk cache + budget guard, wrapped around the providers."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from rag.config import ModelRef, Settings, Task
from rag.llm.base import LLMProvider, LLMRequest, LLMResponse
from rag.llm.pricing import estimate_cost

log = logging.getLogger(__name__)


class BudgetExceeded(RuntimeError):
    pass


class LLMRouter:
    """Callers say *what* they need (a task); the router decides *which* model.

    It also caches responses on disk (identical request => free re-run, which
    makes evals cheap and repeatable) and refuses to spend past the budget.
    """

    def __init__(
        self,
        settings: Settings,
        providers: dict[str, LLMProvider] | None = None,
        use_cache: bool = True,
    ) -> None:
        self._settings = settings
        self._providers = providers if providers is not None else {}
        self._cache_dir: Path | None = settings.cache_dir if use_cache else None
        self.spent_usd = 0.0

    def _provider(self, name: str) -> LLMProvider:
        if name not in self._providers:  # build real providers lazily, only when needed
            if name == "ollama":
                from rag.llm.ollama import OllamaProvider

                s = self._settings
                self._providers[name] = OllamaProvider(
                    s.ollama_base_url, s.ollama_timeout_s, s.ollama_num_ctx
                )
            elif name == "gemini":
                from rag.llm.gemini import GeminiProvider

                s = self._settings
                self._providers[name] = GeminiProvider(
                    s.gemini_api_key, s.llm_timeout_s, s.llm_max_attempts
                )
            elif name == "anthropic":
                from rag.llm.anthropic import AnthropicProvider

                self._providers[name] = AnthropicProvider(self._settings.anthropic_api_key)
            else:
                raise KeyError(f"Unknown provider {name!r}")
        return self._providers[name]

    def _cache_path(self, ref: ModelRef, request: LLMRequest) -> Path | None:
        if self._cache_dir is None:
            return None
        key = hashlib.sha256(f"{ref}|{request.model_dump_json()}".encode()).hexdigest()
        return self._cache_dir / f"{key}.json"

    def complete(self, task: Task, request: LLMRequest) -> LLMResponse:
        ref = self._settings.model_for(task)
        path = self._cache_path(ref, request)
        if path is not None and path.exists():
            return LLMResponse.model_validate_json(path.read_text("utf-8")).model_copy(
                update={"cached": True, "cost_usd": 0.0}
            )

        if self.spent_usd >= self._settings.budget_usd:
            raise BudgetExceeded(
                f"Spent ${self.spent_usd:.4f} of ${self._settings.budget_usd:.2f} budget"
            )

        resp = self._provider(ref.provider).complete(ref.model, request)
        # Local models cost nothing per token; cloud ones are priced from the table.
        cost = (
            0.0
            if ref.provider == "ollama"
            else estimate_cost(ref.model, resp.input_tokens, resp.output_tokens)
        )
        resp = resp.model_copy(update={"cost_usd": cost})
        self.spent_usd += resp.cost_usd
        log.info("llm task=%s model=%s cost=$%.5f", task, ref, resp.cost_usd)

        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(resp.model_dump_json(), "utf-8")
        return resp
