"""Local accounting for ClassLens GPT calls.

The OpenAI response includes token usage, which this module stores without prompts or
response text. ``python -m classlens costs`` summarizes fresh, uncached API work. The
dashboard remains the billing source of truth; prompt-cache discounts and account-level
adjustments can make a token-rate calculation differ slightly from the billed total.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


USAGE_LOG_PATH = Path(".cache/usage.jsonl")

# Rates copied from the GPT-5.6 model page on 2026-07-15. They are deliberately
# explicit so an estimate does not silently change if the default model changes.
MODEL_RATES_PER_MILLION: dict[str, tuple[float, float]] = {
    "gpt-5.6-luna": (1.00, 6.00),
    "gpt-5.6-terra": (2.50, 15.00),
    "gpt-5.6-sol": (5.00, 30.00),
    "gpt-5.6": (5.00, 30.00),
}


@dataclass(frozen=True)
class CostSummary:
    """Aggregate of locally recorded fresh GPT requests."""

    n_requests: int
    input_tokens: int
    output_tokens: int
    estimated_upper_bound_usd: float
    unpriced_requests: int


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Estimate a request's cost at the configured non-cached token rates."""
    rates = MODEL_RATES_PER_MILLION.get(model)
    if rates is None:
        return None
    input_rate, output_rate = rates
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


def usage_payload(usage: Any) -> dict[str, Any]:
    """Convert an SDK usage object to plain JSON-compatible data."""
    if usage is None:
        return {}
    if hasattr(usage, "model_dump"):
        dumped = usage.model_dump(mode="json")
        if isinstance(dumped, dict):
            return dumped
    if isinstance(usage, dict):
        return usage
    return {
        "input_tokens": getattr(usage, "input_tokens", 0),
        "output_tokens": getattr(usage, "output_tokens", 0),
    }


def append_usage(record: dict[str, Any], *, path: Path = USAGE_LOG_PATH) -> None:
    """Append a prompt-free usage record to the local accounting log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as usage_file:
        usage_file.write(json.dumps(record, sort_keys=True) + "\n")


def summarize_usage(*, path: Path = USAGE_LOG_PATH) -> CostSummary:
    """Return local token totals and a conservative non-cached cost estimate."""
    if not path.exists():
        return CostSummary(0, 0, 0, 0.0, 0)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    input_tokens = sum(int(record.get("input_tokens", 0)) for record in records)
    output_tokens = sum(int(record.get("output_tokens", 0)) for record in records)
    priced = [record.get("estimated_upper_bound_usd") for record in records]
    return CostSummary(
        n_requests=len(records),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_upper_bound_usd=sum(float(cost) for cost in priced if cost is not None),
        unpriced_requests=sum(cost is None for cost in priced),
    )
