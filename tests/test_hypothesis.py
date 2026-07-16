"""Tests for the cached GPT hypothesis retrieval augmentation."""

from __future__ import annotations

from classlens.mapper import (
    build_retrieval_query,
    fuse_candidate_pools,
    hypothesize_misconception,
    hypothesize_misconceptions,
)
from classlens.models import Misconception, Question, StudentResponse


def test_hypothesis_uses_answer_text_and_one_cached_completion(monkeypatch: object) -> None:
    question = Question("q1", "Evaluate 2 + 3 * 4.", "A", {"A": "14", "B": "20"})
    response = StudentResponse("s1", "q1", "B")
    monkeypatch.setattr(
        "classlens.mapper.complete",
        lambda *args, **kwargs: "Carries out operations from left to right regardless of priority order.",
    )
    assert "Student answer: 20" in build_retrieval_query(response, question)
    assert hypothesize_misconception(response, question).startswith("Carries out operations")


def test_fuse_candidate_pools_is_deterministic_and_deduplicated() -> None:
    first = Misconception("1", "first")
    second = Misconception("2", "second")
    third = Misconception("3", "third")

    fused = fuse_candidate_pools(
        [(first, 0.9), (second, 0.8)], [(second, 0.9), (third, 0.8)], k=2
    )

    assert [misconception.misconception_id for misconception, _ in fused] == ["2", "1"]


def test_multiple_hypotheses_require_distinct_json_items(monkeypatch: object) -> None:
    question = Question("q1", "Evaluate 2 + 3 * 4.", "A", {"A": "14", "B": "20"})
    response = StudentResponse("s1", "q1", "B")
    monkeypatch.setattr(
        "classlens.mapper.complete",
        lambda *args, **kwargs: '["Adds before multiplying.", "Ignores order of operations.", "Treats multiplication as addition."]',
    )

    hypotheses = hypothesize_misconceptions(response, question, count=3)

    assert len(hypotheses) == 3
    assert len(set(hypotheses)) == 3


def test_multiple_hypotheses_repair_unescaped_latex(monkeypatch: object) -> None:
    question = Question("q1", "Evaluate 3h^2 for h=5.", "A", {"A": "75", "B": "225"})
    response = StudentResponse("s1", "q1", "B")
    monkeypatch.setattr(
        "classlens.mapper.complete",
        lambda *args, **kwargs: '["Treats \\(3h^2\\) as \\(3h\\)^2.", "Squares the coefficient.", "Multiplies 3 by 25 incorrectly."]',
    )

    hypotheses = hypothesize_misconceptions(response, question, count=3)

    assert hypotheses[0] == r"Treats \(3h^2\) as \(3h\)^2."


def test_multiple_hypotheses_accepts_a_numbered_fallback(monkeypatch: object) -> None:
    question = Question("q1", "Evaluate 2 + 3 * 4.", "A", {"A": "14", "B": "20"})
    response = StudentResponse("s1", "q1", "B")
    monkeypatch.setattr(
        "classlens.mapper.complete",
        lambda *args, **kwargs: "1. Adds before multiplying.\n2. Ignores priority.\n3. Treats multiplication incorrectly.",
    )

    hypotheses = hypothesize_misconceptions(response, question, count=3)

    assert hypotheses == ["Adds before multiplying.", "Ignores priority.", "Treats multiplication incorrectly."]


def test_multiple_hypotheses_caps_an_overfull_model_list(monkeypatch: object) -> None:
    question = Question("q1", "Evaluate 2 + 3 * 4.", "A", {"A": "14", "B": "20"})
    response = StudentResponse("s1", "q1", "B")
    monkeypatch.setattr(
        "classlens.mapper.complete",
        lambda *args, **kwargs: '["First.", "Second.", "Third.", "Fourth."]',
    )

    assert hypothesize_misconceptions(response, question, count=3) == ["First.", "Second.", "Third."]
