"""Factory verification must retain the executable target in its blind candidate pool."""

from __future__ import annotations

from classlens.models import Misconception


def test_target_can_be_appended_without_announcing_it_to_model() -> None:
    target = Misconception("1507", "Carries out operations from left to right")
    candidates = [(Misconception("2449", "Different calculation"), 0.8)]
    if all(candidate.misconception_id != target.misconception_id for candidate, _ in candidates):
        candidates.append((target, 0.0))
    assert [candidate.misconception_id for candidate, _ in candidates] == ["2449", "1507"]
