"""Offline tests for factory validation and rejection behavior."""

from __future__ import annotations

from classlens.factory import _correct_answer, generate_items
from classlens.models import Misconception
from classlens.taxonomy import Taxonomy


def test_factory_computes_numeric_and_equation_answers() -> None:
    assert _correct_answer("2+3*4") == "14"
    assert _correct_answer("2*x=8") == "4"


def test_factory_rejects_a_target_retrieval_miss(monkeypatch: object) -> None:
    taxonomy = Taxonomy([Misconception("1507", "Uses left to right calculation")])
    monkeypatch.setattr(
        "classlens.factory._generate_specification", lambda *args, **kwargs: ("Evaluate.", "2+3*4")
    )
    monkeypatch.setattr("classlens.factory.retrieve_candidates", lambda *args, **kwargs: [])

    result = generate_items("1507", taxonomy, 1, max_attempts=1, seed=47)

    assert not result.accepted
    assert result.n_retrieval_misses == 1
    assert result.rejected[0].rejection_reason == "retrieval_miss"
