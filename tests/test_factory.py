"""Offline tests for factory validation and rejection behavior."""

from __future__ import annotations

from classlens.factory import _correct_answer


def test_factory_computes_numeric_and_equation_answers() -> None:
    assert _correct_answer("2+3*4") == "14"
    assert _correct_answer("2*x=8") == "4"
