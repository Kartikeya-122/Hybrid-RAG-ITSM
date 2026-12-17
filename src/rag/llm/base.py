"""The provider interface: the only thing the rest of the codebase depends on."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class LLMRequest(BaseModel):
    prompt: str
    system: str | None = None
    temperature: float = Field(0.0, ge=0.0, le=2.0)  # 0 = most repeatable, good for evals
    max_tokens: int = Field(1024, gt=0)
    json_mode: bool = False  # ask the provider for a JSON-only reply (used by the verifier)


class LLMResponse(BaseModel):
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False


class LLMError(RuntimeError):
    """Any vendor/network failure, re-raised as our own type so callers never
    have to import (or know about) a vendor SDK's exception classes."""


class LLMProvider(ABC):
    """Adapter around one vendor SDK. Implementations must not leak SDK types."""

    name: str

    @abstractmethod
    def complete(self, model: str, request: LLMRequest) -> LLMResponse: ...
