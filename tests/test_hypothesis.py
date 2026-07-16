"""Tests for the cached GPT hypothesis retrieval augmentation."""

from __future__ import annotations

from classlens.mapper import build_retrieval_query, fuse_candidate_pools, hypothesize_misconception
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
