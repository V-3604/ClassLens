"""Tests for conservative broken-question detection."""

from __future__ import annotations

from classlens.broken_questions import flag_broken
from classlens.models import Misconception, MisconceptionMatch, Question


def test_distributed_low_confidence_matches_flag_question() -> None:
    question = Question("q1", "Which?", "A")
    matches = [
        MisconceptionMatch("s1", "q1", "B", Misconception("1", "one"), 0.2),
        MisconceptionMatch("s2", "q1", "C", Misconception("2", "two"), 0.3),
        MisconceptionMatch("s3", "q1", "D", Misconception("3", "three"), 0.4),
    ]
    assert flag_broken(question, matches) is not None
