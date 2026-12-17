"""Cost estimation.

SIMPLIFICATION: prices are hand-maintained estimates in USD per 1M tokens
(input, output) and WILL drift. Production would load them from the vendor's
billing data. Unknown models use a deliberately pessimistic fallback so the
budget guard errs on the side of stopping early.
"""

from __future__ import annotations

PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-pro": (1.25, 10.00),  # <=200k-token prompts; unverified estimate
    # Gemini 3.x prices are NOT known to this project yet, so they deliberately
    # hit FALLBACK: reported costs over-state real spend until filled in.
    "claude-haiku-5-5": (1.00, 5.00),
    "claude-sonnet-5-5": (3.00, 15.00),
}
FALLBACK = (5.00, 25.00)


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = PRICES_PER_MTOK.get(model, FALLBACK)
    return (input_tokens * in_price + output_tokens * out_price) / 1_000_000
