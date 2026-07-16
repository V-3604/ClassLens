"""SymPy grounding for correctness.

For computable multiple-choice items, symbolically confirm whether a selected value differs
from the answer key. The function deliberately returns ``None`` for prose, diagrams, and
ambiguous notation rather than pretending they can be verified algebraically.
"""

from __future__ import annotations

import re
from tokenize import TokenError

from sympy import Eq, simplify
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from .models import Question, StudentResponse


TRANSFORMATIONS = standard_transformations + (convert_xor, implicit_multiplication_application)


def _parse_math(value: str) -> object | None:
    """Parse a compact numeric or algebraic answer, or return ``None`` for prose."""
    normalized = value.strip().replace("\u2212", "-")
    if not normalized or len(normalized) > 80:
        return None
    if re.fullmatch(r"[A-Za-z]+", normalized) and len(normalized) > 1:
        return None
    try:
        if "=" in normalized:
            left, right = normalized.split("=", maxsplit=1)
            if not left.strip() or not right.strip():
                return None
            return Eq(
                parse_expr(left, transformations=TRANSFORMATIONS),
                parse_expr(right, transformations=TRANSFORMATIONS),
            )
        return parse_expr(normalized, transformations=TRANSFORMATIONS)
    except (SyntaxError, TokenError, TypeError, ValueError):
        return None


def is_answer_wrong(response: StudentResponse, question: Question) -> bool | None:
    """True/False for computable items; None if not symbolically checkable."""
    chosen_value = question.options.get(response.chosen_answer, response.chosen_answer)
    correct_value = question.options.get(question.correct_answer, question.correct_answer)
    chosen = _parse_math(chosen_value)
    correct = _parse_math(correct_value)
    if chosen is None or correct is None:
        return None
    try:
        if isinstance(chosen, Eq) or isinstance(correct, Eq):
            return chosen != correct
        return bool(simplify(chosen - correct) != 0)
    except (TypeError, ValueError):
        return None
