"""LLM check: does each cited passage actually support its sentence?

Fails closed: if the verifier's reply can't be parsed, claims stay
"unverified", which counts as unsupported. A broken checker must lower
confidence, never silently wave answers through.
"""

from __future__ import annotations

import json
import logging
import re

from rag.generation.models import Claim, Source
from rag.generation.prompts import verify_prompt, verify_system
from rag.llm import LLMError, LLMRequest, LLMResponse, LLMRouter

log = logging.getLogger(__name__)
_VERDICTS = {"supported", "partial", "unsupported"}


def parse_verdicts(text: str) -> dict[int, tuple[str, str]]:
    """claim index -> (verdict, reason). Tolerates ```json fences; {} on garbage."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        log.warning("verifier reply was not JSON: %.120s", text)
        return {}
    items = data.get("verdicts", []) if isinstance(data, dict) else data
    out: dict[int, tuple[str, str]] = {}
    for item in items if isinstance(items, list) else []:
        try:
            idx, verdict = int(item["claim"]), str(item["verdict"]).lower()
        except (KeyError, TypeError, ValueError):
            continue
        if verdict in _VERDICTS:
            out[idx] = (verdict, str(item.get("reason", "")))
    return out


def verify_claims(
    router: LLMRouter,
    claims: list[Claim],
    sources: list[Source],
    max_tokens: int,
    harden: bool = True,
) -> tuple[list[Claim], LLMResponse | None]:
    """Return updated claims plus the verifier's response (None if no call was needed)."""
    updated = []
    to_check = []
    for c in claims:
        if c.is_gap:
            updated.append(c.model_copy(update={"verdict": "supported", "reason": "gap statement"}))
        elif not c.citations:
            reason = "no valid citation" + (
                f" (cited missing source {c.invalid_citations})" if c.invalid_citations else ""
            )
            updated.append(c.model_copy(update={"verdict": "unsupported", "reason": reason}))
        else:
            updated.append(c)
            to_check.append(c)
    if not to_check:
        return updated, None

    try:
        resp = router.complete(
            "verify",
            LLMRequest(
                system=verify_system(harden),
                prompt=verify_prompt(to_check, sources, harden),
                max_tokens=max_tokens,
                json_mode=True,
            ),
        )
    except LLMError as e:
        log.warning("verifier call failed, claims stay unverified: %s", e)
        return updated, None
    verdicts = parse_verdicts(resp.text)
    final = []
    for c in updated:
        if c.index in verdicts and c.verdict == "unverified":
            verdict, reason = verdicts[c.index]
            c = c.model_copy(update={"verdict": verdict, "reason": reason})
        final.append(c)
    return final, resp
