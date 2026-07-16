"""The symbolic verifier must safely decline unconverted LaTeX."""

from __future__ import annotations

from classlens.models import Question, StudentResponse
from classlens.verify import is_answer_wrong


def test_symbolic_grounding_declines_latex_without_crashing() -> None:
    question = Question("q1", "Compute.", "A", {"A": r"\( \frac{1}{2} \)", "B": r"\( 6 \)"})
    response = StudentResponse("s1", "q1", "B")
    assert is_answer_wrong(response, question) is None
