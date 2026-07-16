"""Tests for symbolic answer grounding."""

from __future__ import annotations

from classlens.models import Question, StudentResponse
from classlens.verify import is_answer_wrong


def test_symbolic_grounding_recognizes_equivalent_expression() -> None:
    question = Question(
        question_id="q1",
        text="Simplify.",
        correct_answer="A",
        options={"A": "2*x + 2*x", "B": "3*x"},
    )
    response = StudentResponse(student_id="s1", question_id="q1", chosen_answer="A")
    assert is_answer_wrong(response, question) is False


def test_symbolic_grounding_recognizes_wrong_option() -> None:
    question = Question(
        question_id="q1",
        text="Simplify.",
        correct_answer="A",
        options={"A": "4*x", "B": "3*x"},
    )
    response = StudentResponse(student_id="s1", question_id="q1", chosen_answer="B")
    assert is_answer_wrong(response, question) is True


def test_symbolic_grounding_declines_prose() -> None:
    question = Question(question_id="q1", text="Explain.", correct_answer="A", options={"A": "because"})
    response = StudentResponse(student_id="s1", question_id="q1", chosen_answer="A")
    assert is_answer_wrong(response, question) is None
