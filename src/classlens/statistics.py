"""Small, dependency-free confidence-interval helpers for measured metrics."""

from __future__ import annotations

from math import sqrt


def wilson_interval(successes: int, total: int, *, z: float = 1.959963984540054) -> tuple[float, float]:
    """Return the two-sided Wilson 95% interval for a binomial proportion."""
    if total < 0 or successes < 0 or successes > total:
        raise ValueError("successes must be between zero and total.")
    if total == 0:
        return 0.0, 0.0
    proportion = successes / total
    z_squared = z * z
    denominator = 1 + z_squared / total
    centre = (proportion + z_squared / (2 * total)) / denominator
    margin = z * sqrt(proportion * (1 - proportion) / total + z_squared / (4 * total * total)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def conservative_lift_interval(
    treatment_successes: int,
    baseline_successes: int,
    total: int,
) -> tuple[float, float]:
    """Return a conservative CI for a lift by subtracting Wilson interval bounds."""
    treatment_low, treatment_high = wilson_interval(treatment_successes, total)
    baseline_low, baseline_high = wilson_interval(baseline_successes, total)
    return treatment_low - baseline_high, treatment_high - baseline_low
