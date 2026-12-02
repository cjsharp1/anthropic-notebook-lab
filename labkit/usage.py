"""usage.py — turns a response's token counts into named numbers and dollars.

Every response carries a `usage` object: fresh input, output, cache writes
(split by 5-minute and 1-hour TTL) and cache reads. Each is billed at a
different rate, and which one dominates is what the cost questions on the exam
are about (DVF-5.3). This module names them and prices them.

Started from anthropic-chat-lab's server/usage.ts, with three changes: prices
re-checked (chat-lab's Sonnet 5.5 cache-read rate is out of date), 1-hour cache
writes priced separately, and Haiku 5.5's higher tier above 100K prompt tokens.

Prices are hard-coded and WILL go out of date. They are for seeing costs while
learning, not for billing. Checked 2026-12-02 against
https://platform.claude.com/docs/en/about-claude/pricing (PLAN.md §11 D4).

Local (Ollama) calls cost $0.00 and their token counts are approximate, from
the local model's own tokenizer. The summary says so instead of pricing them
like Claude.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, NamedTuple

from .providers import Provider

PRICES_CHECKED = "2026-12-02"
"""The date the price table was checked. Shown next to every cost."""


class Rates(NamedTuple):
    """US dollars per million tokens."""

    input: float
    write_5m: float
    write_1h: float
    cache_read: float
    output: float


# Model ID → rates. Mythos shares Fable's prices. Cache multipliers vary by
# model (reads are 0.025x input on Fable 5.x, 0.05x on Opus and Sonnet 5.5,
# 0.1x on the rest), which is why each row lists every rate.
PRICES: dict[str, Rates] = {
    "claude-fable-5-2": Rates(8, 10, 16, 0.2, 40),
    "claude-fable-5-1": Rates(10, 12.5, 20, 0.25, 50),
    "claude-fable-5": Rates(10, 12.5, 20, 1, 50),
    "claude-mythos-5-2": Rates(8, 10, 16, 0.2, 40),
    "claude-mythos-5-1": Rates(10, 12.5, 20, 0.25, 50),
    "claude-mythos-5": Rates(10, 12.5, 20, 1, 50),
    "claude-opus-5-5": Rates(4, 5, 8, 0.2, 20),
    "claude-opus-5": Rates(5, 6.25, 10, 0.5, 25),
    "claude-opus-4-8": Rates(5, 6.25, 10, 0.5, 25),
    "claude-opus-4-7": Rates(5, 6.25, 10, 0.5, 25),
    "claude-opus-4-6": Rates(5, 6.25, 10, 0.5, 25),
    "claude-sonnet-5-5": Rates(2, 2.5, 4, 0.1, 10),
    "claude-sonnet-5": Rates(2, 2.5, 4, 0.2, 10),
    "claude-sonnet-4-6": Rates(3, 3.75, 6, 0.3, 15),
    "claude-haiku-5-5": Rates(0.1, 0.125, 0.2, 0.01, 0.5),
    "claude-haiku-4-5-20251001": Rates(1, 1.25, 2, 0.1, 5),
}

# Haiku 5.5 bills every token at a higher rate once the prompt (all input,
# cached or not) passes 100K tokens. The only current model with a tier.
_HAIKU_55_LONG = Rates(0.5, 0.625, 1, 0.05, 2.5)
_HAIKU_55_TIER_TOKENS = 100_000


@dataclass
class UsageSummary:
    """A named, priced view of one response's usage."""

    provider: Provider
    model: str
    input: int  # fresh input, billed at the full input rate
    output: int  # generated tokens, thinking included
    cache_write_5m: int
    cache_write_1h: int
    cache_read: int
    total_input: int  # every input token, however it was billed
    cost: float | None  # dollars; None when the model is not in the price table
    notes: list[str] = field(default_factory=list)


def _field(obj: Any, name: str) -> Any:
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def summarize_usage(usage: Any, model: str, provider: Provider, *, batch: bool = False) -> UsageSummary:
    """Reads a response's usage (SDK object or dict) and prices it.

    `batch=True` applies the Batch API's flat 50% discount.
    """
    input_tokens = _field(usage, "input_tokens") or 0
    output = _field(usage, "output_tokens") or 0
    cache_read = _field(usage, "cache_read_input_tokens") or 0
    # Newer responses split cache writes by TTL. When the split is missing,
    # every write is the default 5-minute kind.
    split = _field(usage, "cache_creation")
    write_5m = _field(split, "ephemeral_5m_input_tokens") if split else None
    if write_5m is None:
        write_5m = _field(usage, "cache_creation_input_tokens") or 0
    write_1h = (_field(split, "ephemeral_1h_input_tokens") if split else 0) or 0
    total_input = input_tokens + cache_read + write_5m + write_1h
    notes: list[str] = []

    def summary(cost: float | None) -> UsageSummary:
        return UsageSummary(
            provider, model, input_tokens, output, write_5m, write_1h,
            cache_read, total_input, cost, notes,
        )  # fmt: skip

    if provider == "local":
        notes.append("token counts approximate (local tokenizer)")
        if cache_read:
            notes.append("cache read = Ollama KV cache, not prompt caching")
        return summary(0.0)

    rate = PRICES.get(model)
    if model == "claude-haiku-5-5" and total_input > _HAIKU_55_TIER_TOKENS:
        rate = _HAIKU_55_LONG
        notes.append("Haiku 5.5 long-prompt tier (>100K input)")
    if rate is None:
        # Not $0.00, which would read as "free". Say it is not priced.
        notes.append(f"{model} is not in the price table")
        return summary(None)

    cost = (
        input_tokens * rate.input
        + output * rate.output
        + write_5m * rate.write_5m
        + write_1h * rate.write_1h
        + cache_read * rate.cache_read
    ) / 1_000_000
    if batch:
        cost /= 2
        notes.append("batch: 50% off")
    if _field(usage, "inference_geo") == "us":
        cost *= 1.1
        notes.append("US-only inference: 1.1x")
    speed = _field(usage, "speed")
    if speed and speed != "standard":
        notes.append(f'speed "{speed}": premium not included')
    return summary(cost)


def format_cost(dollars: float | None) -> str:
    """Formats dollars for display. A Haiku call costs millionths of a dollar,
    which "$0.00" hides completely, so precision grows as the amount shrinks."""
    if dollars is None:
        return "unpriced"
    if dollars == 0:
        return "$0.00"
    if dollars < 0.01:
        return f"${dollars:.6f}"
    if dollars < 1:
        return f"${dollars:.4f}"
    return f"${dollars:.2f}"
