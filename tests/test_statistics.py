"""Tests for the benchmark confidence-interval helpers."""

from classlens.statistics import conservative_lift_interval, wilson_interval


def test_wilson_interval_bounds_a_proportion() -> None:
    lower, upper = wilson_interval(35, 100)
    assert lower < 0.35 < upper
    assert round(lower, 3) == 0.264
    assert round(upper, 3) == 0.447


def test_conservative_lift_interval_excludes_zero_for_clear_lift() -> None:
    lower, upper = conservative_lift_interval(70, 20, 100)
    assert lower > 0
    assert upper > lower
