"""Tests for prompt-free local GPT cost accounting."""

from __future__ import annotations

from pathlib import Path

from classlens.costs import append_usage, estimate_cost_usd, summarize_usage


def test_estimate_cost_uses_luna_rates() -> None:
    assert estimate_cost_usd("gpt-5.6-luna", 1_000_000, 1_000_000) == 7.0


def test_summarize_usage_reads_local_log(tmp_path: Path) -> None:
    log_path = tmp_path / "usage.jsonl"
    append_usage(
        {
            "input_tokens": 100,
            "output_tokens": 10,
            "estimated_upper_bound_usd": 0.00016,
        },
        path=log_path,
    )
    summary = summarize_usage(path=log_path)
    assert summary.n_requests == 1
    assert summary.input_tokens == 100
    assert summary.output_tokens == 10
    assert summary.estimated_upper_bound_usd == 0.00016
